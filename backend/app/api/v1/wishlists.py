"""Wishlist CRUD + public/unlisted sharing + item claim/reserve controls."""
from __future__ import annotations

import secrets
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import set_committed_value

from app.api.deps import get_current_user, get_optional_user
from app.api.v1.gift_exchange import can_edit_person, is_assigned_giver
from app.api.v1.utils import parse_bulk_items, _scrape_link_data
from app.api.v1.wishlist_access import (
    assert_edit,
    assert_manage,
    assert_read,
    get_wishlist_or_404,
)
from app.core.config import effective_value
from app.models.core import _uuid
from app.db.session import get_session
from app.models.core import User
from app.models.gift_exchange import Person
from app.models.wishlist import (
    Category,
    ClaimStatus,
    Visibility,
    WishItem,
    Wishlist,
    WishlistShare,
)
from app.schemas import (
    BulkItemImportRequest,
    BulkItemImportResponse,
    CategoryBase,
    CategoryOut,
    ClaimOut,
    WishItemCreate,
    WishItemOut,
    WishItemUpdate,
    WishlistBase,
    WishlistCreate,
    WishlistOut,
    WishlistPublicSummary,
    WishlistUpdate,
)

router = APIRouter(prefix="/wishlists", tags=["wishlists"])


# --------------------------------------------------------------------------
# Owned wishlists
# --------------------------------------------------------------------------
@router.get("", response_model=list[WishlistOut])
async def list_my_wishlists(
    archived: bool = False,
    include_archived_items: bool = False,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[Wishlist]:
    shared_ids = select(WishlistShare.wishlist_id).where(WishlistShare.user_id == user.id)
    rows = (await session.execute(
        select(Wishlist)
        .options(
            selectinload(Wishlist.categories),
            selectinload(Wishlist.items),
            selectinload(Wishlist.shares),
        )
        .where(
            Wishlist.archived == archived,
            or_(Wishlist.owner_id == user.id, Wishlist.id.in_(shared_ids)),
        )
        .order_by(Wishlist.created_at.desc())
    )).scalars().all()
    for wl in rows:
        _apply_share_flags(wl, user)
        await _apply_claim_visibility(session, wl, wl.items, user)
        _hide_items(wl, include_archived=include_archived_items)
    return rows


@router.post("", response_model=WishlistOut, status_code=status.HTTP_201_CREATED)
async def create_wishlist(
    payload: WishlistCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Wishlist:
    allowed = [v.value for v in Visibility]
    if payload.visibility is None:
        default = await effective_value("DEFAULT_VISIBILITY", session)
        payload.visibility = default if default in allowed else Visibility.PRIVATE.value
    if payload.visibility not in allowed:
        raise HTTPException(status_code=422, detail="Invalid visibility")
    if payload.person_id is not None:
        await _prepare_person_link(session, payload.person_id, user)
    wl = Wishlist(
        owner_id=user.id,
        slug=str(uuid.uuid4()),
        **{k: (Visibility(v) if k == "visibility" else v) for k, v in payload.model_dump().items()},
    )
    session.add(wl)
    await session.flush()
    await session.refresh(wl, attribute_names=["categories", "items", "shares"])
    _apply_share_flags(wl, user)
    await _apply_claim_visibility(session, wl, wl.items, user)
    return wl


# --------------------------------------------------------------------------
# Public directory (no auth): only PUBLIC lists are listed. Unlisted lists stay
# reachable solely via their direct link (handled by /public/{slug}).
# Registered before /{wishlist_id} so the static segment wins.
# --------------------------------------------------------------------------
@router.get("/public", response_model=list[WishlistPublicSummary])
async def list_public_wishlists(
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> list[WishlistPublicSummary]:
    item_count = (
        select(func.count(WishItem.id))
        .where(
            WishItem.wishlist_id == Wishlist.id,
            WishItem.archived.is_(False),
            WishItem.removed.is_(False),
        )
        .correlate(Wishlist)
        .scalar_subquery()
    )
    rows = (await session.execute(
        select(Wishlist, item_count)
        .options(selectinload(Wishlist.owner))
        .where(
            Wishlist.visibility == Visibility.PUBLIC,
            Wishlist.archived == False,  # noqa: E712
        )
        .order_by(Wishlist.created_at.desc())
        .limit(limit)
    )).all()
    return [
        WishlistPublicSummary(
            id=wl.id,
            slug=wl.slug,
            title=wl.title,
            description=wl.description,
            cover_image=wl.cover_image,
            visibility=wl.visibility.value,
            # Never the email: this directory is open to visitors without an account.
            owner_name=(wl.owner.full_name or wl.owner.username) if wl.owner else None,
            item_count=count or 0,
        )
        for wl, count in rows
    ]


@router.get("/{wishlist_id}", response_model=WishlistOut)
async def get_wishlist(
    wishlist_id: str,
    include_archived: bool = False,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Wishlist:
    wl = await get_wishlist_or_404(session, wishlist_id)
    await assert_read(session, wl, user)
    await session.refresh(wl, attribute_names=["categories", "items", "shares"])
    _apply_share_flags(wl, user)
    await _apply_claim_visibility(session, wl, wl.items, user)
    _hide_items(wl, include_archived=include_archived)
    return wl


@router.put("/{wishlist_id}", response_model=WishlistOut)
async def update_wishlist(
    wishlist_id: str,
    payload: WishlistUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Wishlist:
    wl = await get_wishlist_or_404(session, wishlist_id)
    updates = payload.model_dump(exclude_unset=True)
    # Archiving/unarchiving the whole list is a management action.
    if "archived" in updates:
        await assert_manage(session, wl, user)
    else:
        await assert_edit(session, wl, user)
    if updates.get("person_id") not in (None, wl.person_id):
        await _prepare_person_link(session, updates["person_id"], user)
    for k, v in updates.items():
        setattr(wl, k, Visibility(v) if k == "visibility" else v)
    await session.flush()
    await session.refresh(wl, attribute_names=["categories", "items", "shares"])
    _apply_share_flags(wl, user)
    await _apply_claim_visibility(session, wl, wl.items, user)
    _hide_items(wl, include_archived=True)
    return wl


async def _prepare_person_link(session: AsyncSession, person_id: str, user: User) -> None:
    """Check that ``user`` may link a wishlist to the person, and make room for it.

    ``person_id`` is unique, so a wishlist that is linked already is unlinked.
    """
    person = await session.get(Person, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail="Person not found")
    if not can_edit_person(person, user):
        raise HTTPException(
            status_code=403, detail="You cannot link a wishlist to this person"
        )
    await session.execute(
        update(Wishlist).where(Wishlist.person_id == person_id).values(person_id=None)
    )


@router.delete("/{wishlist_id}")
async def delete_wishlist(
    wishlist_id: str,
    response: Response,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    wl = await get_wishlist_or_404(session, wishlist_id)
    await assert_manage(session, wl, user)
    await session.delete(wl)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


def _apply_share_flags(wl: Wishlist, user: User) -> None:
    """Populate share-specific output fields on a loaded wishlist."""
    wl.collaborator_count = len(wl.shares)
    # The owner is always a manager (can edit + manage); admins have no special
    # access and need an ordinary share to edit someone else's list.
    if wl.owner_id == user.id:
        wl.shared_with_me = False
        wl.can_edit = True
        wl.can_manage = True
    else:
        share = next((s for s in wl.shares if s.user_id == user.id), None)
        wl.shared_with_me = share is not None
        wl.can_edit = bool(share and (share.can_edit or share.can_manage))
        wl.can_manage = bool(share and share.can_manage)


# --------------------------------------------------------------------------
# Categories
# --------------------------------------------------------------------------
@router.post("/{wishlist_id}/categories", response_model=CategoryOut, status_code=201)
async def add_category(
    wishlist_id: str,
    payload: CategoryBase,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Category:
    wl = await get_wishlist_or_404(session, wishlist_id)
    await assert_edit(session, wl, user)
    cat = Category(wishlist_id=wishlist_id, **payload.model_dump())
    session.add(cat)
    await session.flush()
    return cat


# --------------------------------------------------------------------------
# Items
# --------------------------------------------------------------------------
@router.post("/{wishlist_id}/items", response_model=WishItemOut, status_code=201)
async def add_item(
    wishlist_id: str,
    payload: WishItemCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> WishItem:
    wl = await get_wishlist_or_404(session, wishlist_id)
    await assert_edit(session, wl, user)
    item = WishItem(wishlist_id=wishlist_id, **payload.model_dump())
    session.add(item)
    await session.flush()
    return item


@router.post("/{wishlist_id}/items/bulk", response_model=BulkItemImportResponse, status_code=201)
async def bulk_import_items(
    wishlist_id: str,
    payload: BulkItemImportRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> BulkItemImportResponse:
    """Create many wishes from a pasted plain-text list."""
    wl = await get_wishlist_or_404(session, wishlist_id)
    await assert_edit(session, wl, user)
    entries = parse_bulk_items(payload.text)
    created: list[WishItem] = []
    for entry in entries:
        title = entry["title"]
        url = entry["url"]
        description = image_url = price = currency = None
        if payload.scrape and url:
            try:
                scraped = await _scrape_link_data(url, session)
                title = scraped.get("title") or title
                description = scraped.get("description")
                image_url = scraped.get("image_url")
                price = scraped.get("price")
                currency = scraped.get("currency")
            except Exception:
                # If scraping fails, still import the raw line.
                pass
        item = WishItem(
            wishlist_id=wishlist_id,
            title=title,
            description=description,
            url=url,
            image_url=image_url,
            price=price,
            currency=currency,
            category_id=payload.category_id,
        )
        session.add(item)
        created.append(item)
    await session.flush()
    return BulkItemImportResponse(created=len(created), items=created)


@router.put("/items/{item_id}", response_model=WishItemOut)
async def update_item(
    item_id: str,
    payload: WishItemUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> WishItem:
    item = await _get_item_for_owner(session, item_id, user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        if v is None and k in ("title", "priority", "archived"):
            continue  # these always have a value
        setattr(item, k, v)
    await session.flush()
    wl = await get_wishlist_or_404(session, item.wishlist_id)
    await _apply_claim_visibility(session, wl, [item], user)
    return item


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    item_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    item = await _get_item_for_owner(session, item_id, user)
    if item.status == ClaimStatus.OPEN:
        await session.delete(item)
    else:
        # Somebody may have bought it already. They see that it was deleted; the
        # person who deletes it is not told, because that would spoil the gift.
        item.removed = True
    await session.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _claims_enabled(session: AsyncSession) -> bool:
    """The switch for the whole server. Turning it off hides claims but keeps them."""
    return bool(await effective_value("ALLOW_CLAIMS", session))


async def _can_see(session: AsyncSession, wl: Wishlist, user: Optional[User]) -> bool:
    """Whether the caller may open the list through its link."""
    return wl.visibility != Visibility.PRIVATE or (
        user is not None
        and (
            wl.owner_id == user.id
            or any(s.user_id == user.id for s in wl.shares)
            or await is_assigned_giver(session, wl.person_id, user)
        )
    )


async def _get_claimable_item(
    session: AsyncSession, item_id: str, user: Optional[User]
) -> WishItem:
    """Load an item the caller may reserve, or raise."""
    item = (await session.execute(
        select(WishItem).where(WishItem.id == item_id)
    )).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Not found")
    wl = await get_wishlist_or_404(session, item.wishlist_id)

    # A private list must look the same as a missing one to everybody else.
    if not await _can_see(session, wl, user) or wl.archived or item.archived:
        raise HTTPException(status_code=404, detail="Not found")

    allow_claims = await _claims_enabled(session)
    public_claims = await effective_value("ALLOW_PUBLIC_CLAIMS", session)
    if not (allow_claims and wl.allow_claims and (user is not None or public_claims)):
        raise HTTPException(status_code=403, detail="Claiming not allowed")
    if await _is_recipient(session, wl, user):
        raise HTTPException(status_code=403, detail="You cannot claim items on your own list")
    return item


async def _get_own_claim(
    session: AsyncSession, item_id: str, user: Optional[User], claim_token: Optional[str]
) -> WishItem:
    """Load an item that the caller has claimed, or raise."""
    if not await _claims_enabled(session):
        raise HTTPException(status_code=403, detail="Claiming not allowed")
    item = (await session.execute(
        select(WishItem).where(WishItem.id == item_id)
    )).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Not found")
    mine = item.claimed_by is not None and item.claimed_by in (
        user.id if user else None,
        _anonymous_claimer(claim_token) if claim_token else None,
    )
    if item.status == ClaimStatus.OPEN or not mine:
        raise HTTPException(status_code=403, detail="Not your claim")
    return item


async def _get_releasable_claim(
    session: AsyncSession, item_id: str, user: Optional[User], claim_token: Optional[str]
) -> WishItem:
    if user is not None:
        item = await session.get(WishItem, item_id)
        if item and item.id in await _abandoned_claims(session, [item]):
            # Raises unless the user can see the list and is not the recipient.
            return await _get_claimable_item(session, item_id, user)
    return await _get_own_claim(session, item_id, user, claim_token)


async def _abandoned_claims(session: AsyncSession, items: list[WishItem]) -> set[str]:
    """IDs of claimed items whose claimer has no account that can be signed in to."""
    claimers = {i.id: i.claimed_by or "" for i in items if i.status != ClaimStatus.OPEN}
    accounts = {c for c in claimers.values() if c and not c.startswith(ANONYMOUS_PREFIX)}
    active = set()
    if accounts:
        active = set((await session.execute(
            select(User.id).where(User.id.in_(accounts), User.is_active.is_(True))
        )).scalars())
    return {item_id for item_id, claimer in claimers.items() if claimer not in active}


ANONYMOUS_PREFIX = "anon:"


def _anonymous_claimer(token: str) -> str:
    return f"{ANONYMOUS_PREFIX}{token}"


@router.post("/items/{item_id}/claim", response_model=ClaimOut)
async def claim_item(
    item_id: str,
    claimer_name: Optional[str] = Query(None, max_length=255),
    session: AsyncSession = Depends(get_session),
    user: Optional[User] = Depends(get_optional_user),
) -> WishItem:
    """Reserve an item on a list the caller can see (if permitted)."""
    item = await _get_claimable_item(session, item_id, user)
    if user is not None and item.status != ClaimStatus.OPEN and item.claimed_by == user.id:
        item.claimed_by_me = True
        return item

    token = None if user else secrets.token_urlsafe(24)
    if user:
        name = user.full_name or user.username
    else:
        name = (claimer_name or "").strip() or None
    # Conditional update, so that two people claiming at once cannot both succeed.
    result = await session.execute(
        update(WishItem)
        .where(WishItem.id == item.id, WishItem.status == ClaimStatus.OPEN)
        .values(
            status=ClaimStatus.CLAIMED,
            claimed_by=user.id if user else _anonymous_claimer(token),
            claimed_by_name=name,
            claimed_at=_utcnow(),
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:
        raise HTTPException(status_code=409, detail="Already claimed")
    await session.refresh(item)
    item.claimed_by_me = True
    item.claim_token = token
    return item


@router.delete("/items/{item_id}/claim", status_code=status.HTTP_204_NO_CONTENT)
async def release_claim(
    item_id: str,
    x_claim_token: Optional[str] = Header(None),
    session: AsyncSession = Depends(get_session),
    user: Optional[User] = Depends(get_optional_user),
) -> Response:
    """Release one's own claim, or an abandoned one, so somebody else can take the item."""
    item = await _get_releasable_claim(session, item_id, user, x_claim_token)
    item.status = ClaimStatus.OPEN
    item.claimed_by = item.claimed_by_name = item.claimed_at = None
    if item.removed:
        await session.delete(item)
    await session.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/items/{item_id}/purchase", response_model=WishItemOut)
async def mark_purchased(
    item_id: str,
    x_claim_token: Optional[str] = Header(None),
    session: AsyncSession = Depends(get_session),
    user: Optional[User] = Depends(get_optional_user),
) -> WishItem:
    """Mark one's own claimed item as bought."""
    item = await _get_own_claim(session, item_id, user, x_claim_token)
    item.status = ClaimStatus.PURCHASED
    await session.flush()
    item.claimed_by_me = True
    return item


async def _is_recipient(session: AsyncSession, wl: Wishlist, user: Optional[User]) -> bool:
    """Whether ``user`` is the one who gets the gifts on this list.

    That is the owner, unless the list is linked to a person with an account of
    their own (e.g. a parent keeping a list for a child who can log in).
    """
    if user is None:
        return False
    recipient_id = None
    if wl.person_id:
        recipient_id = (await session.execute(
            select(Person.user_id).where(Person.id == wl.person_id)
        )).scalar_one_or_none()
    return (recipient_id or wl.owner_id) == user.id


async def _apply_claim_visibility(
    session: AsyncSession, wl: Wishlist, items: list[WishItem], user: Optional[User]
) -> None:
    """Hide claims from the recipient, or from all when they are off, and claimer names from anonymous visitors.

    ``set_committed_value`` keeps these changes out of the database.
    """
    wl.is_recipient = await _is_recipient(session, wl, user)
    wl.claims_hidden = wl.is_recipient or not await _claims_enabled(session)
    abandoned = (
        set() if user is None or wl.claims_hidden else await _abandoned_claims(session, items)
    )
    for item in items:
        item.claim_abandoned = item.id in abandoned
        item.claimed_by_me = (
            not wl.claims_hidden and user is not None and item.claimed_by == user.id
        )
        if wl.claims_hidden:
            set_committed_value(item, "status", ClaimStatus.OPEN)
        if wl.claims_hidden or user is None:
            set_committed_value(item, "claimed_by_name", None)


def _hide_items(wl: Wishlist, include_archived: bool = False) -> None:
    """Leave out items that the viewer should not get.

    That is archived ones, unless asked for, and for the recipient also those they
    have deleted. Other viewers keep seeing a deleted item as long as it is claimed
    and claims are on.

    ``set_committed_value`` changes only what is serialized. A plain assignment
    counts as removing the items, and the ``delete-orphan`` cascade would then
    delete them from the database when the request commits.
    """
    set_committed_value(wl, "items", [
        item for item in wl.items
        if (not wl.claims_hidden if item.removed else include_archived or not item.archived)
    ])


async def _get_item_for_owner(session: AsyncSession, item_id: str, user: User) -> WishItem:
    item = (await session.execute(
        select(WishItem).where(WishItem.id == item_id)
    )).scalar_one_or_none()
    if not item or item.removed:
        raise HTTPException(status_code=404, detail="Not found")
    wl = await get_wishlist_or_404(session, item.wishlist_id)
    await assert_edit(session, wl, user)
    return item


# --------------------------------------------------------------------------
# Public / unlisted (shared) views
# --------------------------------------------------------------------------
@router.get("/public/{slug}", response_model=WishlistOut)
async def public_wishlist(
    slug: str,
    request: Request,
    include_archived: bool = False,
    session: AsyncSession = Depends(get_session),
    user: Optional[User] = Depends(get_optional_user),
) -> Wishlist:
    wl = (await session.execute(
        select(Wishlist)
        .options(
            selectinload(Wishlist.categories),
            selectinload(Wishlist.items),
            selectinload(Wishlist.shares),
        )
        .where(Wishlist.slug == slug)
    )).scalar_one_or_none()
    if not wl or wl.archived:
        raise HTTPException(status_code=404, detail="Not found")
    if not await _can_see(session, wl, user):
        raise HTTPException(status_code=403, detail="Private list")
    # A signed-in owner/collaborator opening the shared link should get the same
    # editing controls as on the owner route; anonymous visitors stay read-only.
    if user is not None:
        _apply_share_flags(wl, user)
    await _apply_claim_visibility(session, wl, wl.items, user)
    # Only those who can edit the list get to see what has been archived.
    can_edit = user is not None and wl.can_edit
    _hide_items(wl, include_archived=include_archived and can_edit)
    return wl


def _utcnow():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


__all__ = ["router"]
