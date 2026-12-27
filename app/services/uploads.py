"""Saving uploaded files safely."""

import hashlib
import re
from pathlib import Path

from anyio import to_thread

from app.core.errors import ApiError

MAX_BYTES = 200 * 1024 * 1024
CHUNK = 1024 * 1024


def safe_filename(name: str | None, extensions: tuple[str, ...]) -> str:
    """Keep only the last path part and harmless characters; check the extension."""
    cleaned = re.sub(r"[^\w.-]", "_", Path((name or "").replace("\\", "/")).name).lstrip(".")
    if not cleaned.lower().endswith(extensions):
        allowed = ", ".join(extensions)
        raise ApiError(422, "validation_error", f"Allowed file types: {allowed}")
    return cleaned[-150:]


async def save(source, folder: Path, filename: str) -> tuple[Path, int, str]:
    """Stream to disk, never overwriting. Returns path, size and sha256."""
    await to_thread.run_sync(lambda: folder.mkdir(parents=True, exist_ok=True))
    digest, size = hashlib.sha256(), 0
    temporary = folder / f".{filename}.part"
    try:
        with temporary.open("wb") as target:
            while chunk := await source.read(CHUNK):
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ApiError(413, "file_too_large", "The file is larger than 200 MB")
                digest.update(chunk)
                await to_thread.run_sync(target.write, chunk)
        if not size:
            raise ApiError(422, "validation_error", "The file is empty")
        final = folder / f"{digest.hexdigest()[:12]}_{filename}"
        temporary.replace(final)
    finally:
        temporary.unlink(missing_ok=True)
    return final, size, digest.hexdigest()
