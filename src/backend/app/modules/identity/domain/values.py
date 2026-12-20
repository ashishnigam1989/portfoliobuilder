"""Pure identity rules. No framework imports."""

import re

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CAREER_STAGES = frozenset(
    {
        "STUDENT",
        "FRESHER",
        "WORKING_PROFESSIONAL",
        "DEVELOPER",
        "DESIGNER",
        "FREELANCER",
        "CONSULTANT",
        "FOUNDER",
        "OTHER",
    }
)
OAUTH_PROVIDERS = frozenset({"GOOGLE", "GITHUB", "LINKEDIN", "OIDC_ENTERPRISE", "SAML_ENTERPRISE"})


class IdentityRuleError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 320 or _EMAIL.fullmatch(email) is None:
        raise IdentityRuleError("email", "Enter a valid email address.")
    return email


def normalize_full_name(value: str) -> str:
    name = " ".join(value.split())
    if not 1 <= len(name) <= 120:
        raise IdentityRuleError("full_name", "Name must be 1 to 120 characters.")
    return name


def validate_password(password: str) -> None:
    if not 12 <= len(password) <= 200:
        raise IdentityRuleError("password", "Password must be 12 to 200 characters.")


def parse_career_stage(value: str | None) -> str | None:
    if value is None:
        return None
    if value not in CAREER_STAGES:
        raise IdentityRuleError("initial_career_stage", "Career stage is not recognized.")
    return value
