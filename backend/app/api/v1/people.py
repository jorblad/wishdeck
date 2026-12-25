"""Global People directory (used by Gift Exchange).

People are shared across groups and can be linked to a WishDeck user so they
can view their own assignment. Everyone signed in can see the directory, but only
an admin, the linked user or whoever added a person can change them. Gated by the ``ENABLE_GIFT_EXCHANGE`` flag.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.api.v1.gift_exchange import (
    assert_user_link_free,
    can_edit_person,
    require_gift_exchange,
    with_edit_flag,
)
from app.db.session import get_session
from app.models.core import User, UserRole
from app.models.gift_exchange import GiftDraw, GiftGroupMembership, Person
from app.models.wishlist import Wishlist
from app.schemas import PersonCreate, PersonOut, PersonUpdate

router = APIRouter(
    prefix="/people",
    tags=["people"],
    dependencies=[Depends(require_gift_exchange)],
)


@router.get("", response_model=list[PersonOut])
async def list_people(
    q: str | None = Query(None, description="Filter by name"),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[Person]:
    stmt = select(Person)
    if q:
        stmt = stmt.where(Person.name.ilike(f"%{q}%"))
    stmt = stmt.order_by(Person.name).limit(limit)
    people = (await session.execute(stmt)).scalars().all()
    return [with_edit_flag(p, user) for p in people]


@router.get("/families", response_model=list[str])
async def list_families(
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> list[str]:
    """Distinct, non-empty family labels, for autocompleting the family field."""
    stmt = (
        select(Person.family)
        .where(Person.family.isnot(None))
        .distinct()
        .order_by(Person.family)
    )
    return [family for (family,) in (await session.execute(stmt)).all()]


@router.post("", response_model=PersonOut, status_code=status.HTTP_201_CREATED)
async def create_person(
    payload: PersonCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Person:
    await assert_user_link_free(session, payload.user_id)
    person = Person(
        name=payload.name,
        family=payload.family,
        user_id=payload.user_id,
        created_by=user.id,
    )
    session.add(person)
    await session.flush()
    await session.refresh(person)
    return with_edit_flag(person, user)


@router.get("/{person_id}", response_model=PersonOut)
async def get_person(
    person_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Person:
    person = await session.get(Person, person_id)
    if person is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    return with_edit_flag(person, user)


@router.put("/{person_id}", response_model=PersonOut)
async def update_person(
    person_id: str,
    payload: PersonUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Person:
    person = await _get_editable_person(session, person_id, user)
    # Fields that are left out stay as they are; an explicit null clears them.
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("name") is None:
        updates.pop("name", None)
    if updates.get("user_id", person.user_id) != person.user_id:
        # The linked user must not hand their place to another account.
        if user.role != UserRole.ADMIN and user.id != person.created_by:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only whoever added the person can change the linked user",
            )
        await assert_user_link_free(session, updates["user_id"], person.id)
    for key, value in updates.items():
        setattr(person, key, value)
    await session.flush()
    await session.refresh(person)
    return with_edit_flag(person, user)


@router.delete("/{person_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_person(
    person_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    person = await _get_editable_person(session, person_id, user)
    in_group = (
        await session.execute(
            select(GiftGroupMembership.id)
            .where(GiftGroupMembership.person_id == person_id)
            .limit(1)
        )
    ).first()
    if in_group:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Remove the person from their groups first",
        )
    # SQLite does not enforce foreign keys here, so clean up explicitly.
    await session.execute(
        delete(GiftDraw).where(
            or_(GiftDraw.giver_id == person_id, GiftDraw.receiver_id == person_id)
        )
    )
    await session.execute(
        update(Wishlist).where(Wishlist.person_id == person_id).values(person_id=None)
    )
    await session.execute(delete(Person).where(Person.id == person_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _get_editable_person(session: AsyncSession, person_id: str, user: User) -> Person:
    person = await session.get(Person, person_id)
    if person is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    if not can_edit_person(person, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="You cannot change this person"
        )
    return person


__all__ = ["router"]
