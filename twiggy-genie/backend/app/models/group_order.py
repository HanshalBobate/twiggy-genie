from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class GroupOrder(Base):
    __tablename__ = "group_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    share_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    host_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey("restaurants.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False, default="Group Order")
    note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    # OPEN | CLOSED | LOADED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="OPEN")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    items: Mapped[list["GroupOrderItem"]] = relationship(
        back_populates="group_order",
        cascade="all, delete-orphan",
        order_by="GroupOrderItem.id",
    )


class GroupOrderItem(Base):
    __tablename__ = "group_order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    group_order_id: Mapped[int] = mapped_column(
        ForeignKey("group_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    participant_name: Mapped[str] = mapped_column(String(80), nullable=False)
    participant_token: Mapped[str] = mapped_column(String(64), nullable=False)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), nullable=False)
    dish_name: Mapped[str] = mapped_column(String(200), nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    group_order: Mapped[GroupOrder] = relationship(back_populates="items")
