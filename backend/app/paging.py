from collections.abc import Callable
from typing import Annotated

from fastapi import Query
from sqlalchemy import ColumnElement, Select, and_, func, select, true
from sqlalchemy.orm import Session

from .models import Lot

PageNumber = Annotated[int, Query(ge=1, le=100_000)]
SearchText = Annotated[str, Query(max_length=100)]


def paginate(db: Session, query: Select, page: int, size: int, convert: Callable) -> dict:
    """`query` needs a unique final sort key, or rows could repeat across pages."""
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.execute(query.limit(size).offset((page - 1) * size)).unique()
    single = len(query.column_descriptions) == 1
    items = [convert(row[0]) if single else convert(*row) for row in rows]
    return {"items": items, "total": total, "page": page, "pages": max(1, -(-total // size))}


def lot_search(text: str) -> ColumnElement[bool]:
    """Every word must appear, in any order. Case is folded in Python: SQLite only folds ASCII."""
    return and_(
        true(), *(Lot.search_text.contains(word, autoescape=True) for word in text.casefold().split())
    )
