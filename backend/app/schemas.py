import re
from datetime import UTC, date, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)
from pydantic_core import PydanticCustomError

from .models import User
from .security import password_ok

EMAIL = re.compile(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(\.[a-z0-9-]+)+")
PHONE = re.compile(r"\+?[0-9][0-9 ()/.-]{5,38}")
# Control characters, and marks that make text display in another order than it is stored.
HIDDEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def _email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not EMAIL.fullmatch(value):
        raise PydanticCustomError("invalidEmail", "invalid email")
    return value


def _phone(value: str) -> str:
    if not PHONE.fullmatch(value):
        raise PydanticCustomError("invalidPhone", "invalid phone")
    return value


def _visible(value: str) -> str:
    if HIDDEN.search(value):
        raise ValueError("hidden characters")
    return value


def text(maximum: int, minimum: int = 0):
    """Several lines."""
    limits = StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)
    return Annotated[str, limits, AfterValidator(_visible)]


def line(maximum: int, minimum: int = 1):
    """One line: line breaks would let someone shape the emails and files their text ends up in."""
    join = BeforeValidator(lambda value: " ".join(value.split()) if isinstance(value, str) else value)
    return Annotated[text(maximum, minimum), join]


Email = Annotated[str, AfterValidator(_email)]
Phone = Annotated[line(40), AfterValidator(_phone)]
MetalCode = Annotated[str, Field(min_length=1, max_length=20)]
# Strength is checked separately; this bound only stops oversized input from reaching the hasher.
Password = Annotated[str, Field(min_length=1, max_length=128)]
Token = Annotated[str, Field(min_length=20, max_length=100)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CompanyFields(Input):
    company: line(120, 2)
    city: line(100, 2)
    registration: line(160, 2)
    details: text(1000, 10)


class RegisterInput(CompanyFields):
    # Admin is deliberately absent: administrators are created from the command line.
    role: Literal["buyer", "seller", "inspector"]
    name: line(100, 2)
    email: Email
    phone: Phone
    password: Password  # Declared after email, which the check below needs.

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str, info) -> str:
        if not password_ok(value, info.data.get("email", "")):
            raise PydanticCustomError("weakPassword", "weak password")
        return value


class LoginInput(Input):
    email: Email
    password: Password


class EmailInput(Input):
    email: Email


class TokenInput(Input):
    token: Token


class TokenPasswordInput(TokenInput):
    password: Password


class ChangePasswordInput(Input):
    current: Password
    password: Password


class ProfileInput(Input):
    name: line(100, 2)
    phone: Phone


class DecisionInput(Input):
    status: Literal["approved", "rejected"]
    reason: text(1000) = ""


class UserOut(BaseModel):
    id: str
    email: str
    role: str
    name: str
    phone: str
    company: str
    city: str
    country: str
    registration: str
    approval: str
    details: str | None
    reason: str | None

    @classmethod
    def of(cls, user: User) -> Self:
        org, application = user.organisation, user.application
        return cls(
            id=user.id, email=user.email, role=user.role, name=user.name, phone=user.phone,
            company=org.name, city=org.city, country=org.country, registration=org.registration,
            approval=user.approval,
            details=application.details if application else None,
            reason=application.reason if application else None,
        )  # fmt: skip


class SessionOut(BaseModel):
    user: UserOut | None
    csrf: str | None = None


class ApplicationOut(BaseModel):
    id: str
    status: str
    reason: str | None
    submitted_at: datetime
    reviewed_at: datetime | None
    user: UserOut


class LotFields(Input):
    metal: MetalCode
    grade: line(100, 2)
    quantity_kg: Annotated[int, Field(ge=1, le=1_000_000_000)]
    price_cents: Annotated[int, Field(ge=1, le=100_000_000)]
    city: line(100, 2)
    spec: text(1500, 5)
    photo_id: Annotated[str, Field(max_length=36)] | None = None
    status: Literal["draft", "published"] = "draft"


class LotVersion(Input):
    """Which version the person was looking at, so one tab can't overwrite another."""

    version: Annotated[int, Field(ge=1)]


class LotUpdate(LotFields, LotVersion):
    pass


class ContactAnswer(Input):
    status: Literal["accepted", "declined"]


class LotBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    metal: str
    hs: str
    grade: str
    quantity_kg: int
    price_cents: int
    city: str
    spec: str
    photo_id: str | None
    status: str


class SellerLotOut(LotBase):
    version: int
    can_undo: bool
    can_redo: bool
    updated_at: datetime
    published_at: datetime | None


class MarketLotOut(LotBase):
    company: str
    published_at: datetime
    saved: bool
    contact: str | None


class RevisionOut(BaseModel):
    version: int
    status: str
    created_at: datetime
    metal: str
    grade: str
    quantity_kg: int
    price_cents: int
    city: str
    spec: str


class PersonOut(BaseModel):
    name: str
    email: str
    phone: str


class ContactOut(BaseModel):
    id: str
    status: str
    created_at: datetime
    responded_at: datetime | None
    lot: LotBase
    company: str
    city: str
    country: str
    person: PersonOut | None


class Page[Item](BaseModel):
    items: list[Item]
    total: int
    page: int
    pages: int


class BookingInput(Input):
    site: line(200, 5)
    visit_date: date
    scope: text(1500, 5)


class PaymentInput(Input):
    outcome: Literal["success", "failure"]


class AssignInput(Input):
    inspector_id: Annotated[str, Field(max_length=36)]


class JobAnswer(Input):
    status: Literal["accepted", "declined"]
    reason: text(500) = ""


class ReportInput(Input):
    """Everything is optional while drafting; submitting checks that it is complete."""

    version: Annotated[int, Field(ge=0)]  # 0 when no draft exists yet
    observed: text(1500) = ""
    quantity_kg: Annotated[int, Field(ge=0, le=1_000_000_000)] | None = None
    contamination: text(500) = ""
    method: text(500) = ""
    findings: text(2000) = ""
    verdict: Literal["conforms", "variance", "inconclusive"] | None = None
    photo_ids: Annotated[list[Annotated[str, Field(max_length=36)]], Field(max_length=6)] = []


class InspectorSettings(Input):
    available: bool
    metals: Annotated[list[MetalCode], Field(min_length=1, max_length=100)]


class BookingSummary(BaseModel):
    id: str
    status: str
    lot: dict
    site: str
    visit_date: date
    created_at: datetime
    buyer: str
    seller: str
    inspector: str | None


class ReportOut(BaseModel):
    status: str
    version: int
    observed: str
    quantity_kg: int | None
    contamination: str
    method: str
    findings: str
    verdict: str | None
    photo_ids: list[str]
    submitted_at: datetime | None


class BookingOut(BookingSummary):
    scope: str
    fee_cents: int | None
    decline_reason: str | None
    actions: list[str]
    report: ReportOut | None


class PaymentOut(BaseModel):
    id: str
    booking_id: str | None
    kind: str
    company: str
    amount_cents: int
    currency: str
    status: str
    created_at: datetime
    refunded_at: datetime | None


class InspectorOut(BaseModel):
    id: str
    name: str
    city: str
    available: bool
    metals: list[str]
    open_jobs: int


class ApplicationPage(Page[ApplicationOut]):
    pending: int


class NoticeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str
    detail: str
    link: str
    created_at: datetime
    read_at: datetime | None


class NoticePage(Page[NoticeOut]):
    unread: int


class NoticesSeen(Input):
    # Bounded, because the first and last years overflow when converted to UTC.
    until: Annotated[
        AwareDatetime, Field(ge=datetime(2000, 1, 1, tzinfo=UTC), le=datetime(9000, 1, 1, tzinfo=UTC))
    ]


class SubscriptionPayment(PaymentInput):
    price_cents: int  # The price on the buyer's screen


class RenewalInput(Input):
    renews: bool


class SubscriptionOut(BaseModel):
    status: Literal["none", "active", "ending", "expired"]
    until: datetime | None
    price_cents: int


class MarketPriceInput(Input):
    metal: MetalCode
    price_cents: Annotated[int, Field(ge=1, le=100_000_000)]
    observed_on: date
    source: line(200, 3)


class MarketPriceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    metal: str
    price_cents: int
    observed_on: date
    source: str


class AskingPrices(BaseModel):
    """What sellers on the platform currently ask, in EUR cents per tonne."""

    lots: int
    low: int
    median: int
    high: int


class MetalIntel(BaseModel):
    metal: str
    hs: str
    history: list[MarketPriceOut]
    asking: AskingPrices | None


class StatusInput(Input):
    status: Literal["active", "suspended"]
    reason: text(1000) = ""


class AdminUserOut(BaseModel):
    user: UserOut
    state: str
    verified: bool
    open_bookings: int
    created_at: datetime
    last_login_at: datetime | None


class RemovalInput(Input):
    reason: text(1000, 3)


class AdminLotOut(LotBase):
    company: str
    updated_at: datetime


class AuditOut(BaseModel):
    id: int
    created_at: datetime
    actor: str | None
    email: str | None
    action: str
    target_id: str | None
    data: dict | None


class PasswordInput(Input):
    password: Password


class PrivacyDecision(Input):
    status: Literal["completed", "rejected"]
    reason: text(1000) = ""


class DeletionOut(BaseModel):
    """The newest request to delete the account, if there is one."""

    status: str | None = None
    reason: str | None = None
    created_at: datetime | None = None


class PrivacyRequestOut(BaseModel):
    id: str
    status: str
    reason: str | None
    created_at: datetime
    handled_at: datetime | None
    role: str
    company: str
    name: str
    email: str | None


class MetalInput(Input):
    hs: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{4,10}$")]
    name_en: line(60, 2)
    name_de: line(60, 2)
    name_hi: line(60, 2)
    synonyms: line(200, 0) = ""
    active: bool = True


class MetalUpdate(MetalInput):
    version: Annotated[int, Field(ge=1)]


class MetalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    hs: str
    name_en: str
    name_de: str
    name_hi: str
    active: bool


class AdminMetalOut(MetalOut):
    synonyms: str
    version: int


Rate = Annotated[float, Field(gt=0, le=100_000, allow_inf_nan=False)]


class FeesInput(Input):
    inspection_fee_cents: Annotated[int, Field(ge=1, le=100_000_000)]
    plan_cents: Annotated[int, Field(ge=1, le=100_000_000)]
    usd_rate: Rate
    inr_rate: Rate
    rates_date: date
    version: Annotated[int, Field(ge=1)]


class FeesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    inspection_fee_cents: int
    plan_cents: int
    usd_rate: float
    inr_rate: float
    rates_date: date
    version: int


class CatalogueOut(BaseModel):
    metals: list[MetalOut]
    fees: FeesOut


class AdminCatalogueOut(BaseModel):
    metals: list[AdminMetalOut]
    fees: FeesOut


class PhotoOut(BaseModel):
    id: str


class OutboxOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    recipient: str
    subject: str
    body: str
    created_at: datetime


class Ok(BaseModel):
    ok: bool = True
