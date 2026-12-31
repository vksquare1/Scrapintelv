from typing import Literal

from fastapi import APIRouter, Request, Response

from .. import exports
from ..bookings import today
from ..deps import CurrentUser, Db, limit, log_download
from ..errors import AppError

router = APIRouter(prefix="/api/export", tags=["exports"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/{name}.{kind}", dependencies=[limit("export", 60, 3600)])
def export(name: str, kind: Literal["csv", "xlsx"], request: Request, user: CurrentUser, db: Db) -> Response:
    if name not in exports.TABLES:
        raise AppError(404, "notFound")
    roles, build = exports.TABLES[name]
    if user.role not in roles:
        raise AppError(403, "forbidden")
    if user.approval != "approved":
        raise AppError(403, "approvalRequired")
    table = build(db, user)
    content = exports.as_csv(table) if kind == "csv" else exports.as_xlsx(table)
    log_download(request, user, f"export.{name}", rows=len(table[1]))
    return Response(
        content,
        media_type="text/csv; charset=utf-8" if kind == "csv" else XLSX,
        headers={"Content-Disposition": f'attachment; filename="scrapintel-{name}-{today()}.{kind}"'},
    )
