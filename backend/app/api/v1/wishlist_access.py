"""Shared authorization helpers for wishlist access (owner / collaborators).

The admin role grants no special access to wishlists: it is for system
administration only. An admin needs an ordinary share to edit someone else's list.
"""
from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import User
from app.models.wishlist import Wishlist, WishlistShare


async def get_wishlist_or_404(session: AsyncSession, wl_id: str) -> Wishlist:
    wl = (await session.execute(
        select(Wishlist).where(Wishlist.id == wl_id)
    )).scalar_one_or_none()
    if not wl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return wl


def _is_owner(wl: Wishlist, user: User) -> bool:
    return wl.owner_id == user.id


def _share_for(wl: Wishlist, user: User) -> WishlistShare | None:
    for s in wl.shares:
        if s.user_id == user.id:
            return s
    return None


async def assert_manage(session: AsyncSession, wl: Wishlist, user: User) -> None:
    """Owner or a manager-share may add/remove collaborators or delete."""
    if _is_owner(wl, user):
        return
    share = _share_for(wl, user)
    if share is None or not share.can_manage:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")


async def assert_edit(session: AsyncSession, wl: Wishlist, user: User) -> None:
    """Owner or a collaborator with can_edit (or can_manage) may edit."""
    if _is_owner(wl, user):
        return
    share = _share_for(wl, user)
    if share is None or (not share.can_edit and not share.can_manage):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")


async def assert_read(session: AsyncSession, wl: Wishlist, user: User) -> None:
    """Owner or any collaborator (view, edit or manage) may read."""
    if _is_owner(wl, user):
        return
    if _share_for(wl, user) is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")


__all__ = [
    "get_wishlist_or_404",
    "assert_manage",
    "assert_edit",
    "assert_read",
]
