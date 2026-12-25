"""Gift Exchange (Secret Santa) API.

Endpoints are gated behind the ``ENABLE_GIFT_EXCHANGE`` feature flag and require
authentication. The organizer (group owner) manages groups, members and runs the
draw; account-holding members (a person linked to the user) have read-only access
to their own assignment, and to the full list of who gives to whom if the
organizer has turned on ``show_assignments`` for the group.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, selectinload

from app.api.deps import get_current_user
from app.core.config import effective_value
from app.db.session import get_session
from app.models.core import User, UserRole
from app.models.gift_exchange import GiftDraw, GiftGroup, GiftGroupMembership, Person
from app.models.wishlist import Wishlist
from app.schemas import (
    GiftAssignmentOut,
    GiftDrawResult,
    GiftGroupAddMember,
    GiftGroupCreate,
    GiftGroupOut,
    GiftGroupUpdate,
    GiftHistoryIn,
    GiftMyAssignment,
    PersonOut,
)
from app.services.gift_exchange import compute_draw

router = APIRouter(
    prefix="/gift-exchange",
    tags=["gift-exchange"],
)


async def require_gift_exchange(session: AsyncSession = Depends(get_session)) -> None:
    if not await effective_value("ENABLE_GIFT_EXCHANGE", session):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Gift exchange feature is disabled",
        )


# Router-level gate so every endpoint respects the feature flag.
router.dependencies.append(Depends(require_gift_exchange))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
async def _load_group(session: AsyncSession, group_id: str) -> GiftGroup:
    group = (
        await session.execute(
            select(GiftGroup)
            .where(GiftGroup.id == group_id)
            .options(
                selectinload(GiftGroup.memberships).selectinload(GiftGroupMembership.person)
            )
        )
    ).scalar_one_or_none()
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    return group


async def _access_role(session: AsyncSession, group: GiftGroup, user: User) -> Optional[str]:
    if group.owner_id == user.id:
        return "owner"
    linked = (
        await session.execute(
            select(GiftGroupMembership)
            .join(Person)
            .where(
                GiftGroupMembership.group_id == group.id,
                Person.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    return "participant" if linked else None


async def _require_owner(session: AsyncSession, group: GiftGroup, user: User) -> None:
    if group.owner_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the group organizer can do this",
        )


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _current_year() -> int:
    return _today().year


def _open_years() -> list[int]:
    """Years whose draws may still be in use, newest first.

    Gifts for a Christmas draw are sometimes handed over after New Year, so last
    year's draw stays open through February.
    """
    today = _today()
    return [today.year, today.year - 1] if today.month <= 2 else [today.year]


async def _draw_year(session: AsyncSession, group_id: str) -> int:
    """The year of the draw to show: the newest open one, or this year if none."""
    newest = (
        await session.execute(
            select(func.max(GiftDraw.year)).where(
                GiftDraw.group_id == group_id, GiftDraw.year.in_(_open_years())
            )
        )
    ).scalar_one_or_none()
    return newest or _current_year()


def _member_persons(group: GiftGroup, user: User) -> list[Person]:
    return [with_edit_flag(m.person, user) for m in group.memberships]


def can_edit_person(person: Person, user: User) -> bool:
    """An admin, the linked user or whoever added the person may change them.

    Organizing a group with the person in it is not enough, because anyone can
    create a group and add anybody to it.
    """
    return user.role == UserRole.ADMIN or user.id in (person.user_id, person.created_by)


def with_edit_flag(person: Person, user: User) -> Person:
    person.can_edit = can_edit_person(person, user)
    return person


async def assert_user_link_free(
    session: AsyncSession, user_id: Optional[str], person_id: Optional[str] = None
) -> None:
    """An account can be linked to one person only."""
    if user_id is None:
        return
    if await session.get(User, user_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    linked = (
        await session.execute(select(Person.id).where(Person.user_id == user_id))
    ).scalar_one_or_none()
    if linked and linked != person_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This user is already linked to another person",
        )


async def is_assigned_giver(session: AsyncSession, person_id: Optional[str], user: User) -> bool:
    """Whether ``user`` drew the person in a draw that is still in use.

    Only draws run by whoever added the person count. Otherwise anyone could make
    a group of two and draw somebody to get into their private wishlist.
    """
    if person_id is None:
        return False
    giver, receiver = aliased(Person), aliased(Person)
    row = (
        await session.execute(
            select(GiftDraw.id)
            .join(GiftGroup, GiftGroup.id == GiftDraw.group_id)
            .join(giver, giver.id == GiftDraw.giver_id)
            .join(receiver, receiver.id == GiftDraw.receiver_id)
            .where(
                GiftDraw.receiver_id == person_id,
                GiftDraw.year.in_(_open_years()),
                giver.user_id == user.id,
                GiftGroup.owner_id == receiver.created_by,
            )
            .limit(1)
        )
    ).first()
    return row is not None


async def _wishlist_slugs_by_person(
    session: AsyncSession, person_ids: set[str]
) -> dict[str, str]:
    """Map person_id -> wishlist slug for persons that have a linked wishlist."""
    if not person_ids:
        return {}
    rows = (
        await session.execute(
            select(Wishlist.slug, Wishlist.person_id).where(
                Wishlist.person_id.in_(person_ids)
            )
        )
    ).all()
    return {pid: slug for slug, pid in rows}


# ---------------------------------------------------------------------------
# Groups
# ---------------------------------------------------------------------------
@router.get("/groups", response_model=list[GiftGroupOut])
async def list_groups(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[GiftGroupOut]:
    owned = (
        await session.execute(
            select(GiftGroup)
            .where(GiftGroup.owner_id == user.id)
            .options(
                selectinload(GiftGroup.memberships).selectinload(GiftGroupMembership.person)
            )
        )
    ).scalars().all()

    participated = (
        await session.execute(
            select(GiftGroup)
            .join(GiftGroupMembership)
            .join(Person)
            .where(Person.user_id == user.id)
        )
    ).scalars().all()

    owned_ids = {g.id for g in owned}
    result: list[GiftGroupOut] = []
    for g in owned:
        out = GiftGroupOut.model_validate(g)
        out.members = [PersonOut.model_validate(p) for p in _member_persons(g, user)]
        # Owners who are also participants see their own assignment on the card.
        out.my_assignment = await _my_assignment(session, g, user)
        result.append(out)
    for g in participated:
        if g.id in owned_ids:
            continue
        # Participants only see the group exists, never the member list.
        out = GiftGroupOut.model_validate(g)
        out.members = []
        out.my_assignment = await _my_assignment(session, g, user)
        result.append(out)
    return result


@router.post("/groups", response_model=GiftGroupOut, status_code=status.HTTP_201_CREATED)
async def create_group(
    payload: GiftGroupCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> GiftGroup:
    group = GiftGroup(name=payload.name, owner_id=user.id)
    session.add(group)
    await session.flush()
    await session.refresh(group, attribute_names=["memberships"])
    return group


@router.get("/groups/{group_id}", response_model=GiftGroupOut)
async def get_group(
    group_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> GiftGroupOut:
    group = await _load_group(session, group_id)
    role = await _access_role(session, group, user)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")

    if role == "owner":
        out = GiftGroupOut.model_validate(group)
        out.members = [PersonOut.model_validate(p) for p in _member_persons(group, user)]
        return out

    # Participant: no member details (family, linked account). The pairings are
    # served by the assignments endpoint.
    my = await _my_assignment(session, group, user)
    out = GiftGroupOut.model_validate(group)
    out.members = []
    out.my_assignment = my
    return out


@router.put("/groups/{group_id}", response_model=GiftGroupOut)
async def update_group(
    group_id: str,
    payload: GiftGroupUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> GiftGroup:
    group = await _load_group(session, group_id)
    await _require_owner(session, group, user)
    if payload.name is not None:
        group.name = payload.name
    if payload.show_assignments is not None:
        group.show_assignments = payload.show_assignments
    await session.flush()
    await session.refresh(group, attribute_names=["memberships"])
    return group


@router.delete("/groups/{group_id}")
async def delete_group(
    group_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    group = await _load_group(session, group_id)
    await _require_owner(session, group, user)
    await session.delete(group)
    await session.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Members (global people linked into a group)
# ---------------------------------------------------------------------------
@router.post("/groups/{group_id}/members", response_model=PersonOut, status_code=status.HTTP_201_CREATED)
async def add_member(
    group_id: str,
    payload: GiftGroupAddMember,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Person:
    group = await _load_group(session, group_id)
    await _require_owner(session, group, user)

    person: Optional[Person] = None
    if payload.person_id:
        person = await session.get(Person, payload.person_id)
        if person is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Person not found"
            )
    elif payload.name:
        await assert_user_link_free(session, payload.user_id)
        person = Person(
            name=payload.name,
            family=payload.family,
            user_id=payload.user_id,
            created_by=user.id,
        )
        session.add(person)
        await session.flush()
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide person_id or name",
        )

    existing = (
        await session.execute(
            select(GiftGroupMembership).where(
                GiftGroupMembership.group_id == group.id,
                GiftGroupMembership.person_id == person.id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        session.add(GiftGroupMembership(group_id=group.id, person_id=person.id))
        await session.flush()

    await session.refresh(person)
    return with_edit_flag(person, user)


@router.delete("/groups/{group_id}/members/{person_id}")
async def remove_member(
    group_id: str,
    person_id: str,
    update_draw: bool = False,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    group = await _load_group(session, group_id)
    await _require_owner(session, group, user)
    membership = (
        await session.execute(
            select(GiftGroupMembership).where(
                GiftGroupMembership.group_id == group.id,
                GiftGroupMembership.person_id == person_id,
            )
        )
    ).scalar_one_or_none()
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    person = membership.person
    await session.delete(membership)
    if update_draw:
        await _take_out_of_draw(session, group, person)
    await session.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Draw
# ---------------------------------------------------------------------------
@router.post("/groups/{group_id}/draw", response_model=GiftDrawResult)
async def run_draw(
    group_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> GiftDrawResult:
    group = await _load_group(session, group_id)
    await _require_owner(session, group, user)

    persons = _member_persons(group, user)
    if len(persons) < 2:
        return GiftDrawResult(
            year=_current_year(),
            assignments=[],
            unsolvable=True,
            message="Need at least two members to draw.",
        )

    year = _current_year()
    previous = await _historical_pairs(session, group.id, year)

    mapping = compute_draw(
        [{"id": p.id, "family": p.family} for p in persons],
        previous_pairs=previous,
    )
    if mapping is None:
        return GiftDrawResult(
            year=year,
            assignments=[],
            unsolvable=True,
            message=(
                "No valid assignment exists with the current family and history "
                "constraints. Try relaxing a family, or add more members."
            ),
        )

    # Replace any existing draw for this year.
    existing = (
        await session.execute(
            select(GiftDraw).where(
                GiftDraw.group_id == group.id, GiftDraw.year == year
            )
        )
    ).scalars().all()
    for row in existing:
        await session.delete(row)
    await session.flush()

    names = {p.id: p.name for p in persons}
    receiver_ids = set(mapping.values())
    slug_by_person = await _wishlist_slugs_by_person(session, receiver_ids)
    assignments = [
        GiftAssignmentOut(
            giver_id=giver,
            giver_name=names[giver],
            receiver_id=receiver,
            receiver_name=names[receiver],
            receiver_wishlist_slug=slug_by_person.get(receiver),
        )
        for giver, receiver in mapping.items()
    ]
    for a in assignments:
        session.add(
            GiftDraw(
                group_id=group.id,
                year=year,
                giver_id=a.giver_id,
                receiver_id=a.receiver_id,
            )
        )
    await session.flush()
    return GiftDrawResult(year=year, assignments=assignments)


@router.get("/groups/{group_id}/assignments", response_model=list[GiftAssignmentOut])
async def get_assignments(
    group_id: str,
    year: Optional[int] = None,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[GiftAssignmentOut]:
    """Who gives to whom. Readable by the organizer, and by linked members when the
    group has ``show_assignments`` on."""
    group = await _load_group(session, group_id)
    role = await _access_role(session, group, user)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    if role != "owner" and not group.show_assignments:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The organizer has not made the assignments visible to members",
        )
    year = year or await _draw_year(session, group.id)
    rows = (
        await session.execute(
            select(GiftDraw).where(
                GiftDraw.group_id == group.id, GiftDraw.year == year
            )
        )
    ).scalars().all()
    if not rows:
        return []
    ids = {r.giver_id for r in rows} | {r.receiver_id for r in rows}
    names = {
        p.id: p.name
        for p in (
            await session.execute(select(Person).where(Person.id.in_(ids)))
        ).scalars().all()
    }
    # Knowing the slug is enough to open an unlisted wishlist, so members only get
    # their own receiver's (via my_assignment), not everyone's.
    slug_by_person = (
        await _wishlist_slugs_by_person(session, ids) if role == "owner" else {}
    )
    return [
        GiftAssignmentOut(
            giver_id=r.giver_id,
            giver_name=names.get(r.giver_id, "?"),
            receiver_id=r.receiver_id,
            receiver_name=names.get(r.receiver_id, "?"),
            receiver_wishlist_slug=slug_by_person.get(r.receiver_id),
        )
        for r in rows
    ]


@router.post(
    "/groups/{group_id}/assignments",
    response_model=list[GiftAssignmentOut],
    status_code=status.HTTP_201_CREATED,
)
async def set_assignments(
    group_id: str,
    payload: GiftHistoryIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[GiftAssignmentOut]:
    """Set the full set of pairings for a (usually past) year.

    Use this to record previous years' gifts so the first in-app draw avoids
    repeating them. Replaces any draws already stored for that year.
    """
    group = await _load_group(session, group_id)
    await _require_owner(session, group, user)

    member_ids = set(
        (
            await session.execute(
                select(GiftGroupMembership.person_id).where(
                    GiftGroupMembership.group_id == group.id
                )
            )
        ).scalars().all()
    )
    if not member_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Group has no members.")

    seen_givers = set()
    for pair in payload.assignments:
        if pair.giver_id not in member_ids or pair.receiver_id not in member_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Pairing references a non-member.",
            )
        if pair.giver_id == pair.receiver_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="A person cannot give to themselves.",
            )
        if pair.giver_id in seen_givers:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Duplicate giver in history.",
            )
        seen_givers.add(pair.giver_id)

    existing = (
        await session.execute(
            select(GiftDraw).where(
                GiftDraw.group_id == group.id, GiftDraw.year == payload.year
            )
        )
    ).scalars().all()
    for row in existing:
        await session.delete(row)
    await session.flush()

    names = {
        p.id: p.name
        for p in (
            await session.execute(select(Person).where(Person.id.in_(member_ids)))
        ).scalars().all()
    }
    slug_by_person = await _wishlist_slugs_by_person(session, member_ids)
    out: list[GiftAssignmentOut] = []
    for pair in payload.assignments:
        session.add(
            GiftDraw(
                group_id=group.id,
                year=payload.year,
                giver_id=pair.giver_id,
                receiver_id=pair.receiver_id,
            )
        )
        out.append(
            GiftAssignmentOut(
                giver_id=pair.giver_id,
                giver_name=names.get(pair.giver_id, "?"),
                receiver_id=pair.receiver_id,
                receiver_name=names.get(pair.receiver_id, "?"),
                receiver_wishlist_slug=slug_by_person.get(pair.receiver_id),
            )
        )
    await session.flush()
    return out


@router.get("/groups/{group_id}/history", response_model=list[int])
async def list_history_years(
    group_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[int]:
    """Distinct years that have recorded draws (past or current), newest first."""
    group = await _load_group(session, group_id)
    await _require_owner(session, group, user)
    rows = (
        await session.execute(
            select(GiftDraw.year)
            .where(GiftDraw.group_id == group.id)
            .distinct()
            .order_by(GiftDraw.year.desc())
        )
    ).scalars().all()
    return list(rows)


@router.get("/groups/{group_id}/assignment/me", response_model=GiftMyAssignment)
async def my_assignment_endpoint(
    group_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> GiftMyAssignment:
    group = await _load_group(session, group_id)
    role = await _access_role(session, group, user)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    my = await _my_assignment(session, group, user)
    if my is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No assignment yet — the organizer hasn't run the draw.",
        )
    return my


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
async def _historical_pairs(
    session: AsyncSession, group_id: str, year: int
) -> list[tuple[str, str]]:
    """All recorded giver/receiver pairs from years before ``year``.

    Manually-entered history (see ``set_assignments``) and prior in-app draws are
    both avoided so the first in-app draw can respect previous years' gifts.
    """
    rows = (
        await session.execute(
            select(GiftDraw.giver_id, GiftDraw.receiver_id).where(
                GiftDraw.group_id == group_id, GiftDraw.year < year
            )
        )
    ).all()
    return [(g, r) for g, r in rows]


async def _take_out_of_draw(session: AsyncSession, group: GiftGroup, person: Person) -> None:
    """Take a person out of this year's draw without redrawing for everybody else.

    Whoever gave to them takes over their recipient, if the rules of the draw allow
    it. Otherwise that giver is left without a recipient.
    """
    year = _current_year()
    rows = (
        await session.execute(
            select(GiftDraw)
            .where(
                GiftDraw.group_id == group.id,
                GiftDraw.year == year,
                or_(GiftDraw.giver_id == person.id, GiftDraw.receiver_id == person.id),
            )
            .options(selectinload(GiftDraw.giver), selectinload(GiftDraw.receiver))
        )
    ).scalars().all()
    own = next((r for r in rows if r.giver_id == person.id), None)
    incoming = next((r for r in rows if r.receiver_id == person.id), None)
    if own:
        await session.delete(own)
    if incoming is None:
        return
    giver, receiver = incoming.giver, own.receiver if own else None
    allowed = (
        receiver is not None
        and receiver.id != giver.id
        and not (giver.family and giver.family == receiver.family)
        and (giver.id, receiver.id) not in await _historical_pairs(session, group.id, year)
    )
    if allowed:
        incoming.receiver_id = receiver.id
    else:
        await session.delete(incoming)


async def _my_assignment(
    session: AsyncSession, group: GiftGroup, user: User
) -> Optional[GiftMyAssignment]:
    membership = (
        await session.execute(
            select(GiftGroupMembership)
            .join(Person)
            .where(
                GiftGroupMembership.group_id == group.id,
                Person.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if membership is None:
        return None
    year = await _draw_year(session, group.id)
    draw = (
        await session.execute(
            select(GiftDraw).where(
                GiftDraw.group_id == group.id,
                GiftDraw.year == year,
                GiftDraw.giver_id == membership.person_id,
            )
        )
    ).scalar_one_or_none()
    if draw is None:
        return None
    receiver = (
        await session.execute(
            select(Person).where(Person.id == draw.receiver_id)
        )
    ).scalar_one_or_none()
    slug = None
    if receiver:
        slug_row = (
            await session.execute(
                select(Wishlist.slug).where(Wishlist.person_id == receiver.id)
            )
        ).scalar_one_or_none()
        slug = slug_row
    return GiftMyAssignment(
        year=year, receiver_name=receiver.name if receiver else "?", receiver_wishlist_slug=slug
    )


__all__ = ["router"]
