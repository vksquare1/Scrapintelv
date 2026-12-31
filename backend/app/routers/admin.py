from typing import Literal

from fastapi import APIRouter
from sqlalchemy import func, or_, select, true

from .. import accounts, bookings, listings, privacy
from ..deps import Admin, Config, Db
from ..models import Application, AuditEntry, Booking, Lot, Organisation, PrivacyRequest, User
from ..paging import PageNumber, SearchText, lot_search, paginate
from ..schemas import (
    AdminLotOut,
    AdminUserOut,
    ApplicationOut,
    ApplicationPage,
    AuditOut,
    DecisionInput,
    LotBase,
    Page,
    PrivacyDecision,
    PrivacyRequestOut,
    RemovalInput,
    StatusInput,
    UserOut,
)  # fmt: skip

router = APIRouter(prefix="/api/admin", tags=["admin"])
PAGE_SIZE = 10


PERSON = (User.name, User.email, Organisation.name)


def _matches(q: str, *columns):
    term = q.strip()
    return or_(*(column.icontains(term, autoescape=True) for column in columns)) if term else true()


def _out(application: Application) -> ApplicationOut:
    return ApplicationOut(
        id=application.id, status=application.status, reason=application.reason,
        submitted_at=application.submitted_at, reviewed_at=application.reviewed_at,
        user=UserOut.of(application.user),
    )  # fmt: skip


@router.get("/applications")
def applications(
    admin: Admin,
    db: Db,
    status: Literal["pending", "approved", "rejected", "all"] = "pending",
    q: SearchText = "",
    page: PageNumber = 1,
) -> ApplicationPage:
    # Unconfirmed emails stay out of the queue: anyone could have typed them.
    verified = User.email_verified_at.is_not(None)
    query = select(Application).join(Application.user).join(User.organisation).where(verified)
    if status != "all":
        query = query.where(Application.status == status)
    query = query.where(_matches(q, *PERSON))
    pending = db.scalar(
        select(func.count()).select_from(Application).join(Application.user)
        .where(verified, Application.status == "pending")
    )  # fmt: skip
    oldest_first = status == "pending"
    order = Application.submitted_at.asc() if oldest_first else Application.submitted_at.desc()
    result = paginate(db, query.order_by(order, Application.id), page, PAGE_SIZE, _out)
    return ApplicationPage(**result, pending=pending)


@router.post("/applications/{application_id}/decision")
def decide(
    application_id: str, data: DecisionInput, admin: Admin, db: Db, settings: Config
) -> ApplicationOut:
    return _out(accounts.decide(db, settings, admin, application_id, data.status, data.reason))


# --- Users ------------------------------------------------------------------------------------------


def _user(db: Db, user: User) -> AdminUserOut:
    count = 0
    if user.role != "admin":
        still_open = Booking.status.not_in(bookings.FINISHED)
        count = db.scalar(select(func.count(Booking.id)).where(bookings.visible_to(user), still_open))
    return AdminUserOut(
        user=UserOut.of(user), state=user.state, verified=user.email_verified_at is not None,
        open_bookings=count, created_at=user.created_at, last_login_at=user.last_login_at,
    )  # fmt: skip


@router.get("/users")
def users(
    admin: Admin,
    db: Db,
    q: SearchText = "",
    role: Literal["all", "buyer", "seller", "inspector", "admin"] = "all",
    status: Literal["all", "active", "suspended", "deleted"] = "all",
    page: PageNumber = 1,
) -> Page[AdminUserOut]:
    query = select(User).join(User.organisation).where(_matches(q, *PERSON))
    if role != "all":
        query = query.where(User.role == role)
    if status == "deleted":
        query = query.where(User.deleted_at.is_not(None))
    elif status != "all":
        query = query.where(User.status == status, User.deleted_at.is_(None))
    query = query.order_by(User.created_at.desc(), User.id)
    return Page(**paginate(db, query, page, 12, lambda user: _user(db, user)))


@router.post("/users/{user_id}/status")
def set_status(user_id: str, data: StatusInput, admin: Admin, db: Db, settings: Config) -> AdminUserOut:
    return _user(db, accounts.set_status(db, settings, admin, user_id, data.status, data.reason))


# --- Lots -------------------------------------------------------------------------------------------


def _lot(lot: Lot) -> AdminLotOut:
    return AdminLotOut(
        **LotBase.model_validate(lot).model_dump(),
        company=lot.seller.organisation.name,
        updated_at=lot.updated_at,
    )


@router.get("/lots")
def lots(
    admin: Admin,
    db: Db,
    q: SearchText = "",
    status: Literal["published", "withdrawn"] = "published",
    page: PageNumber = 1,
) -> Page[AdminLotOut]:
    # Drafts are left out: nobody but the seller has seen them.
    query = select(Lot).where(Lot.status == status, lot_search(q)).order_by(Lot.updated_at.desc(), Lot.id)
    return Page(**paginate(db, query, page, 12, _lot))


@router.post("/lots/{lot_id}/remove")
def remove_lot(lot_id: str, data: RemovalInput, admin: Admin, db: Db, settings: Config) -> AdminLotOut:
    return _lot(listings.take_down(db, settings, admin, lot_id, data.reason))


# --- Activity and privacy ---------------------------------------------------------------------------


@router.get("/audit")
def activity(admin: Admin, db: Db, q: SearchText = "", page: PageNumber = 1) -> Page[AuditOut]:
    query = select(AuditEntry, User).outerjoin(User, User.id == AuditEntry.actor_id)
    query = query.where(_matches(q, AuditEntry.action, AuditEntry.target_id, User.name, User.email))

    def convert(entry: AuditEntry, actor: User | None) -> AuditOut:
        return AuditOut(
            id=entry.id, created_at=entry.created_at, action=entry.action, target_id=entry.target_id,
            data=entry.data, actor=actor.name if actor else None,
            email=actor.email if actor and not actor.deleted_at else None,
        )  # fmt: skip

    return Page(**paginate(db, query.order_by(AuditEntry.id.desc()), page, 25, convert))


def _request(request: PrivacyRequest) -> PrivacyRequestOut:
    user = request.user
    return PrivacyRequestOut(
        id=request.id, status=request.status, reason=request.reason, created_at=request.created_at,
        handled_at=request.handled_at, role=user.role, company=user.organisation.name, name=user.name,
        email=None if user.deleted_at else user.email,
    )  # fmt: skip


@router.get("/privacy")
def privacy_requests(
    admin: Admin,
    db: Db,
    status: Literal["pending", "completed", "rejected", "withdrawn", "all"] = "pending",
    page: PageNumber = 1,
) -> Page[PrivacyRequestOut]:
    query = select(PrivacyRequest).order_by(PrivacyRequest.created_at.desc(), PrivacyRequest.id)
    if status != "all":
        query = query.where(PrivacyRequest.status == status)
    return Page(**paginate(db, query, page, 12, _request))


@router.post("/privacy/{request_id}/decision")
def decide_privacy(
    request_id: str, data: PrivacyDecision, admin: Admin, db: Db, settings: Config
) -> PrivacyRequestOut:
    return _request(privacy.decide(db, settings, admin, request_id, data.status, data.reason))
