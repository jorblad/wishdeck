from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Enum, ForeignKey, String, Text, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.core import _uuid


class Visibility(str, enum.Enum):
    PRIVATE = "private"
    UNLISTED = "unlisted"
    PUBLIC = "public"


class Wishlist(Base, TimestampMixin):
    __tablename__ = "wishlists"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    visibility: Mapped[Visibility] = mapped_column(
        Enum(Visibility), default=Visibility.PRIVATE, nullable=False, index=True
    )
    archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    allow_claims: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    cover_image: Mapped[str | None] = mapped_column(String(512))
    # Optional link to a global Person (Gift Exchange). Lets a draw's "who gives
    # what" list link straight to the receiver's wishlist. One wishlist per person.
    person_id: Mapped[str | None] = mapped_column(
        ForeignKey("persons.id", ondelete="SET NULL"), index=True, nullable=True, unique=True
    )

    owner: Mapped["User"] = relationship(back_populates="wishlists")  # noqa: F821
    items: Mapped[list["WishItem"]] = relationship(
        back_populates="wishlist", cascade="all, delete-orphan",
        order_by="WishItem.priority",
    )
    categories: Mapped[list["Category"]] = relationship(
        back_populates="wishlist", cascade="all, delete-orphan"
    )
    shares: Mapped[list["WishlistShare"]] = relationship(
        back_populates="wishlist", cascade="all, delete-orphan",
        lazy="selectin",
    )


class WishlistShare(Base, TimestampMixin):
    """A user that the owner/admin has shared a wishlist with.

    Roles:
      * ``can_edit``  — may modify the list (items, categories, metadata).
      * ``can_manage`` — may also manage collaborators and delete/archive the
        whole list (in addition to editing). The owner is always a manager;
        this flag only matters for shared collaborators (admin role alone
        grants no access).
    View-only shares have both flags ``False``.
    """

    __tablename__ = "wishlist_shares"
    __table_args__ = (UniqueConstraint("wishlist_id", "user_id", name="uq_wishlist_user"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    wishlist_id: Mapped[str] = mapped_column(
        ForeignKey("wishlists.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    can_edit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_manage: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    wishlist: Mapped["Wishlist"] = relationship(back_populates="shares")  # noqa: F821
    user: Mapped["User"] = relationship(lazy="selectin")  # noqa: F821


class Category(Base, TimestampMixin):
    __tablename__ = "categories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    wishlist_id: Mapped[str | None] = mapped_column(
        ForeignKey("wishlists.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    color: Mapped[str] = mapped_column(String(7), default="#1976d2", nullable=False)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    wishlist: Mapped["Wishlist"] = relationship(back_populates="categories")  # noqa: F821


class ClaimStatus(str, enum.Enum):
    OPEN = "open"
    CLAIMED = "claimed"
    PURCHASED = "purchased"


class WishItem(Base, TimestampMixin):
    __tablename__ = "wish_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    wishlist_id: Mapped[str] = mapped_column(
        ForeignKey("wishlists.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category_id: Mapped[str | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(2048))
    image_url: Mapped[str | None] = mapped_column(String(2048))
    price: Mapped[float | None] = mapped_column()
    currency: Mapped[str | None] = mapped_column(String(8))
    priority: Mapped[int] = mapped_column(default=0, nullable=False, index=True)
    quantity: Mapped[int | None] = mapped_column(default=None, nullable=True)
    status: Mapped[ClaimStatus] = mapped_column(
        Enum(ClaimStatus), default=ClaimStatus.OPEN, nullable=False
    )
    archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    # Deleted by the recipient after somebody claimed it. Kept so the giver finds
    # out; never shown to the recipient.
    removed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False
    )
    claimed_by: Mapped[str | None] = mapped_column(String(255))
    claimed_by_name: Mapped[str | None] = mapped_column(String(255))
    claimed_at: Mapped[datetime | None] = mapped_column()

    wishlist: Mapped["Wishlist"] = relationship(back_populates="items")  # noqa: F821
    category: Mapped["Category | None"] = relationship(back_populates=None)  # noqa: F821


__all__ = ["Wishlist", "Category", "WishItem", "Visibility", "ClaimStatus", "WishlistShare"]
