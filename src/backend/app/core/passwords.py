"""Argon2id hashing. Parameters match the identity dictionary (DOC-P4-02)."""

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, salt_len=16)


def hash_password(password: str) -> str:
    return _HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return bool(_HASHER.verify(password_hash, password))
    except VerifyMismatchError:
        return False


def dummy_password_hash() -> str:
    """Precomputed work factor for unknown-user and duplicate-email checks."""

    return hash_password("dummy-password-not-a-credential")
