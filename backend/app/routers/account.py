from fastapi import APIRouter, Request, Response
from sqlalchemy import select

from .. import accounts, privacy
from ..bookings import today
from ..deps import Config, CurrentUser, Db, limit, log_download
from ..models import PrivacyRequest
from ..schemas import CompanyFields, DeletionOut, Ok, PasswordInput, ProfileInput, UserOut

router = APIRouter(prefix="/api/account", tags=["account"])


@router.patch("/profile")
def update_profile(data: ProfileInput, user: CurrentUser, db: Db) -> UserOut:
    # Company details were checked during approval, so they can't be edited here.
    user.name, user.phone = data.name, data.phone
    accounts.audit(db, user, "account.profile_updated", user.id)
    db.commit()
    return UserOut.of(user)


@router.put("/application")
def resubmit_application(data: CompanyFields, user: CurrentUser, db: Db) -> UserOut:
    return UserOut.of(accounts.resubmit(db, user, data))


@router.get("/data.zip", dependencies=[limit("own-data", 10, 3600)])
def own_data(request: Request, user: CurrentUser, db: Db, settings: Config) -> Response:
    content = privacy.copy_of_data(db, settings, user)
    log_download(request, user, "privacy.data_downloaded")
    name = f"scrapintel-my-data-{today()}.zip"
    return Response(
        content,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/deletion")
def deletion(user: CurrentUser, db: Db) -> DeletionOut:
    query = select(PrivacyRequest).where(PrivacyRequest.user_id == user.id)
    latest = db.scalar(query.order_by(PrivacyRequest.created_at.desc()).limit(1))
    if not latest:
        return DeletionOut()
    return DeletionOut(status=latest.status, reason=latest.reason, created_at=latest.created_at)


# Limited like a sign-in, because it checks the password.
@router.post("/deletion", dependencies=[limit("deletion", 10, 3600)])
def request_deletion(data: PasswordInput, user: CurrentUser, db: Db, settings: Config) -> DeletionOut:
    request = privacy.request_deletion(db, settings, user, data.password)
    return DeletionOut(status=request.status, created_at=request.created_at)


@router.post("/deletion/withdraw")
def withdraw_deletion(user: CurrentUser, db: Db) -> Ok:
    privacy.withdraw(db, user)
    return Ok()
