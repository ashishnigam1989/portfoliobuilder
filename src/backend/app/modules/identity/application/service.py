"""Identity commands. Workspace rows are created through an injected port."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol, TypedDict, cast
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.clock import Clock, SystemClock
from app.core.config import Settings
from app.core.email import EmailDeliveryPort, OutboundEmail
from app.core.passwords import dummy_password_hash, hash_password, verify_password
from app.core.problems import FieldError, Problem
from app.core.rate_limit import enforce_rate_limit
from app.core.rls import apply_principal, apply_tenant
from app.core.tokens import csrf_token_for, new_secret, sha256_hex, uuid7
from app.modules.audit.application.service import AuditLogWriter
from app.modules.identity.domain.values import (
    IdentityRuleError,
    normalize_email,
    normalize_full_name,
    parse_career_stage,
    validate_password,
)

_QUIET = "Check your email to continue."


@dataclass(frozen=True, slots=True)
class ProvisionedWorkspace:
    workspace_id: UUID
    slug: str
    display_name: str
    role: str
    primary_profile_id: UUID


@dataclass(frozen=True, slots=True)
class LinkedWorkspace:
    id: UUID
    slug: str
    display_name: str
    workspace_kind: str
    role: str
    primary_profile_id: UUID | None


class WorkspaceProvisionPort(Protocol):
    async def provision_personal_workspace(
        self,
        session: AsyncSession,
        *,
        owner_user_id: UUID,
        full_name: str,
        career_stage: str | None,
    ) -> ProvisionedWorkspace: ...


class WorkspaceDirectory(Protocol):
    async def list_for_user(self, user_id: UUID) -> list[LinkedWorkspace]: ...


class UserRow(TypedDict):
    id: UUID
    email_normalized: str
    email_display: str
    full_name: str
    email_verified_at: datetime | None
    status: str
    platform_role: str | None
    session_epoch: int
    version: int
    created_at: datetime
    deletion_requested_at: datetime | None


class CredentialRow(TypedDict):
    password_hash: str
    failed_attempt_count: int
    locked_until: datetime | None


class SessionRow(TypedDict):
    id: UUID
    csrf_secret_hmac: str
    expires_at: datetime
    step_up_verified_at: datetime | None


@dataclass(frozen=True, slots=True)
class QuietAccept:
    detail: str = _QUIET


@dataclass(frozen=True, slots=True)
class SessionIssued:
    raw_token: str
    body: dict[str, object]


class IdentityService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        email: EmailDeliveryPort,
        audit: AuditLogWriter,
        provisioner: WorkspaceProvisionPort,
        directory: WorkspaceDirectory,
        redis: Redis,
        clock: Clock | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._email = email
        self._audit = audit
        self._provisioner = provisioner
        self._directory = directory
        self._redis = redis
        self._clock = clock or SystemClock()
        self._dummy_hash = dummy_password_hash()

    async def register(
        self,
        *,
        email: str,
        password: str,
        full_name: str,
        career_stage: str | None,
        ip_prefix: str | None,
        user_agent: str | None,
        correlation_id: UUID,
    ) -> QuietAccept | SessionIssued:
        self._require_secret()
        normalized, name, stage = _rules(email, password, full_name, career_stage)
        await self._limit(f"auth:register:ip:{ip_prefix or 'none'}", 5, 3600)
        async with self._session_factory() as session, session.begin():
            existing = await self._user_by_email(session, normalized)
            if existing is not None:
                verify_password(self._dummy_hash, password)
        if existing is not None:
            await self._email.send(
                OutboundEmail(
                    recipient=existing["email_display"],
                    subject="Sign in to your account",
                    body=(
                        "An account for this email already exists. "
                        "Sign in instead of registering again."
                    ),
                )
            )
            return QuietAccept()
        try:
            return await self._register_new(
                email_normalized=normalized,
                email_display=email.strip(),
                password=password,
                full_name=name,
                career_stage=stage,
                ip_prefix=ip_prefix,
                user_agent=user_agent,
                correlation_id=correlation_id,
            )
        except IntegrityError:
            verify_password(self._dummy_hash, password)
            return QuietAccept()
        except Problem:
            raise
        except Exception as exc:
            raise Problem(
                503,
                "SERVICE_TEMPORARILY_UNAVAILABLE",
                "Unavailable",
                "The account could not be created.",
            ) from exc

    async def login(
        self,
        *,
        email: str,
        password: str,
        ip_prefix: str | None,
        user_agent: str | None,
        correlation_id: UUID,
    ) -> SessionIssued:
        self._require_secret()
        try:
            normalized = normalize_email(email)
        except IdentityRuleError as exc:
            raise _validation(exc) from exc
        await self._limit(f"auth:login:ip:{ip_prefix or 'none'}", 10, 900)
        await self._limit(f"auth:login:acct:{sha256_hex(normalized)[:16]}", 5, 900)
        async with self._session_factory() as session, session.begin():
            user = await self._user_by_email(session, normalized)
            if user is None:
                verify_password(self._dummy_hash, password)
                raise _invalid_credentials()
            if user["status"] in {"SUSPENDED", "PURGED"}:
                raise _locked(None)
            credential = await self._credentials(session, user["id"])
            locked_until = credential["locked_until"] if credential else None
            if isinstance(locked_until, datetime) and locked_until > self._clock.now():
                retry = int((locked_until - self._clock.now()).total_seconds()) + 1
                raise _locked(max(retry, 1))
            if credential is None or not verify_password(
                str(credential["password_hash"]), password
            ):
                await self._note_failure(session, user["id"])
                raise _invalid_credentials()
            await session.execute(
                text(
                    """
                    UPDATE user_credentials
                    SET failed_attempt_count = 0, locked_until = NULL, updated_at = now()
                    WHERE user_id = :user_id
                    """
                ),
                {"user_id": user["id"]},
            )
            await session.execute(
                text("UPDATE users SET last_sign_in_at = now(), updated_at = now() WHERE id = :id"),
                {"id": user["id"]},
            )
            await apply_principal(session, user["id"])
            issued = await self._insert_session(
                session,
                user,
                ip_prefix=ip_prefix,
                user_agent=user_agent,
                step_up=True,
            )
            await self._audit.append(
                session,
                actor_user_id=user["id"],
                actor_role=None,
                workspace_id=None,
                action_key="identity.logged_in",
                target_entity_type="USER",
                target_entity_id=str(user["id"]),
                correlation_id=correlation_id,
                ip_prefix=ip_prefix,
            )
        workspaces = await self._directory.list_for_user(user["id"])
        return SessionIssued(
            issued[0],
            _auth_body(user, issued[2], issued[3], issued[4], workspaces, session_id=issued[1]),
        )

    async def authenticate(self, raw_token: str) -> object | None:
        from app.core.principal import Principal

        token_hash = sha256_hex(raw_token)
        async with self._session_factory() as session, session.begin():
            row = (
                (
                    await session.execute(
                        text(
                            """
                        SELECT s.id, s.user_id, s.csrf_secret_hmac, s.session_epoch_snapshot,
                               s.step_up_verified_at, s.expires_at, s.revoked_at, s.last_active_at,
                               u.session_epoch, u.status, u.email_verified_at
                        FROM auth_sessions AS s
                        JOIN users AS u ON u.id = s.user_id
                        WHERE s.token_sha256 = :token_hash
                        """
                        ),
                        {"token_hash": token_hash},
                    )
                )
                .mappings()
                .one_or_none()
            )
            if row is None or row["revoked_at"] is not None:
                return None
            if row["expires_at"] <= self._clock.now():
                return None
            if row["session_epoch_snapshot"] != row["session_epoch"]:
                return None
            if row["status"] in {"SUSPENDED", "PURGED"}:
                return None
            last_active = row["last_active_at"]
            if isinstance(last_active, datetime) and self._clock.now() - last_active >= timedelta(
                minutes=5
            ):
                await session.execute(
                    text("UPDATE auth_sessions SET last_active_at = now() WHERE id = :id"),
                    {"id": row["id"]},
                )
        user_id = row["user_id"]
        session_id = row["id"]
        epoch = row["session_epoch"]
        ids_ok = isinstance(user_id, UUID) and isinstance(session_id, UUID)
        if not ids_ok or not isinstance(epoch, int):
            return None
        step_up = row["step_up_verified_at"]
        return Principal(
            user_id=user_id,
            session_id=session_id,
            session_epoch=epoch,
            step_up_verified_at=step_up if isinstance(step_up, datetime) else None,
            csrf_token=csrf_token_for(session_id, str(row["csrf_secret_hmac"]).strip()),
            email_verified=row["email_verified_at"] is not None,
            status=str(row["status"]),
        )

    async def current_session(self, user_id: UUID, session_id: UUID) -> dict[str, object]:
        async with self._session_factory() as session, session.begin():
            user = await self._user_by_id(session, user_id)
            auth_session = await self._session_row(session, session_id)
        if user is None or auth_session is None:
            raise _session_required()
        workspaces = await self._directory.list_for_user(user_id)
        csrf = csrf_token_for(auth_session["id"], str(auth_session["csrf_secret_hmac"]).strip())
        return _auth_body(
            user,
            csrf,
            auth_session["expires_at"],
            auth_session["step_up_verified_at"],
            workspaces,
            session_id=auth_session["id"],
        )

    async def confirm_email(self, token: str, correlation_id: UUID) -> dict[str, str]:
        await self._consume_token(token, "EMAIL_VERIFY", correlation_id, activate=True)
        return {"status": "ACTIVE"}

    async def resend_verification(self, user_id: UUID) -> QuietAccept:
        async with self._session_factory() as session, session.begin():
            user = await self._user_by_id(session, user_id)
            if user is None:
                raise _session_required()
            if user["email_verified_at"] is not None:
                return QuietAccept(detail="Email is already verified.")
            raw = await self._store_token(session, user["id"], "EMAIL_VERIFY", hours=24)
            recipient = str(user["email_display"])
        await self._email.send(
            OutboundEmail(
                recipient=recipient, subject="Verify your email", body=f"Verification token: {raw}"
            )
        )
        return QuietAccept(detail="Check your email to continue.")

    async def request_password_reset(self, email: str, ip_prefix: str | None) -> QuietAccept:
        try:
            normalized = normalize_email(email)
        except IdentityRuleError:
            return QuietAccept()
        await self._limit(f"auth:reset:ip:{ip_prefix or 'none'}", 10, 900)
        async with self._session_factory() as session, session.begin():
            user = await self._user_by_email(session, normalized)
            raw = None
            recipient = None
            if user is not None and user["status"] not in {"PURGED", "SUSPENDED"}:
                raw = await self._store_token(session, user["id"], "PASSWORD_RESET", hours=0.25)
                recipient = str(user["email_display"])
            else:
                verify_password(self._dummy_hash, "not-a-password")
        if raw and recipient:
            await self._email.send(
                OutboundEmail(
                    recipient=recipient,
                    subject="Reset your password",
                    body=f"Password reset token: {raw}",
                )
            )
        return QuietAccept()

    async def confirm_password_reset(
        self, token: str, password: str, correlation_id: UUID
    ) -> dict[str, str]:
        try:
            validate_password(password)
        except IdentityRuleError as exc:
            raise _validation(exc) from exc
        user_id = await self._consume_token(token, "PASSWORD_RESET", correlation_id, activate=False)
        async with self._session_factory() as session, session.begin():
            await self._replace_password(session, user_id, password, keep_session_id=None)
            await apply_principal(session, user_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=None,
                workspace_id=None,
                action_key="identity.password_reset",
                target_entity_type="USER",
                target_entity_id=str(user_id),
                correlation_id=correlation_id,
            )
        return {"status": "PASSWORD_UPDATED"}

    async def logout(self, user_id: UUID, session_id: UUID, correlation_id: UUID) -> None:
        async with self._session_factory() as session, session.begin():
            await session.execute(
                text(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = now(), revoke_reason = 'USER_LOGOUT'
                    WHERE id = :id AND user_id = :user_id AND revoked_at IS NULL
                    """
                ),
                {"id": session_id, "user_id": user_id},
            )
            await apply_principal(session, user_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=None,
                workspace_id=None,
                action_key="identity.logged_out",
                target_entity_type="SESSION",
                target_entity_id=str(session_id),
                correlation_id=correlation_id,
            )

    async def logout_all(self, user_id: UUID, correlation_id: UUID) -> dict[str, str]:
        async with self._session_factory() as session, session.begin():
            await session.execute(
                text(
                    "UPDATE users SET session_epoch = session_epoch + 1, "
                    "updated_at = now() WHERE id = :id"
                ),
                {"id": user_id},
            )
            await session.execute(
                text(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = now(), revoke_reason = 'USER_LOGOUT'
                    WHERE user_id = :user_id AND revoked_at IS NULL
                    """
                ),
                {"user_id": user_id},
            )
            await apply_principal(session, user_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=None,
                workspace_id=None,
                action_key="identity.logged_out_all",
                target_entity_type="USER",
                target_entity_id=str(user_id),
                correlation_id=correlation_id,
            )
        return {"status": "SIGNED_OUT"}

    async def get_me(self, user_id: UUID) -> dict[str, object]:
        async with self._session_factory() as session, session.begin():
            user = await self._user_by_id(session, user_id)
            accounts = (
                (
                    await session.execute(
                        text(
                            """
                        SELECT id, provider, provider_email_normalized
                        FROM oauth_accounts WHERE user_id = :user_id
                        """
                        ),
                        {"user_id": user_id},
                    )
                )
                .mappings()
                .all()
            )
        if user is None:
            raise _session_required()
        return {"user": _user_public(user), "oauth_accounts": [dict(row) for row in accounts]}

    async def update_me(
        self, user_id: UUID, full_name: str, version: int, correlation_id: UUID
    ) -> dict[str, object]:
        try:
            name = normalize_full_name(full_name)
        except IdentityRuleError as exc:
            raise _validation(exc) from exc
        async with self._session_factory() as session, session.begin():
            row = (
                (
                    await session.execute(
                        text(
                            """
                        UPDATE users
                        SET full_name = :full_name, version = version + 1, updated_at = now()
                        WHERE id = :id AND version = :version
                        RETURNING id, email_display, full_name, email_verified_at, status,
                                  platform_role, version, created_at, session_epoch
                        """
                        ),
                        {"id": user_id, "full_name": name, "version": version},
                    )
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                current = await session.scalar(
                    text("SELECT version FROM users WHERE id = :id"),
                    {"id": user_id},
                )
                raise Problem(
                    409,
                    "CONCURRENCY_VERSION_MISMATCH",
                    "Version conflict",
                    "Reload your account and try again.",
                    meta={"current_version": current},
                )
            await apply_principal(session, user_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=None,
                workspace_id=None,
                action_key="identity.profile_updated",
                target_entity_type="USER",
                target_entity_id=str(user_id),
                correlation_id=correlation_id,
            )
            return _user_public(cast(UserRow, dict(row)))

    async def change_password(
        self,
        user_id: UUID,
        session_id: UUID,
        current_password: str,
        new_password: str,
        correlation_id: UUID,
    ) -> dict[str, str]:
        try:
            validate_password(new_password)
        except IdentityRuleError as exc:
            raise _validation(exc) from exc
        async with self._session_factory() as session, session.begin():
            credential = await self._credentials(session, user_id)
            if credential is None or not verify_password(
                str(credential["password_hash"]), current_password
            ):
                raise _invalid_credentials()
            await self._replace_password(session, user_id, new_password, keep_session_id=session_id)
            await apply_principal(session, user_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=None,
                workspace_id=None,
                action_key="identity.password_changed",
                target_entity_type="USER",
                target_entity_id=str(user_id),
                correlation_id=correlation_id,
            )
        return {"status": "PASSWORD_UPDATED"}

    async def list_sessions(self, user_id: UUID, current_session_id: UUID) -> dict[str, object]:
        async with self._session_factory() as session, session.begin():
            rows = (
                (
                    await session.execute(
                        text(
                            """
                        SELECT id, ip_prefix, user_agent_summary,
                               last_active_at, created_at, expires_at
                        FROM auth_sessions
                        WHERE user_id = :user_id AND revoked_at IS NULL AND expires_at > now()
                        ORDER BY created_at DESC
                        """
                        ),
                        {"user_id": user_id},
                    )
                )
                .mappings()
                .all()
            )
        items = []
        for row in rows:
            items.append(
                {
                    "session_id": row["id"],
                    "current": row["id"] == current_session_id,
                    "ip_prefix": row["ip_prefix"],
                    "user_agent_summary": row["user_agent_summary"],
                    "last_active_at": row["last_active_at"],
                    "created_at": row["created_at"],
                    "expires_at": row["expires_at"],
                }
            )
        return {
            "items": items,
            "page_info": {"limit": 25, "has_next_page": False, "next_cursor": None},
        }

    async def revoke_session(self, user_id: UUID, session_id: UUID, correlation_id: UUID) -> bool:
        async with self._session_factory() as session, session.begin():
            result = await session.execute(
                text(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = now(), revoke_reason = 'USER_LOGOUT'
                    WHERE id = :id AND user_id = :user_id AND revoked_at IS NULL
                    """
                ),
                {"id": session_id, "user_id": user_id},
            )
            if not isinstance(result, CursorResult) or result.rowcount != 1:
                return False
            await apply_principal(session, user_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=None,
                workspace_id=None,
                action_key="identity.session_revoked",
                target_entity_type="SESSION",
                target_entity_id=str(session_id),
                correlation_id=correlation_id,
            )
        return True

    async def issue_step_up_challenge(self, user_id: UUID) -> QuietAccept:
        async with self._session_factory() as session, session.begin():
            user = await self._user_by_id(session, user_id)
            if user is None:
                raise _session_required()
            raw = await self._store_token(session, user_id, "STEP_UP_CHALLENGE", hours=0.25)
            recipient = str(user["email_display"])
        await self._email.send(
            OutboundEmail(
                recipient=recipient, subject="Confirm it's you", body=f"Step-up code: {raw}"
            )
        )
        return QuietAccept(detail="Check your email for a confirmation code.")

    async def verify_step_up(
        self,
        user_id: UUID,
        session_id: UUID,
        *,
        password: str | None,
        challenge_code: str | None,
        correlation_id: UUID,
    ) -> dict[str, object]:
        async with self._session_factory() as session, session.begin():
            if password:
                credential = await self._credentials(session, user_id)
                if credential is None or not verify_password(
                    str(credential["password_hash"]), password
                ):
                    raise _invalid_credentials()
            elif challenge_code:
                await self._consume_token_in_session(session, challenge_code, "STEP_UP_CHALLENGE")
            else:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Send a password or a challenge code.",
                )
            now = self._clock.now()
            valid_until = now + timedelta(minutes=30)
            await session.execute(
                text(
                    "UPDATE auth_sessions SET step_up_verified_at = :now "
                    "WHERE id = :id AND user_id = :user_id"
                ),
                {"now": now, "id": session_id, "user_id": user_id},
            )
            secret = await session.scalar(
                text("SELECT csrf_secret_hmac FROM auth_sessions WHERE id = :id"),
                {"id": session_id},
            )
            await apply_principal(session, user_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=None,
                workspace_id=None,
                action_key="identity.step_up_verified",
                target_entity_type="SESSION",
                target_entity_id=str(session_id),
                correlation_id=correlation_id,
            )
        return {
            "step_up_verified_at": now,
            "step_up_valid_until": valid_until,
            "step_up_token": csrf_token_for(session_id, str(secret).strip()),
        }

    async def unlink_oauth(
        self, user_id: UUID, oauth_account_id: UUID, correlation_id: UUID
    ) -> None:
        async with self._session_factory() as session, session.begin():
            deleted = await session.execute(
                text("DELETE FROM oauth_accounts WHERE id = :id AND user_id = :user_id"),
                {"id": oauth_account_id, "user_id": user_id},
            )
            if not isinstance(deleted, CursorResult) or deleted.rowcount != 1:
                raise Problem(
                    404, "RESOURCE_NOT_FOUND", "Not found", "OAuth account was not found."
                )
            credential = await self._credentials(session, user_id)
            remaining = await session.scalar(
                text("SELECT count(*) FROM oauth_accounts WHERE user_id = :user_id"),
                {"user_id": user_id},
            )
            if credential is None and int(remaining or 0) == 0:
                raise Problem(
                    422,
                    "INVALID_STATE_TRANSITION",
                    "Last sign-in method",
                    "Keep a password or another sign-in method.",
                )
            await apply_principal(session, user_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=None,
                workspace_id=None,
                action_key="identity.oauth_unlinked",
                target_entity_type="OAUTH_ACCOUNT",
                target_entity_id=str(oauth_account_id),
                correlation_id=correlation_id,
            )

    async def request_account_deletion(
        self,
        user_id: UUID,
        *,
        confirmation: str,
        reason: str,
        correlation_id: UUID,
    ) -> dict[str, object]:
        now = self._clock.now()
        scheduled = now + timedelta(days=self._settings.erasure_grace_days)
        async with self._session_factory() as session, session.begin():
            user = await self._user_by_id(session, user_id)
            if user is None:
                raise _session_required()
            if confirmation.strip().lower() != str(user["email_normalized"]):
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Confirmation did not match",
                    "Type your email address to confirm account deletion.",
                )
            await session.execute(
                text(
                    """
                    UPDATE users
                    SET status = 'PENDING_DELETION', deletion_requested_at = :now,
                        version = version + 1, updated_at = :now
                    WHERE id = :id
                    """
                ),
                {"id": user_id, "now": now},
            )
            await apply_principal(session, user_id)
            memberships = (
                await session.execute(
                    text(
                        """
                        SELECT workspace_id FROM workspace_memberships
                        WHERE user_id = :user_id AND role = 'WS_OWNER' AND status = 'ACTIVE'
                        """
                    ),
                    {"user_id": user_id},
                )
            ).scalars()
            for workspace_id in memberships:
                await apply_tenant(session, workspace_id, user_id)
                await session.execute(
                    text(
                        """
                        UPDATE workspaces
                        SET status = 'PENDING_DELETION', deletion_requested_at = :now,
                            version = version + 1, updated_at = :now
                        WHERE id = :id AND status = 'ACTIVE'
                        """
                    ),
                    {"id": workspace_id, "now": now},
                )
                await self._audit.append(
                    session,
                    actor_user_id=user_id,
                    actor_role="WS_OWNER",
                    workspace_id=workspace_id,
                    action_key="identity.deletion_requested",
                    target_entity_type="USER",
                    target_entity_id=str(user_id),
                    correlation_id=correlation_id,
                    metadata_json=json.dumps({"schema_version": 1, "reason": reason}),
                )
            await session.execute(
                text(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = now(), revoke_reason = 'ACCOUNT_DELETED'
                    WHERE user_id = :user_id AND revoked_at IS NULL
                    """
                ),
                {"user_id": user_id},
            )
        return {
            "status": "PENDING_DELETION",
            "deletion_requested_at": now,
            "scheduled_permanent_purge_at": scheduled,
        }

    async def cancel_account_deletion(self, user_id: UUID, correlation_id: UUID) -> dict[str, str]:
        async with self._session_factory() as session, session.begin():
            user = await self._user_by_id(session, user_id)
            if user is None or user["status"] != "PENDING_DELETION":
                raise Problem(
                    409,
                    "INVALID_STATE_TRANSITION",
                    "Nothing to cancel",
                    "This account is not pending deletion.",
                )
            status = "ACTIVE" if user["email_verified_at"] is not None else "PENDING_VERIFICATION"
            await session.execute(
                text(
                    """
                    UPDATE users
                    SET status = :status, deletion_requested_at = NULL,
                        version = version + 1, updated_at = now()
                    WHERE id = :id
                    """
                ),
                {"id": user_id, "status": status},
            )
            await apply_principal(session, user_id)
            memberships = (
                await session.execute(
                    text(
                        """
                        SELECT workspace_id FROM workspace_memberships
                        WHERE user_id = :user_id AND role = 'WS_OWNER'
                        """
                    ),
                    {"user_id": user_id},
                )
            ).scalars()
            for workspace_id in memberships:
                await apply_tenant(session, workspace_id, user_id)
                await session.execute(
                    text(
                        """
                        UPDATE workspaces
                        SET status = 'ACTIVE', deletion_requested_at = NULL,
                            version = version + 1, updated_at = now()
                        WHERE id = :id AND status = 'PENDING_DELETION'
                        """
                    ),
                    {"id": workspace_id},
                )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=None,
                workspace_id=None,
                action_key="identity.deletion_cancelled",
                target_entity_type="USER",
                target_entity_id=str(user_id),
                correlation_id=correlation_id,
            )
        return {"status": status}

    async def platform_role(self, user_id: UUID) -> str | None:
        async with self._session_factory() as session, session.begin():
            role = await session.scalar(
                text("SELECT platform_role FROM users WHERE id = :id"),
                {"id": user_id},
            )
        return role if isinstance(role, str) else None

    async def assert_platform_admin(self, user_id: UUID) -> None:
        async with self._session_factory() as session, session.begin():
            role = await session.scalar(
                text("SELECT platform_role FROM users WHERE id = :id"),
                {"id": user_id},
            )
        if role != "PLATFORM_ADMIN":
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Permission denied",
                "Platform admin access is required.",
                meta={"required_permission": "platform:admin"},
            )

    async def _register_new(
        self,
        *,
        email_normalized: str,
        email_display: str,
        password: str,
        full_name: str,
        career_stage: str | None,
        ip_prefix: str | None,
        user_agent: str | None,
        correlation_id: UUID,
    ) -> SessionIssued:
        user_id = uuid7()
        async with self._session_factory() as session, session.begin():
            await session.execute(
                text(
                    """
                    INSERT INTO users (
                        id, email_normalized, email_display, full_name,
                        status, session_epoch, version
                    ) VALUES (
                        :id, :email, :display, :full_name, 'PENDING_VERIFICATION', 1, 1
                    )
                    """
                ),
                {
                    "id": user_id,
                    "email": email_normalized,
                    "display": email_display,
                    "full_name": full_name,
                },
            )
            await session.execute(
                text(
                    """
                    INSERT INTO user_credentials (
                        user_id, password_hash, hash_params_version, version
                    )
                    VALUES (:user_id, :password_hash, 1, 1)
                    """
                ),
                {"user_id": user_id, "password_hash": hash_password(password)},
            )
            provisioned = await self._provisioner.provision_personal_workspace(
                session,
                owner_user_id=user_id,
                full_name=full_name,
                career_stage=career_stage,
            )
            raw_verify = await self._store_token(session, user_id, "EMAIL_VERIFY", hours=24)
            user = await self._user_by_id(session, user_id)
            if user is None:
                raise Problem(500, "SERVICE_TEMPORARILY_UNAVAILABLE", "Unavailable", "Try again.")
            raw_token, session_id, csrf, expires_at, step_up = await self._insert_session(
                session,
                user,
                ip_prefix=ip_prefix,
                user_agent=user_agent,
                step_up=True,
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=provisioned.workspace_id,
                action_key="identity.registered",
                target_entity_type="USER",
                target_entity_id=str(user_id),
                correlation_id=correlation_id,
                ip_prefix=ip_prefix,
            )
        await self._email.send(
            OutboundEmail(
                recipient=email_display,
                subject="Verify your email",
                body=f"Verification token: {raw_verify}",
            )
        )
        linked = LinkedWorkspace(
            id=provisioned.workspace_id,
            slug=provisioned.slug,
            display_name=provisioned.display_name,
            workspace_kind="PERSONAL",
            role=provisioned.role,
            primary_profile_id=provisioned.primary_profile_id,
        )
        body = _auth_body(user, csrf, expires_at, step_up, [linked], session_id=session_id)
        body["default_workspace"] = {
            "id": linked.id,
            "slug": linked.slug,
            "display_name": linked.display_name,
            "workspace_kind": linked.workspace_kind,
            "role": linked.role,
            "primary_profile_id": linked.primary_profile_id,
        }
        return SessionIssued(raw_token, body)

    async def _insert_session(
        self,
        session: AsyncSession,
        user: UserRow,
        *,
        ip_prefix: str | None,
        user_agent: str | None,
        step_up: bool,
    ) -> tuple[str, UUID, str, datetime, datetime | None]:
        self._require_secret()
        session_id = uuid7()
        raw_token = new_secret()
        csrf_secret = new_secret()
        now = self._clock.now()
        expires_at = now + timedelta(seconds=self._settings.session_ttl_seconds)
        step_up_at = now if step_up else None
        await session.execute(
            text(
                """
                INSERT INTO auth_sessions (
                    id, user_id, token_sha256, session_epoch_snapshot, csrf_secret_hmac,
                    ip_prefix, user_agent_summary, step_up_verified_at, expires_at
                ) VALUES (
                    :id, :user_id, :token_hash, :epoch, :csrf_secret,
                    :ip_prefix, :user_agent, :step_up, :expires_at
                )
                """
            ),
            {
                "id": session_id,
                "user_id": user["id"],
                "token_hash": sha256_hex(raw_token),
                "epoch": user["session_epoch"],
                "csrf_secret": csrf_secret,
                "ip_prefix": ip_prefix,
                "user_agent": user_agent,
                "step_up": step_up_at,
                "expires_at": expires_at,
            },
        )
        return (
            raw_token,
            session_id,
            csrf_token_for(session_id, csrf_secret),
            expires_at,
            step_up_at,
        )

    async def _store_token(
        self, session: AsyncSession, user_id: UUID, purpose: str, hours: float
    ) -> str:
        raw = new_secret()
        expires_at = self._clock.now() + timedelta(hours=hours)
        await session.execute(
            text(
                """
                INSERT INTO verification_tokens (id, user_id, purpose, token_sha256, expires_at)
                VALUES (:id, :user_id, :purpose, :token_hash, :expires_at)
                """
            ),
            {
                "id": uuid7(),
                "user_id": user_id,
                "purpose": purpose,
                "token_hash": sha256_hex(raw),
                "expires_at": expires_at,
            },
        )
        return raw

    async def _consume_token(
        self, token: str, purpose: str, correlation_id: UUID, *, activate: bool
    ) -> UUID:
        async with self._session_factory() as session, session.begin():
            user_id = await self._consume_token_in_session(session, token, purpose)
            if activate:
                await session.execute(
                    text(
                        """
                        UPDATE users
                        SET email_verified_at = COALESCE(email_verified_at, now()),
                            status = CASE
                                WHEN status = 'PENDING_VERIFICATION' THEN 'ACTIVE'
                                ELSE status
                            END,
                            updated_at = now()
                        WHERE id = :id
                        """
                    ),
                    {"id": user_id},
                )
                await apply_principal(session, user_id)
                await self._audit.append(
                    session,
                    actor_user_id=user_id,
                    actor_role=None,
                    workspace_id=None,
                    action_key="identity.email_verified",
                    target_entity_type="USER",
                    target_entity_id=str(user_id),
                    correlation_id=correlation_id,
                )
        return user_id

    async def _consume_token_in_session(
        self, session: AsyncSession, token: str, purpose: str
    ) -> UUID:
        row = (
            await session.execute(
                text(
                    """
                    UPDATE verification_tokens
                    SET consumed_at = now()
                    WHERE token_sha256 = :token_hash
                      AND purpose = :purpose
                      AND consumed_at IS NULL
                      AND expires_at > now()
                    RETURNING user_id
                    """
                ),
                {"token_hash": sha256_hex(token), "purpose": purpose},
            )
        ).one_or_none()
        if row is None:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Token is not valid",
                "This token is invalid or already used.",
            )
        user_id = row[0]
        if not isinstance(user_id, UUID):
            raise Problem(422, "VALIDATION_ERROR", "Token is not valid", "This token is invalid.")
        return user_id

    async def _replace_password(
        self,
        session: AsyncSession,
        user_id: UUID,
        password: str,
        keep_session_id: UUID | None,
    ) -> None:
        await session.execute(
            text(
                """
                UPDATE user_credentials
                SET password_hash = :password_hash,
                    password_changed_at = now(),
                    failed_attempt_count = 0,
                    locked_until = NULL,
                    version = version + 1,
                    updated_at = now()
                WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id, "password_hash": hash_password(password)},
        )
        epoch = await session.scalar(
            text(
                """
                UPDATE users
                SET session_epoch = session_epoch + 1, updated_at = now()
                WHERE id = :id
                RETURNING session_epoch
                """
            ),
            {"id": user_id},
        )
        if keep_session_id is None:
            await session.execute(
                text(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = now(), revoke_reason = 'PASSWORD_RESET'
                    WHERE user_id = :user_id AND revoked_at IS NULL
                    """
                ),
                {"user_id": user_id},
            )
        else:
            await session.execute(
                text(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = now(), revoke_reason = 'PASSWORD_RESET'
                    WHERE user_id = :user_id AND revoked_at IS NULL AND id <> :keep_id
                    """
                ),
                {"user_id": user_id, "keep_id": keep_session_id},
            )
        if keep_session_id is not None:
            await session.execute(
                text(
                    """
                    UPDATE auth_sessions
                    SET session_epoch_snapshot = :epoch
                    WHERE id = :id
                    """
                ),
                {"id": keep_session_id, "epoch": epoch},
            )

    async def _note_failure(self, session: AsyncSession, user_id: UUID) -> None:
        count = await session.scalar(
            text(
                """
                UPDATE user_credentials
                SET failed_attempt_count = failed_attempt_count + 1, updated_at = now()
                WHERE user_id = :user_id
                RETURNING failed_attempt_count
                """
            ),
            {"user_id": user_id},
        )
        if isinstance(count, int) and count >= self._settings.auth_lockout_attempts:
            until = self._clock.now() + timedelta(seconds=self._settings.auth_lockout_seconds)
            await session.execute(
                text(
                    """
                    UPDATE user_credentials
                    SET locked_until = :until, failed_attempt_count = 0
                    WHERE user_id = :user_id
                    """
                ),
                {"user_id": user_id, "until": until},
            )

    async def _user_by_email(self, session: AsyncSession, email: str) -> UserRow | None:
        row = (
            (
                await session.execute(
                    text(
                        """
                    SELECT id, email_normalized, email_display, full_name,
                           email_verified_at, status, platform_role, session_epoch,
                           version, created_at, deletion_requested_at
                    FROM users WHERE email_normalized = :email
                    """
                    ),
                    {"email": email},
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else cast(UserRow, dict(row))

    async def _user_by_id(self, session: AsyncSession, user_id: UUID) -> UserRow | None:
        row = (
            (
                await session.execute(
                    text(
                        """
                    SELECT id, email_normalized, email_display, full_name,
                           email_verified_at, status, platform_role, session_epoch,
                           version, created_at, deletion_requested_at
                    FROM users WHERE id = :id
                    """
                    ),
                    {"id": user_id},
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else cast(UserRow, dict(row))

    async def _credentials(self, session: AsyncSession, user_id: UUID) -> CredentialRow | None:
        row = (
            (
                await session.execute(
                    text(
                        """
                    SELECT password_hash, failed_attempt_count, locked_until
                    FROM user_credentials WHERE user_id = :user_id
                    """
                    ),
                    {"user_id": user_id},
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else cast(CredentialRow, dict(row))

    async def _session_row(self, session: AsyncSession, session_id: UUID) -> SessionRow | None:
        row = (
            (
                await session.execute(
                    text(
                        """
                    SELECT id, csrf_secret_hmac, expires_at, step_up_verified_at
                    FROM auth_sessions WHERE id = :id AND revoked_at IS NULL
                    """
                    ),
                    {"id": session_id},
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else cast(SessionRow, dict(row))

    async def _limit(self, bucket: str, limit: int, window_seconds: int) -> None:
        await enforce_rate_limit(
            self._redis,
            app_env=self._settings.app_env,
            bucket=bucket,
            limit=limit,
            window_seconds=window_seconds,
        )

    def _require_secret(self) -> None:
        if len(self._settings.session_secret) < 32:
            raise Problem(
                503,
                "SERVICE_TEMPORARILY_UNAVAILABLE",
                "Service unavailable",
                "Sign-in is not configured.",
            )


def _rules(
    email: str, password: str, full_name: str, career_stage: str | None
) -> tuple[str, str, str | None]:
    errors: list[IdentityRuleError] = []
    normalized = ""
    name = ""
    stage: str | None = None
    try:
        normalized = normalize_email(email)
    except IdentityRuleError as exc:
        errors.append(exc)
    try:
        name = normalize_full_name(full_name)
    except IdentityRuleError as exc:
        errors.append(exc)
    try:
        stage = parse_career_stage(career_stage)
    except IdentityRuleError as exc:
        errors.append(exc)
    try:
        validate_password(password)
    except IdentityRuleError as exc:
        errors.append(exc)
    if errors:
        raise Problem(
            422,
            "VALIDATION_ERROR",
            "Validation failed",
            errors[0].message,
            errors=[
                FieldError(loc=item.field, code="validation", message=item.message)
                for item in errors
            ],
        )
    return normalized, name, stage


def _validation(exc: IdentityRuleError) -> Problem:
    return Problem(
        422,
        "VALIDATION_ERROR",
        "Validation failed",
        exc.message,
        errors=[FieldError(loc=exc.field, code="validation", message=exc.message)],
    )


def _invalid_credentials() -> Problem:
    return Problem(
        401,
        "AUTH_INVALID_CREDENTIALS",
        "Sign-in failed",
        "The email or password is not valid.",
    )


def _locked(retry_after: int | None) -> Problem:
    headers = {} if retry_after is None else {"Retry-After": str(retry_after)}
    return Problem(
        403,
        "AUTH_ACCOUNT_LOCKED_OR_SUSPENDED",
        "Account unavailable",
        "This account cannot sign in right now.",
        headers=headers,
    )


def _session_required() -> Problem:
    return Problem(401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue.")


def _user_public(user: UserRow) -> dict[str, object]:
    return {
        "id": user["id"],
        "email_display": user["email_display"],
        "full_name": user["full_name"],
        "email_verified": user["email_verified_at"] is not None,
        "status": user["status"],
        "platform_role": user["platform_role"],
        "version": user["version"],
        "created_at": user["created_at"],
    }


def _auth_body(
    user: UserRow,
    csrf: str,
    expires_at: object,
    step_up: object,
    workspaces: list[LinkedWorkspace],
    session_id: UUID | None = None,
) -> dict[str, object]:
    return {
        "user": _user_public(user),
        "session": {
            "session_id": session_id,
            "csrf_token": csrf,
            "expires_at": expires_at,
            "step_up_verified_at": step_up,
        },
        "workspaces": [
            {
                "id": item.id,
                "slug": item.slug,
                "display_name": item.display_name,
                "workspace_kind": item.workspace_kind,
                "role": item.role,
                "primary_profile_id": item.primary_profile_id,
            }
            for item in workspaces
        ],
    }


async def purge_expired_auth_rows(session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session, session.begin():
        await session.execute(
            text(
                """
                DELETE FROM auth_sessions
                WHERE (revoked_at IS NOT NULL AND revoked_at < now() - interval '30 days')
                   OR expires_at < now() - interval '30 days'
                """
            )
        )
        await session.execute(
            text(
                """
                DELETE FROM verification_tokens
                WHERE expires_at < now() - interval '7 days'
                """
            )
        )
