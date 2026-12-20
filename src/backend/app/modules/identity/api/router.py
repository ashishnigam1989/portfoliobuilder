"""Identity HTTP routes."""

from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.core.problems import Problem
from app.core.tokens import uuid7
from app.http.deps import client_ip_prefix, require_csrf, require_step_up, user_agent_summary
from app.modules.identity.api.schemas import (
    AccountDeletionRequest,
    AuthSessionResponse,
    ChangePasswordRequest,
    EmailRequest,
    LoginRequest,
    OAuthCallbackRequest,
    PasswordResetConfirm,
    RegisterRequest,
    StepUpVerifyRequest,
    TokenRequest,
    UpdateMeRequest,
)
from app.modules.identity.application.service import IdentityService, QuietAccept, SessionIssued

router = APIRouter(prefix="/api/v1", tags=["identity"])


def _service(request: Request) -> IdentityService:
    service = request.app.state.identity_service
    if not isinstance(service, IdentityService):
        raise RuntimeError("identity service is not configured")
    return service


def _correlation(request: Request) -> UUID:
    raw = getattr(request.state, "request_id", None)
    try:
        return UUID(str(raw))
    except (TypeError, ValueError):
        return uuid7()


def _set_cookie(response: Response, request: Request, raw_token: str) -> None:
    settings = request.app.state.settings
    response.set_cookie(
        key=settings.session_cookie_name(),
        value=raw_token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.use_secure_cookie(),
        samesite="lax",
        path="/",
    )


def _clear_cookie(response: Response, request: Request) -> None:
    settings = request.app.state.settings
    response.delete_cookie(
        key=settings.session_cookie_name(),
        path="/",
        httponly=True,
        secure=settings.use_secure_cookie(),
        samesite="lax",
    )


def _unavailable(provider: str, request: Request) -> None:
    enabled = request.app.state.settings.enabled_oauth_providers()
    if provider.upper() not in enabled:
        raise Problem(
            404,
            "PROVIDER_NOT_ENABLED",
            "Provider unavailable",
            "This sign-in provider is not available.",
        )


@router.post(
    "/auth/register",
    operation_id="identity_register_user",
    response_model=AuthSessionResponse,
    status_code=201,
)
async def register_user(body: RegisterRequest, request: Request) -> JSONResponse:
    result = await _service(request).register(
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        career_stage=body.initial_career_stage,
        ip_prefix=client_ip_prefix(request),
        user_agent=user_agent_summary(request),
        correlation_id=_correlation(request),
    )
    if isinstance(result, QuietAccept):
        return JSONResponse(
            status_code=202, content={"status": "accepted", "detail": result.detail}
        )
    response = JSONResponse(status_code=201, content=jsonable_encoder(result.body))
    _set_cookie(response, request, result.raw_token)
    return response


@router.post(
    "/auth/login",
    operation_id="identity_login_password",
    response_model=AuthSessionResponse,
)
async def login(body: LoginRequest, request: Request) -> JSONResponse:
    result: SessionIssued = await _service(request).login(
        email=body.email,
        password=body.password,
        ip_prefix=client_ip_prefix(request),
        user_agent=user_agent_summary(request),
        correlation_id=_correlation(request),
    )
    response = JSONResponse(status_code=200, content=jsonable_encoder(result.body))
    _set_cookie(response, request, result.raw_token)
    return response


@router.post("/auth/email-verification/confirm", operation_id="identity_confirm_email")
async def confirm_email(body: TokenRequest, request: Request) -> dict[str, str]:
    return await _service(request).confirm_email(body.token, _correlation(request))


@router.post(
    "/auth/email-verification/resend", operation_id="identity_resend_verification", status_code=202
)
async def resend_verification(request: Request) -> dict[str, str]:
    require_csrf(request)
    result = await _service(request).resend_verification(request.state.principal.user_id)
    return {"status": "accepted", "detail": result.detail}


@router.post("/auth/logout", operation_id="identity_logout_current", status_code=204)
async def logout(request: Request) -> Response:
    principal = require_csrf(request)
    await _service(request).logout(principal.user_id, principal.session_id, _correlation(request))
    response = Response(status_code=204)
    _clear_cookie(response, request)
    return response


@router.post("/auth/logout-all", operation_id="identity_logout_all_sessions")
async def logout_all(request: Request) -> JSONResponse:
    principal = require_csrf(request)
    body = await _service(request).logout_all(principal.user_id, _correlation(request))
    response = JSONResponse(status_code=200, content=body)
    _clear_cookie(response, request)
    return response


@router.get(
    "/auth/session",
    operation_id="identity_get_current_session",
    response_model=AuthSessionResponse,
)
async def current_session(request: Request) -> dict[str, object]:
    principal = request.state.principal
    if principal is None:
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    return await _service(request).current_session(principal.user_id, principal.session_id)


@router.post(
    "/auth/password-reset/request", operation_id="identity_request_password_reset", status_code=202
)
async def request_password_reset(body: EmailRequest, request: Request) -> dict[str, str]:
    result = await _service(request).request_password_reset(body.email, client_ip_prefix(request))
    return {"status": "accepted", "detail": result.detail}


@router.post("/auth/password-reset/confirm", operation_id="identity_confirm_password_reset")
async def confirm_password_reset(body: PasswordResetConfirm, request: Request) -> dict[str, str]:
    return await _service(request).confirm_password_reset(
        body.token, body.password, _correlation(request)
    )


@router.post(
    "/auth/step-up/challenge", operation_id="identity_issue_step_up_challenge", status_code=202
)
async def step_up_challenge(request: Request) -> dict[str, str]:
    principal = require_csrf(request)
    result = await _service(request).issue_step_up_challenge(principal.user_id)
    return {"status": "accepted", "detail": result.detail}


@router.post("/auth/step-up/verify", operation_id="identity_verify_step_up")
async def step_up_verify(body: StepUpVerifyRequest, request: Request) -> dict[str, object]:
    principal = require_csrf(request)
    return await _service(request).verify_step_up(
        principal.user_id,
        principal.session_id,
        password=body.password,
        challenge_code=body.challenge_code,
        correlation_id=_correlation(request),
    )


@router.get("/auth/oauth/{provider}/authorize", operation_id="identity_oauth_authorize")
async def oauth_authorize(provider: str, request: Request) -> dict[str, str]:
    _unavailable(provider, request)
    return {"authorization_url": ""}


@router.post("/auth/oauth/{provider}/callback", operation_id="identity_oauth_callback")
async def oauth_callback(
    provider: str, body: OAuthCallbackRequest, request: Request
) -> dict[str, str]:
    _unavailable(provider, request)
    return {"status": "unavailable"}


@router.get("/users/me", operation_id="identity_get_me")
async def get_me(request: Request) -> dict[str, object]:
    principal = request.state.principal
    if principal is None:
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    return await _service(request).get_me(principal.user_id)


@router.patch("/users/me", operation_id="identity_update_me")
async def update_me(body: UpdateMeRequest, request: Request) -> dict[str, object]:
    principal = require_csrf(request)
    from app.core.versions import required_version

    version = required_version(request.headers.get("if-match"), body.version)
    return await _service(request).update_me(
        principal.user_id, body.full_name, version, _correlation(request)
    )


@router.post("/users/me/password", operation_id="identity_change_password")
async def change_password(body: ChangePasswordRequest, request: Request) -> dict[str, str]:
    principal = require_step_up(request)
    return await _service(request).change_password(
        principal.user_id,
        principal.session_id,
        body.current_password,
        body.new_password,
        _correlation(request),
    )


@router.get("/users/me/sessions", operation_id="identity_list_my_sessions")
async def list_sessions(request: Request) -> dict[str, object]:
    principal = request.state.principal
    if principal is None:
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    return await _service(request).list_sessions(principal.user_id, principal.session_id)


@router.delete(
    "/users/me/sessions/{session_id}", operation_id="identity_revoke_session", status_code=204
)
async def revoke_session(session_id: UUID, request: Request) -> Response:
    principal = require_csrf(request)
    found = await _service(request).revoke_session(
        principal.user_id, session_id, _correlation(request)
    )
    if not found:
        raise Problem(404, "RESOURCE_NOT_FOUND", "Not found", "Session was not found.")
    return Response(status_code=204)


@router.delete(
    "/users/me/oauth-accounts/{oauth_account_id}",
    operation_id="identity_unlink_oauth_account",
    status_code=204,
)
async def unlink_oauth(oauth_account_id: UUID, request: Request) -> Response:
    principal = require_step_up(request)
    await _service(request).unlink_oauth(principal.user_id, oauth_account_id, _correlation(request))
    return Response(status_code=204)


@router.post(
    "/users/me/deletion-requests", operation_id="identity_request_account_deletion", status_code=202
)
async def request_account_deletion(body: AccountDeletionRequest, request: Request) -> JSONResponse:
    principal = require_step_up(request)
    from app.core.idempotency import finish_idempotent, require_idempotency_key, start_idempotent
    from app.core.tokens import sha256_hex

    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    replay = await start_idempotent(
        request.app.state.redis_cache,
        app_env=request.app.state.settings.app_env,
        scope=f"account-delete:{principal.user_id}",
        key=key,
        payload_hash=payload_hash,
    )
    if replay is not None:
        response = JSONResponse(status_code=replay["status"], content=replay["body"])
        response.headers["Idempotency-Replayed"] = "true"
        return response
    payload = await _service(request).request_account_deletion(
        principal.user_id,
        confirmation=body.confirmation_slug,
        reason=body.reason,
        correlation_id=_correlation(request),
    )
    encoded = jsonable_encoder(payload)
    await finish_idempotent(
        request.app.state.redis_cache,
        app_env=request.app.state.settings.app_env,
        scope=f"account-delete:{principal.user_id}",
        key=key,
        payload_hash=payload_hash,
        status=202,
        body=encoded,
    )
    response = JSONResponse(status_code=202, content=encoded)
    _clear_cookie(response, request)
    return response


@router.post("/users/me/deletion-requests/cancel", operation_id="identity_cancel_account_deletion")
async def cancel_account_deletion(request: Request) -> dict[str, str]:
    principal = request.state.principal
    if principal is None:
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    require_csrf(request)
    return await _service(request).cancel_account_deletion(principal.user_id, _correlation(request))
