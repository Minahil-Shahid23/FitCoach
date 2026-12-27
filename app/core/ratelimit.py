"""Rate limiting with slowapi's in-memory store (one process; Redis is out of scope)."""

from fastapi import Request
from slowapi import Limiter

from app.core.config import get_settings


def client_ip(request: Request) -> str:
    """The caller's address.

    X-Forwarded-For can be typed by anyone, so it is only believed when the app is configured to
    sit behind a reverse proxy. The last entry is the one that proxy added itself.
    """
    if get_settings().TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def user_or_ip(request: Request) -> str:
    """Per-user limits (chat). The auth dependency stores user_id on the request."""
    user_id = getattr(request.state, "user_id", None)
    return f"user:{user_id}" if user_id else client_ip(request)


limiter = Limiter(key_func=client_ip)
