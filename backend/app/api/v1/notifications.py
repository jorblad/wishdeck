"""Notifications to admins: browser push subscriptions and a test message."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin
from app.core import admin_notice, web_push
from app.db.session import get_session
from app.models.core import PushSubscription, User
from app.schemas import NoticeTestOut, PushKeyOut, PushSubscriptionIn, PushUnsubscribeRequest

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("/push/key", response_model=PushKeyOut)
async def push_key(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
) -> PushKeyOut:
    """The key that a browser needs to accept messages from this installation."""
    return PushKeyOut(public_key=web_push.public_key(await web_push.ensure_private_key(session)))


@router.post("/push/subscribe", status_code=status.HTTP_204_NO_CONTENT)
async def subscribe(
    payload: PushSubscriptionIn,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
) -> Response:
    """Notify the admin on this browser. A browser belongs to whoever signed up last."""
    row = await session.scalar(
        select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint)
    )
    if row is None:
        row = PushSubscription(endpoint=payload.endpoint)
        session.add(row)
    row.user_id = admin.id
    row.p256dh = payload.keys.p256dh
    row.auth = payload.keys.auth
    await session.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/push/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe(
    payload: PushUnsubscribeRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    await session.execute(
        delete(PushSubscription).where(
            PushSubscription.endpoint == payload.endpoint, PushSubscription.user_id == user.id
        )
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/test", response_model=NoticeTestOut)
async def send_test(
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
) -> NoticeTestOut:
    """Send a test to the admin who asks, and tell which channels failed and why."""
    recipients = await admin_notice.prepare(session, only=admin)
    await session.commit()  # don't keep the database busy while sending
    results = await admin_notice.deliver(recipients, admin_notice.test_notice(recipients))
    return NoticeTestOut(results=results)


__all__ = ["router"]
