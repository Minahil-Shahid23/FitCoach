"""Password hashing and tokens (spec section 11)."""

import hashlib
import secrets
from datetime import timedelta

import bcrypt
import jwt

from app.core.clock import utcnow
from app.core.config import get_settings

ALGORITHM = "HS256"
# bcrypt only reads the first 72 bytes, so longer passwords are refused instead of cut silently.
MAX_PASSWORD_BYTES = 72
MIN_PASSWORD_LENGTH = 8
COMMON_PASSWORDS = frozenset(
    "password1 password12 password123 passw0rd qwerty123 qwerty1234 abc12345 abcd1234 "
    "letmein123 welcome123 iloveyou1 admin1234 12345678a 1q2w3e4r 1qaz2wsx pakistan123 "
    "fitness123 workout123 changeme1 trustno1".split()
)


def password_problem(password: str) -> str | None:
    """Explain why a password is not acceptable, or None if it is."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must have at least {MIN_PASSWORD_LENGTH} characters"
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        return "Password is too long"
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        return "Password needs at least one letter and one digit"
    if password.lower() in COMMON_PASSWORDS:
        return "Password is too common"
    return None


def hash_password(password: str) -> str:
    """Slow by design. Call it from a worker thread so the event loop is not blocked."""
    rounds = get_settings().BCRYPT_ROUNDS
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    """Check a password against its hash."""
    encoded = password.encode()
    if len(encoded) > MAX_PASSWORD_BYTES:
        return False
    return bcrypt.checkpw(encoded, password_hash.encode())


def create_access_token(user_id: int, role: str) -> str:
    """Short-lived signed token sent with every request."""
    now = utcnow()
    claims = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=get_settings().ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(claims, get_settings().JWT_SECRET, algorithm=ALGORITHM)


def decode_access_token(token: str) -> int | None:
    """Return the user id, or None for anything wrong (expired, forged, other type)."""
    try:
        claims = jwt.decode(
            token,
            get_settings().JWT_SECRET,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "iat"]},
        )
        if claims.get("type") != "access":
            return None
        return int(claims["sub"])
    except (jwt.PyJWTError, ValueError):
        return None


def new_token() -> str:
    """Random opaque token for refresh, reset and verification links."""
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    """SHA-256 is enough here: the input is long random data, not a guessable password."""
    return hashlib.sha256(token.encode()).hexdigest()
