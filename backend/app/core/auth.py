"""Password hashing and login-token helpers for the demo login. Standard library only.

Passwords are hashed with scrypt and a random salt per password. Login tokens and access codes
are stored only as SHA-256 hashes, so a copy of the database can't be used to log in.
"""

import base64
import hashlib
import hmac
import secrets

MIN_PASSWORD_LENGTH = 10
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
SALT_BYTES = 16
KEY_BYTES = 32


class WeakPassword(ValueError):
    pass


def hash_password(password: str) -> str:
    """A storable hash: scrypt$n$r$p$salt$key, with salt and key in base64."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise WeakPassword(f"password must be at least {MIN_PASSWORD_LENGTH} characters")
    salt = secrets.token_bytes(SALT_BYTES)
    key = _scrypt(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P)
    return "$".join(["scrypt", str(SCRYPT_N), str(SCRYPT_R), str(SCRYPT_P), _b64(salt), _b64(key)])


def verify_password(password: str, stored: str) -> bool:
    """True if the password matches the stored hash. A malformed hash never matches."""
    try:
        scheme, n, r, p, salt, key = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(key)
        actual = _scrypt(password, base64.b64decode(salt), int(n), int(r), int(p))
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)


def student_id_for(user_id: str) -> str:
    """The opaque ID sessions are filed under. Interview code never sees the user ID."""
    return hashlib.sha256(user_id.encode()).hexdigest()[:32]


def new_token() -> str:
    """A login token for the cookie. Only its hash is stored."""
    return secrets.token_urlsafe(32)


def sha256_hex(value: str) -> str:
    """How tokens and access codes are stored."""
    return hashlib.sha256(value.encode()).hexdigest()


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=KEY_BYTES)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


# Checked against when the user ID doesn't exist, so a wrong ID takes as long as a wrong password.
# Defined last: it runs hash_password at import time.
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))
