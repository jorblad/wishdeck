from __future__ import annotations

import base64
import re
from datetime import datetime
from typing import Annotated, Any, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator


# --------------------------------------------------------------------------
# Common / utils
# --------------------------------------------------------------------------
class ScrapeLinkResponse(BaseModel):
    url: str
    title: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    image_url: Optional[str] = None
    favicon: Optional[str] = None


class ExtractedLink(BaseModel):
    title: Optional[str] = None
    url: str


# --------------------------------------------------------------------------
# Settings (hybrid engine)
# --------------------------------------------------------------------------
class SettingOut(BaseModel):
    key: str
    value: Any = None
    type: str
    group: str
    label: str
    help: Optional[str] = None
    is_env_overridden: bool
    source: str  # "env" | "database"
    editable: bool
    public: bool


class SettingsUpdate(BaseModel):
    """Partial update of UI-editable settings (env-overridden keys rejected)."""
    values: dict[str, Any] = Field(..., description="key -> value")


class SettingsResponse(BaseModel):
    settings: list[SettingOut]


# --------------------------------------------------------------------------
# Auth
# --------------------------------------------------------------------------
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "cookie"


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    username: Optional[str] = None
    password: str
    full_name: Optional[str] = None


class UserOut(BaseModel):
    id: str
    email: str
    username: Optional[str] = None
    full_name: Optional[str] = None
    role: str
    is_active: bool
    auth_provider: str
    avatar_url: Optional[str] = None


class AdminUserOut(UserOut):
    # Signed up on their own, and no admin has seen it yet.
    is_new: bool = False


class NewUsersOut(BaseModel):
    count: int


class NewUsersSeenRequest(BaseModel):
    user_ids: list[str]


class PushKeyOut(BaseModel):
    public_key: str


class PushKeys(BaseModel):
    p256dh: str = Field(..., max_length=128)
    auth: str = Field(..., max_length=64)

    @field_validator("p256dh", "auth")
    @classmethod
    def _right_length(cls, value: str, info: Any) -> str:
        expected = {"p256dh": 65, "auth": 16}[info.field_name]
        if len(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))) != expected:
            raise ValueError("Not a push key")
        return value


class PushSubscriptionIn(BaseModel):
    """What the browser's ``PushSubscription.toJSON()`` returns."""

    endpoint: str = Field(..., max_length=1024, pattern="^https://")
    keys: PushKeys


class PushUnsubscribeRequest(BaseModel):
    endpoint: str


class NoticeTestOut(BaseModel):
    # Channel -> why it failed, or null when it was sent.
    results: dict[str, Optional[str]]


class CreateUserRequest(BaseModel):
    email: str
    username: Optional[str] = None
    password: str
    full_name: Optional[str] = None
    role: str = "user"  # user | admin


class UpdateSelfRequest(BaseModel):
    """Self-service profile update for the logged-in user (display name only)."""

    full_name: Optional[str] = Field(None, max_length=255)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str


class UpdateUserRequest(BaseModel):
    email: Optional[str] = None
    username: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None


class OIDCLoginRequest(BaseModel):
    code: str
    state: Optional[str] = None
    redirect_uri: Optional[str] = None


# --------------------------------------------------------------------------
# Wishlist / items
# --------------------------------------------------------------------------
class CategoryBase(BaseModel):
    name: str
    color: str = "#1976d2"
    is_global: bool = False


class CategoryOut(CategoryBase):
    id: str
    wishlist_id: Optional[str] = None


class WishItemBase(BaseModel):
    title: str
    description: Optional[str] = None
    url: Optional[str] = None
    image_url: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    priority: int = 0
    quantity: Optional[int] = None
    category_id: Optional[str] = None
    archived: bool = False


def _web_link(value: str | None) -> str | None:
    """Only web addresses: any other kind of link could run code when it is clicked."""
    value = (value or "").strip()
    if not value:
        return None
    if re.match(r"https?://", value, re.IGNORECASE):
        return value
    # A colon before a port, as in example.com:8080, does not make it a scheme.
    if re.match(r"[a-z][a-z0-9+.-]*:(?!\d)", value, re.IGNORECASE):
        raise ValueError("The link must start with http:// or https://")
    return f"https://{value.lstrip('/')}"


def _image_link(value: str | None) -> str | None:
    """Like a web link, but pictures may also be embedded."""
    if value and value.strip().lower().startswith("data:image/"):
        return value.strip()
    return _web_link(value)


class WishItemCreate(WishItemBase):
    url: Annotated[Optional[str], AfterValidator(_web_link)] = None
    image_url: Annotated[Optional[str], AfterValidator(_image_link)] = None


class WishItemUpdate(WishItemCreate):
    """Only the fields that are sent are changed."""

    title: Optional[str] = None


class WishItemOut(WishItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    wishlist_id: str
    # Deleted from the list, but still claimed. Such items are never sent to the
    # person the list is for.
    removed: bool = False
    # Always "open" for the person the list is for, so gifts stay a surprise.
    status: str
    # Only filled in for signed-in viewers, never for the recipient.
    claimed_by_name: Optional[str] = None
    claimed_by_me: bool = False
    # Claimed without an account, or by an account that is gone. Any signed-in
    # viewer but the recipient may release it, because maybe nobody else can.
    claim_abandoned: bool = False


class ClaimOut(WishItemOut):
    # Returned once, to a visitor without an account. It is the only way for
    # them to release the item or mark it as bought later.
    claim_token: Optional[str] = None


class BulkItemImportRequest(BaseModel):
    text: str
    category_id: Optional[str] = None
    scrape: bool = False


class BulkItemImportResponse(BaseModel):
    created: int
    items: list[WishItemOut]


class WishlistBase(BaseModel):
    title: str
    description: Optional[str] = None
    visibility: str = "private"
    allow_claims: bool = True
    cover_image: Optional[str] = None


class WishlistCreate(WishlistBase):
    # Left out = the DEFAULT_VISIBILITY setting.
    visibility: Optional[str] = None
    # Link the new wishlist to a global Person (Gift Exchange).
    person_id: Optional[str] = None


class WishlistUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    visibility: Optional[str] = None
    allow_claims: Optional[bool] = None
    cover_image: Optional[str] = None
    archived: Optional[bool] = None
    # Link this wishlist to a global Person (Gift Exchange). Pass null to unlink.
    person_id: Optional[str] = None


class WishlistOut(WishlistBase):
    id: str
    slug: str
    owner_id: str
    archived: bool
    created_at: datetime
    person_id: Optional[str] = None
    categories: list[CategoryOut] = []
    items: list[WishItemOut] = []
    shared_with_me: bool = False
    can_edit: bool = False
    can_manage: bool = False
    # The viewer is the one who gets the gifts: claims are hidden from them.
    is_recipient: bool = False
    collaborator_count: int = 0


class WishlistPublicSummary(BaseModel):
    """Lightweight summary of a publicly listed wishlist for the start-page directory.

    Unlike :class:`WishlistOut` it intentionally omits items, shares and the
    owner id, and only public (never unlisted/private) lists are returned.
    """

    id: str
    slug: str
    title: str
    description: Optional[str] = None
    cover_image: Optional[str] = None
    visibility: str
    owner_name: Optional[str] = None
    item_count: int = 0


class CollaboratorUser(BaseModel):
    id: str
    email: str
    username: Optional[str] = None
    full_name: Optional[str] = None


class WishlistShareOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    wishlist_id: str
    user_id: str
    can_edit: bool
    can_manage: bool
    user: CollaboratorUser


class WishlistShareCreate(BaseModel):
    user_id: str
    can_edit: bool = True
    can_manage: bool = False


class WishlistShareUpdate(BaseModel):
    can_edit: Optional[bool] = None
    can_manage: Optional[bool] = None


class UserSearchOut(BaseModel):
    id: str
    email: str
    username: Optional[str] = None
    full_name: Optional[str] = None


__all__ = [
    "ScrapeLinkResponse",
    "ExtractedLink",
    "SettingOut",
    "SettingsUpdate",
    "SettingsResponse",
    "TokenResponse",
    "LoginRequest",
    "RegisterRequest",
    "ChangePasswordRequest",
    "PasswordResetRequest",
    "PasswordResetConfirm",
    "UserOut",
    "AdminUserOut",
    "NewUsersOut",
    "NewUsersSeenRequest",
    "PushKeyOut",
    "PushKeys",
    "PushSubscriptionIn",
    "PushUnsubscribeRequest",
    "NoticeTestOut",
    "OIDCLoginRequest",
    "CategoryBase",
    "CategoryOut",
    "WishItemBase",
    "WishItemCreate",
    "WishItemUpdate",
    "WishItemOut",
    "ClaimOut",
    "BulkItemImportRequest",
    "BulkItemImportResponse",
    "WishlistBase",
    "WishlistCreate",
    "WishlistUpdate",
    "WishlistOut",
    "CollaboratorUser",
    "WishlistShareOut",
    "WishlistShareCreate",
    "WishlistShareUpdate",
    "UserSearchOut",
    # Gift Exchange (Secret Santa)
    "GiftGroupCreate",
    "GiftGroupUpdate",
    "PersonBase",
    "PersonCreate",
    "PersonUpdate",
    "PersonOut",
    "GiftGroupAddMember",
    "GiftGroupOut",
    "GiftAssignmentOut",
    "GiftDrawResult",
    "GiftMyAssignment",
    "GiftPairIn",
    "GiftHistoryIn",
]


# --------------------------------------------------------------------------
# Gift Exchange (Secret Santa)
# --------------------------------------------------------------------------
class GiftGroupCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class GiftGroupUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    # Whether members can see the full list of who gives to whom.
    show_assignments: Optional[bool] = None


class PersonBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    family: Optional[str] = Field(None, max_length=120)


class PersonCreate(PersonBase):
    user_id: Optional[str] = None


class PersonUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    family: Optional[str] = Field(None, max_length=120)
    # Set to null to unlink from a user.
    user_id: Optional[str] = None


class PersonOut(PersonBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: Optional[str] = None
    # Whether the viewer may change this person.
    can_edit: bool = False


class GiftGroupAddMember(BaseModel):
    """Add a person to a group. Reference an existing person via ``person_id``
    or supply ``name`` (and optionally ``family``/``user_id``) to create one."""

    person_id: Optional[str] = None
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    family: Optional[str] = Field(None, max_length=120)
    user_id: Optional[str] = None


class GiftGroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    owner_id: str
    show_assignments: bool = False
    members: list[PersonOut] = []
    my_assignment: Optional["GiftMyAssignment"] = None


class GiftAssignmentOut(BaseModel):
    giver_id: str
    giver_name: str
    receiver_id: str
    receiver_name: str
    # Slug of the receiver's linked wishlist, if they have one. Lets the UI link
    # straight from "who gives what" to that wishlist (access still depends on the
    # wishlist's visibility).
    receiver_wishlist_slug: Optional[str] = None


class GiftPairIn(BaseModel):
    """A single historical giver -> receiver pairing for a given year."""

    giver_id: str
    receiver_id: str


class GiftHistoryIn(BaseModel):
    """A full set of pairings for one (usually past) year, entered manually so
    the first in-app draw can avoid repeating them."""

    year: int = Field(..., ge=2000, le=3000)
    assignments: list[GiftPairIn]


class GiftDrawResult(BaseModel):
    year: int
    assignments: list[GiftAssignmentOut]
    unsolvable: bool = False
    message: Optional[str] = None


class GiftMyAssignment(BaseModel):
    year: int
    receiver_name: str
    receiver_wishlist_slug: Optional[str] = None

