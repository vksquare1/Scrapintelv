"""Manual, provenance-labelled UN Comtrade import for one trade corridor.

No external network call and no invented observations. Import requires approved admin
and approved data source access; real data never appears on the public demo.
"""

from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import Field
from sqlalchemy import select

from ..accounts import audit
from ..db import now
from ..deps import Admin, Config, Db
from ..errors import AppError
from ..models import TradeObservation
from ..schemas import Input

router = APIRouter(prefix="/api", tags=["reported trade"])
Hs = Literal["7404", "7602", "7902"]


class TradeRow(Input):
    hs: Hs
    period: date
    net_weight_kg: Annotated[int, Field(ge=0, le=2_000_000_000)]
    estimated: bool = False


class TradeImport(Input):
    reporter: Literal["Germany"]
    flow: Literal["Exports"]
    partner: Literal["India"]
    rows: Annotated[list[TradeRow], Field(min_length=1, max_length=600)]


@router.post("/admin/trade/import")
def import_rows(data: TradeImport, admin: Admin, db: Db, settings: Config):
    if settings.env == "demo":
        raise AppError(403, "demoClosed")
    keys = [(row.hs, row.period) for row in data.rows]
    if len(set(keys)) != len(keys) or any(
        p.day != 1 or p.year < 1900 or p >= datetime.now(UTC).date().replace(day=1) for _, p in keys
    ):
        raise AppError(422, "checkFields")
    inserted = revised = unchanged = 0
    for row in data.rows:
        record = db.get(TradeObservation, (row.hs, row.period))
        if record is None:
            db.add(TradeObservation(**row.model_dump(), imported_by=admin.id))
            inserted += 1
        elif (record.net_weight_kg, record.estimated) == (row.net_weight_kg, row.estimated):
            unchanged += 1
        else:
            audit(
                db,
                admin,
                "trade.revised",
                None,
                hs=row.hs,
                period=row.period.isoformat(),
                previous_kg=record.net_weight_kg,
                new_kg=row.net_weight_kg,
            )
            record.net_weight_kg, record.estimated = row.net_weight_kg, row.estimated
            record.imported_at, record.imported_by = now(), admin.id
            revised += 1
    audit(db, admin, "trade.imported", None, inserted=inserted, revised=revised, unchanged=unchanged)
    db.commit()
    return {"inserted": inserted, "revised": revised, "unchanged": unchanged}


def series(db: Db, hs: Hs, months: int):
    rows = db.scalars(
        select(TradeObservation)
        .where(TradeObservation.hs == hs)
        .order_by(TradeObservation.period.desc())
        .limit(months)
    ).all()
    if not rows:
        return []
    last = rows[0].period
    by_period = {r.period: r for r in rows}
    line = []
    for offset in range(months - 1, -1, -1):
        year, month = divmod(last.year * 12 + last.month - 1 - offset, 12)
        period = date(year, month + 1, 1)
        if period < min(by_period):
            continue
        row = by_period.get(period)
        line.append(
            {
                "period": period,
                "net_weight_kg": row.net_weight_kg if row else None,
                "tonnes": row.net_weight_kg / 1000 if row else None,
                "estimated": row.estimated if row else None,
                "imported_at": row.imported_at if row else None,
            }
        )
    return line


@router.get("/public/trade")
def get_trade(db: Db, settings: Config, hs: Hs = "7902", months: Annotated[int, Query(ge=2, le=60)] = 12):
    rows = [] if settings.env == "demo" else series(db, hs, months)
    return {
        "hs": hs,
        "reporter": "Germany",
        "flow": "Exports",
        "partner": "India",
        "source": "UN Comtrade — administrator CSV import",
        "source_url": "https://comtrade.un.org/en/",
        "items": rows,
    }
