"""Email/password credentials (the only sign-in method).

PBKDF2-HMAC-SHA256 from the standard library — no extra dependency, salted per
password, verified in constant time. Stored format:
``pbkdf2_sha256$<iterations>$<salt_b64>$<hash_b64>``.
"""

import base64
import hashlib
import hmac
import os

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 600_000
_SALT_BYTES = 16
_DKLEN = 32


def hash_password(password: str) -> str:
    salt = os.urandom(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _ITERATIONS, dklen=_DKLEN
    )
    return "$".join(
        (
            _ALGORITHM,
            str(_ITERATIONS),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(digest).decode("ascii"),
        )
    )


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        # Burn the same work as a real check so unknown accounts are not
        # distinguishable by timing.
        hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), b"\x00" * _SALT_BYTES, _ITERATIONS, dklen=_DKLEN
        )
        return False
    try:
        algorithm, iterations, salt_b64, hash_b64 = stored.split("$", 3)
        if algorithm != _ALGORITHM:
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        rounds = int(iterations)
    except (ValueError, TypeError):
        return False
    candidate = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, rounds, dklen=len(expected)
    )
    return hmac.compare_digest(candidate, expected)
