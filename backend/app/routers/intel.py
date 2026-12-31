"""Market data: administrators enter it with its source, subscribed buyers read it."""

from statistics import median

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import subscriptions
from ..accounts import audit
from ..bookings import today
from ..deps import Admin, Config, Db
from ..errors import AppError
from ..models import Lot, MarketPrice, Metal, Subscription
from ..paging import PageNumber, paginate
from ..schemas import (
    AskingPrices,
    MarketPriceInput,
    MarketPriceOut,
    MetalIntel,
    Ok,
    Page,
    RenewalInput,
    SubscriptionOut,
    SubscriptionPayment,
)
from .market import Buyer, visible_lots

router = APIRouter(prefix="/api", tags=["market data"])
HISTORY = 12


def _subscription(db: Session, subscription: Subscription | None) -> SubscriptionOut:
    status = subscriptions.state(subscription)
    until = subscription.until if status != "none" else None
    return SubscriptionOut(status=status, until=until, price_cents=subscriptions.price(db))


@router.get("/subscription")
def subscription(buyer: Buyer, db: Db) -> SubscriptionOut:
    return _subscription(db, subscriptions.of(db, buyer))


@router.post("/subscription/payment")
def pay(data: SubscriptionPayment, buyer: Buyer, db: Db, settings: Config) -> SubscriptionOut:
    paid = subscriptions.pay(db, settings, buyer, data.outcome == "success", data.price_cents)
    return _subscription(db, paid)


@router.put("/subscription/renewal")
def renewal(data: RenewalInput, buyer: Buyer, db: Db) -> SubscriptionOut:
    return _subscription(db, subscriptions.set_renewal(db, buyer, data.renews))


def _asking(db: Session, metal: str) -> AskingPrices | None:
    prices = list(db.scalars(visible_lots().with_only_columns(Lot.price_cents).where(Lot.metal == metal)))
    if not prices:
        return None
    return AskingPrices(lots=len(prices), low=min(prices), median=round(median(prices)), high=max(prices))


@router.get("/intel")
def intel(buyer: Buyer, db: Db) -> list[MetalIntel]:
    subscriptions.require(db, buyer)
    result = []
    for metal in db.scalars(select(Metal).where(Metal.active).order_by(Metal.position)).all():
        query = select(MarketPrice).where(MarketPrice.metal == metal.code)
        rows = db.scalars(query.order_by(MarketPrice.observed_on.desc()).limit(HISTORY))
        history = [MarketPriceOut.model_validate(row) for row in rows]
        result.append(
            MetalIntel(metal=metal.code, hs=metal.hs, history=history, asking=_asking(db, metal.code))
        )
    return result


@router.get("/admin/market-prices")
def prices(admin: Admin, db: Db, page: PageNumber = 1) -> Page[MarketPriceOut]:
    query = select(MarketPrice).order_by(MarketPrice.observed_on.desc(), MarketPrice.metal)
    return Page(**paginate(db, query, page, 20, MarketPriceOut.model_validate))


@router.post("/admin/market-prices", status_code=201)
def add_price(data: MarketPriceInput, admin: Admin, db: Db) -> MarketPriceOut:
    metal = db.get(Metal, data.metal)
    if not metal or not metal.active:
        raise AppError(422, "checkFields", {"metal": "metalUnavailable"})
    if data.observed_on > today():
        raise AppError(422, "checkFields", {"observed_on": "dateInFuture"})
    same_day = select(MarketPrice.id).where(
        MarketPrice.metal == data.metal, MarketPrice.observed_on == data.observed_on
    )
    if db.scalar(same_day):
        raise AppError(409, "priceExists")
    price = MarketPrice(**data.model_dump(), created_by=admin.id)
    db.add(price)
    db.flush()
    audit(db, admin, "market_price.added", price.id, metal=metal.name_en, price_cents=price.price_cents)
    db.commit()
    return MarketPriceOut.model_validate(price)


@router.delete("/admin/market-prices/{price_id}")
def remove_price(price_id: str, admin: Admin, db: Db) -> Ok:
    price = db.get(MarketPrice, price_id)
    if not price:
        raise AppError(404, "notFound")
    audit(db, admin, "market_price.removed", price.id,
        metal=db.get(Metal, price.metal).name_en, price_cents=price.price_cents,
          observed_on=str(price.observed_on))  # fmt: skip
    db.delete(price)
    db.commit()
    return Ok()
