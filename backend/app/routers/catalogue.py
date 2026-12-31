from fastapi import APIRouter

from .. import catalogue
from ..deps import Admin, Db
from ..schemas import (
    AdminCatalogueOut,
    AdminMetalOut,
    CatalogueOut,
    FeesInput,
    FeesOut,
    MetalInput,
    MetalUpdate,
)

router = APIRouter(prefix="/api", tags=["catalogue"])


@router.get("/catalogue")
def public(db: Db) -> CatalogueOut:
    """Public: the website shows metals and prices to visitors. Includes metals that are switched off, because
    older lots still need their names."""
    return CatalogueOut(metals=catalogue.metals(db), fees=catalogue.settings(db))


@router.get("/admin/catalogue")
def everything(admin: Admin, db: Db) -> AdminCatalogueOut:
    return AdminCatalogueOut(metals=catalogue.metals(db), fees=catalogue.settings(db))


@router.post("/admin/metals", status_code=201)
def add_metal(data: MetalInput, admin: Admin, db: Db) -> AdminMetalOut:
    return AdminMetalOut.model_validate(catalogue.add_metal(db, admin, data))


@router.put("/admin/metals/{code}")
def update_metal(code: str, data: MetalUpdate, admin: Admin, db: Db) -> AdminMetalOut:
    return AdminMetalOut.model_validate(catalogue.update_metal(db, admin, code, data))


@router.put("/admin/fees")
def update_fees(data: FeesInput, admin: Admin, db: Db) -> FeesOut:
    return FeesOut.model_validate(catalogue.update_settings(db, admin, data))
