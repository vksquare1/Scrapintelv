from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import JSON, CheckConstraint, Float, ForeignKey, Index, LargeBinary, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, UTCDateTime, now

ROLES = ("buyer", "seller", "inspector", "admin")
MEMBER_ROLES = ROLES[:3]
COUNTRY = {"buyer": "India", "seller": "Germany", "inspector": "Germany", "admin": "Germany"}


def new_id() -> str:
    return str(uuid4())


def one_of(column: str, values: tuple[str, ...]) -> CheckConstraint:
    return CheckConstraint(f"{column} IN ({', '.join(repr(v) for v in values)})", name=column)


class Organisation(Base):
    __tablename__ = "organisations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(100))
    country: Mapped[str] = mapped_column(String(60))
    registration: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (one_of("role", ROLES), one_of("status", ("active", "suspended")))

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organisation_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"), index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="active")
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(40))
    email_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    # Erased accounts keep an empty, suspended row for the records that point to them.
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    organisation: Mapped[Organisation] = relationship(lazy="joined")
    application: Mapped[Application | None] = relationship(
        back_populates="user", foreign_keys="Application.user_id", lazy="joined"
    )

    @property
    def approval(self) -> str:
        if self.role == "admin":
            return "approved"
        return self.application.status if self.application else "pending"

    @property
    def state(self) -> str:
        return "deleted" if self.deleted_at else self.status


class Application(Base):
    """One per member account. A rejected applicant corrects and resubmits the same record."""

    __tablename__ = "applications"
    __table_args__ = (
        one_of("status", ("pending", "approved", "rejected")),
        Index("ix_applications_status_submitted", "status", "submitted_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    details: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    reason: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))

    user: Mapped[User] = relationship(back_populates="application", foreign_keys=[user_id])


class UserSession(Base):
    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)


class EmailToken(Base):
    """Single-use links for email verification and password reset. Only hashes are stored."""

    __tablename__ = "email_tokens"
    __table_args__ = (one_of("purpose", ("verify", "reset")),)

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(20))
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class LoginThrottle(Base):
    """Failed sign-ins, counted for unknown emails too so a lock never reveals that an account exists."""

    __tablename__ = "login_throttles"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    failures: Mapped[int] = mapped_column(default=0)
    window_started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime)


class OutboxEmail(Base):
    __tablename__ = "email_outbox"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    recipient: Mapped[str] = mapped_column(String(254), index=True)
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now, index=True)
    delivery_state: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
    delivery_attempts: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    next_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    lease_until: Mapped[datetime | None] = mapped_column(UTCDateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # A short internal category, never provider response text containing the recipient or credentials.
    last_error: Mapped[str | None] = mapped_column(String(32))

    __table_args__ = (Index("ix_email_outbox_delivery", "delivery_state", "next_attempt_at", "lease_until"),)


class AuditEntry(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(60))
    target_id: Mapped[str | None] = mapped_column(String(36))
    data: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now, index=True)


class Photo(Base):
    """The image itself is a file named after the id in the upload folder."""

    __tablename__ = "photos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    # Set once a lot uses it. Uploads that are never used get cleaned up.
    attached: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)


class PhotoBlob(Base):
    """Bounded JPEG bytes in managed PostgreSQL; private and linked to photo authorization."""

    __tablename__ = "photo_blobs"
    __table_args__ = (CheckConstraint("length(content) BETWEEN 1 AND 5000000", name="content_size"),)

    photo_id: Mapped[str] = mapped_column(ForeignKey("photos.id", ondelete="CASCADE"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)


class Metal(Base):
    """Managed by administrators. The code never changes, so records keep pointing to the right metal."""

    __tablename__ = "metals"

    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    hs: Mapped[str] = mapped_column(String(10))
    name_en: Mapped[str] = mapped_column(String(60))
    name_de: Mapped[str] = mapped_column(String(60))
    name_hi: Mapped[str] = mapped_column(String(60))
    synonyms: Mapped[str] = mapped_column(String(200))  # Extra words that search should find
    active: Mapped[bool]
    position: Mapped[int]
    version: Mapped[int]


class PlatformSettings(Base):
    """A single row."""

    __tablename__ = "platform_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="single"),
        CheckConstraint(
            "inspection_fee_cents > 0 AND plan_cents > 0 AND usd_rate > 0 AND inr_rate > 0", name="amounts"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    inspection_fee_cents: Mapped[int]
    plan_cents: Mapped[int]
    # For one euro. Only used to show other currencies; every charge is in EUR.
    usd_rate: Mapped[float] = mapped_column(Float)
    inr_rate: Mapped[float] = mapped_column(Float)
    rates_date: Mapped[date]
    version: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Lot(Base):
    __tablename__ = "lots"
    __table_args__ = (
        one_of("status", ("draft", "published", "withdrawn")),
        CheckConstraint("quantity_kg > 0 AND price_cents > 0", name="amounts"),
        Index("ix_lots_status_published", "status", "published_at"),
        Index("ix_lots_seller_updated", "seller_id", "updated_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    seller_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    metal: Mapped[str] = mapped_column(ForeignKey("metals.code"))
    grade: Mapped[str] = mapped_column(String(100))
    quantity_kg: Mapped[int]
    price_cents: Mapped[int]  # EUR cents per tonne
    city: Mapped[str] = mapped_column(String(100))
    spec: Mapped[str] = mapped_column(Text)
    photo_id: Mapped[str | None] = mapped_column(ForeignKey("photos.id"), index=True)
    status: Mapped[str] = mapped_column(String(20))
    version: Mapped[int] = mapped_column(default=1)
    search_text: Mapped[str] = mapped_column(Text)
    # Window of undoable draft steps; all zero when the lot is not a draft.
    draft_first: Mapped[int] = mapped_column(default=0)
    draft_step: Mapped[int] = mapped_column(default=0)
    draft_last: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    seller: Mapped[User] = relationship()
    material: Mapped[Metal] = relationship(lazy="joined")

    @property
    def hs(self) -> str:
        return self.material.hs

    @property
    def can_undo(self) -> bool:
        return self.draft_step > self.draft_first

    @property
    def can_redo(self) -> bool:
        return self.draft_step < self.draft_last


class LotRevision(Base):
    """What the lot said at every version. Never changed after it is written."""

    __tablename__ = "lot_revisions"

    lot_id: Mapped[str] = mapped_column(ForeignKey("lots.id"), primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(String(20))
    data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)


class DraftStep(Base):
    __tablename__ = "lot_draft_steps"

    lot_id: Mapped[str] = mapped_column(ForeignKey("lots.id"), primary_key=True)
    step: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class SavedLot(Base):
    __tablename__ = "saved_lots"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    lot_id: Mapped[str] = mapped_column(ForeignKey("lots.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)


class ContactRequest(Base):
    __tablename__ = "contact_requests"
    __table_args__ = (
        one_of("status", ("requested", "accepted", "declined")),
        Index(
            "uq_contact_requests_open", "lot_id", "buyer_id", unique=True,
            sqlite_where=text("status IN ('requested', 'accepted')"),
            postgresql_where=text("status IN ('requested', 'accepted')"),
        ),
        Index("ix_contact_requests_buyer", "buyer_id", "created_at"),
        Index("ix_contact_requests_seller", "seller_id", "created_at"),
    )  # fmt: skip

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lot_id: Mapped[str] = mapped_column(ForeignKey("lots.id"))
    buyer_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    seller_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="requested")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    responded_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    lot: Mapped[Lot] = relationship()
    buyer: Mapped[User] = relationship(foreign_keys=[buyer_id])
    seller: Mapped[User] = relationship(foreign_keys=[seller_id])


BOOKING_STATUSES = (
    "paymentPending", "paymentFailed", "paid", "assigned", "accepted", "declined", "submitted", "cancelled",
)  # fmt: skip


class InspectorProfile(Base):
    __tablename__ = "inspector_profiles"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    available: Mapped[bool] = mapped_column(default=True)
    metals: Mapped[list[str]] = mapped_column(JSON)


class Booking(Base):
    """One inspection visit. Keeps its own copy of the lot, so later edits don't change what was agreed."""

    __tablename__ = "bookings"
    __table_args__ = (
        one_of("status", BOOKING_STATUSES),
        # An inspector makes one visit a day.
        Index(
            "uq_bookings_inspector_day", "inspector_id", "visit_date", unique=True,
            sqlite_where=text("status IN ('assigned', 'accepted')"),
            postgresql_where=text("status IN ('assigned', 'accepted')"),
        ),
        Index("ix_bookings_status", "status", "visit_date"),
    )  # fmt: skip

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    lot_id: Mapped[str] = mapped_column(ForeignKey("lots.id"), index=True)
    buyer_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    seller_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    inspector_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    lot: Mapped[dict] = mapped_column(JSON)
    photo_id: Mapped[str | None] = mapped_column(ForeignKey("photos.id"), index=True)
    site: Mapped[str] = mapped_column(String(200))
    visit_date: Mapped[date]
    scope: Mapped[str] = mapped_column(Text)
    fee_cents: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default="paymentPending")
    decline_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now, onupdate=now)

    buyer: Mapped[User] = relationship(foreign_keys=[buyer_id])
    seller: Mapped[User] = relationship(foreign_keys=[seller_id])
    inspector: Mapped[User | None] = relationship(foreign_keys=[inspector_id])
    report: Mapped[Report | None] = relationship(back_populates="booking")


class Payment(Base):
    """Every attempt is kept. A booking can be paid only once."""

    __tablename__ = "payments"
    __table_args__ = (
        one_of("status", ("paid", "failed", "refunded")),
        one_of("kind", ("inspection", "subscription")),
        Index(
            "uq_payments_booking_paid", "booking_id", unique=True,
            sqlite_where=text("status IN ('paid', 'refunded')"),
            postgresql_where=text("status IN ('paid', 'refunded')"),
        ),
        Index("ix_payments_user", "user_id", "created_at"),
    )  # fmt: skip

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    booking_id: Mapped[str | None] = mapped_column(ForeignKey("bookings.id"))
    kind: Mapped[str] = mapped_column(String(20))
    amount_cents: Mapped[int]
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    status: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    refunded_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    user: Mapped[User] = relationship()


class Report(Base):
    """A draft may be incomplete. Once submitted it never changes."""

    __tablename__ = "reports"
    __table_args__ = (
        one_of("status", ("draft", "submitted")),
        one_of("verdict", ("conforms", "variance", "inconclusive")),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id"), unique=True)
    observed: Mapped[str] = mapped_column(Text, default="")
    quantity_kg: Mapped[int | None]
    contamination: Mapped[str] = mapped_column(Text, default="")
    method: Mapped[str] = mapped_column(Text, default="")
    findings: Mapped[str] = mapped_column(Text, default="")
    verdict: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    version: Mapped[int] = mapped_column(default=1)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    submitted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    booking: Mapped[Booking] = relationship(back_populates="report")
    photos: Mapped[list[ReportPhoto]] = relationship(
        order_by="ReportPhoto.position", cascade="all, delete-orphan"
    )


class ReportPhoto(Base):
    __tablename__ = "report_photos"

    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[str] = mapped_column(ForeignKey("photos.id"), index=True)


class Subscription(Base):
    """A buyer's market data plan. See subscriptions.py for what the two fields mean together."""

    __tablename__ = "subscriptions"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    until: Mapped[datetime] = mapped_column(UTCDateTime)
    renews: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)


class MarketPrice(Base):
    """A reference price entered by an administrator. Always shown with its date and source."""

    __tablename__ = "market_prices"
    __table_args__ = (
        CheckConstraint("price_cents > 0", name="amount"),
        Index("uq_market_prices_metal_day", "metal", "observed_on", unique=True),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    metal: Mapped[str] = mapped_column(ForeignKey("metals.code"))
    price_cents: Mapped[int]  # EUR cents per tonne
    observed_on: Mapped[date]
    source: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)


class Notice(Base):
    __tablename__ = "notices"
    __table_args__ = (Index("ix_notices_user", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(40))
    detail: Mapped[str] = mapped_column(String(200))
    link: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class PrivacyRequest(Base):
    """Someone asking for their account to be deleted. An administrator carries it out."""

    __tablename__ = "privacy_requests"
    __table_args__ = (
        one_of("status", ("pending", "completed", "rejected", "withdrawn")),
        Index(
            "uq_privacy_requests_pending", "user_id", unique=True,
            sqlite_where=text("status = 'pending'"), postgresql_where=text("status = 'pending'"),
        ),
    )  # fmt: skip

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    handled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    handled_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))

    user: Mapped[User] = relationship(foreign_keys=[user_id])


class PublicLot(Base):
    """Seller explicitly opted this exact lot version into public discovery."""

    __tablename__ = "public_lots"

    lot_id: Mapped[str] = mapped_column(ForeignKey("lots.id", ondelete="CASCADE"), primary_key=True)
    version: Mapped[int]
    confirmed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)


class Requirement(Base):
    __tablename__ = "buyer_requirements"
    __table_args__ = (
        one_of("status", ("open", "paused", "closed")),
        CheckConstraint("quantity_kg > 0", name="quantity"),
        Index("ix_requirements_status_updated", "status", "updated_at"),
        Index("ix_requirements_buyer", "buyer_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    buyer_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    metal: Mapped[str] = mapped_column(ForeignKey("metals.code"))
    grade: Mapped[str] = mapped_column(String(100))
    quantity_kg: Mapped[int]
    contamination: Mapped[str] = mapped_column(String(100))
    destination: Mapped[str] = mapped_column(String(100))
    needed_by: Mapped[date]
    target_cents: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(20), default="open")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    version: Mapped[int] = mapped_column(default=1)
    public: Mapped[bool] = mapped_column(default=False)


class TradeObservation(Base):
    """Reported exports, not marketplace transactions. One record per HS/month."""

    __tablename__ = "trade_observations"
    __table_args__ = (
        CheckConstraint("net_weight_kg >= 0", name="weight"),
        CheckConstraint("hs IN ('7404', '7602', '7902')", name="hs"),
    )

    hs: Mapped[str] = mapped_column(String(4), primary_key=True)
    period: Mapped[date] = mapped_column(primary_key=True)
    net_weight_kg: Mapped[int]
    estimated: Mapped[bool] = mapped_column(default=False)
    imported_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now)
    imported_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
