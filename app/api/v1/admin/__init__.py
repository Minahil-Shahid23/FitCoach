"""Admin routes. Every request passes one gate that checks the role and writes the audit log."""

from fastapi import APIRouter, Depends, Request

from app.api.deps import ERROR_RESPONSES, AdminUser, DbDep
from app.api.v1.admin import exercises, system
from app.core.ratelimit import client_ip
from app.services import audit


async def audit_admin_action(request: Request, admin: AdminUser, db: DbDep) -> None:
    """Record every admin request before it runs, so none can be forgotten in a new route."""
    ids = [v for v in request.path_params.values() if str(v).isdigit()]
    audit.record(
        db,
        f"admin:{request.method} {request.url.path}"[:120],
        admin.id,
        client_ip(request),
        target_id=int(ids[0]) if ids else None,
    )
    await db.commit()


router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    responses=ERROR_RESPONSES,
    dependencies=[Depends(audit_admin_action)],
)
for module in (exercises, system):
    router.include_router(module.router)
