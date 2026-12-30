"""Elara family-companion models (RFP modules B, E, F, G).

Scoped, additive module: household/members/invitations, personal vs shared
family memory, reminders and proactive-notification preferences. Existing Omi
auth (Firebase uid), conversations, memories and action items are reused; this
module adds the family layer on top and never replaces them.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Optional

from pydantic import BaseModel, Field


class MemberRole(StrEnum):
    ADMIN = 'admin'
    MEMBER = 'member'
    CHILD = 'child'
    ELDERLY = 'elderly'
    GUEST = 'guest'


class MemoryScope(StrEnum):
    PERSONAL = 'personal'
    SHARED = 'shared'


class Recurrence(StrEnum):
    NONE = 'none'
    DAILY = 'daily'
    WEEKLY = 'weekly'
    MONTHLY = 'monthly'


# RFP target languages. Groq Whisper auto-detects language (no forced hint),
# so code-mixed Hinglish and these languages share one transcription path.
ELARA_LANGUAGES: dict[str, dict[str, str]] = {
    'en': {'name': 'English', 'script': 'Latin', 'native_name': 'English'},
    'hi': {'name': 'Hindi', 'script': 'Devanagari', 'native_name': 'हिन्दी'},
    'mr': {'name': 'Marathi', 'script': 'Devanagari', 'native_name': 'मराठी'},
    'gu': {'name': 'Gujarati', 'script': 'Gujarati', 'native_name': 'ગુજરાતી'},
    'ur': {'name': 'Urdu', 'script': 'Nastaliq', 'native_name': 'اردو'},
    # Roman Urdu is an input/output option to evaluate, not a separate STT
    # language: Whisper returns Urdu script; romanisation is a display layer.
    'ur-roman': {'name': 'Roman Urdu (evaluate)', 'script': 'Latin', 'native_name': 'Roman Urdu'},
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class HouseholdCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    timezone: str = 'Asia/Kolkata'
    default_language: str = 'hi'


class Household(BaseModel):
    id: str
    name: str
    timezone: str = 'Asia/Kolkata'
    default_language: str = 'hi'
    created_by: str
    created_at: datetime = Field(default_factory=_now)


class MemberProfile(BaseModel):
    uid: str
    household_id: str
    display_name: str = ''
    role: MemberRole = MemberRole.MEMBER
    language: str = 'hi'
    # Child profiles: an admin must approve shared-memory writes.
    parental_controls: bool = False
    # Elderly accessibility: larger text / slower TTS hints for clients.
    accessibility_large_text: bool = False
    joined_at: datetime = Field(default_factory=_now)


class MemberUpdate(BaseModel):
    display_name: Optional[str] = None
    role: Optional[MemberRole] = None
    language: Optional[str] = None
    parental_controls: Optional[bool] = None
    accessibility_large_text: Optional[bool] = None


class InvitationCreate(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None
    role: MemberRole = MemberRole.MEMBER


class Invitation(BaseModel):
    id: str
    household_id: str
    email: Optional[str] = None
    phone: Optional[str] = None
    role: MemberRole = MemberRole.MEMBER
    invited_by: str
    status: str = 'pending'  # pending | accepted | revoked
    created_at: datetime = Field(default_factory=_now)


class FamilyMemoryCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    scope: MemoryScope = MemoryScope.PERSONAL
    category: str = 'fact'  # fact|preference|event|birthday|anniversary|shopping|appointment
    language: str = 'hi'


class FamilyMemory(BaseModel):
    id: str
    household_id: str
    owner_uid: str
    content: str
    scope: MemoryScope = MemoryScope.PERSONAL
    category: str = 'fact'
    language: str = 'hi'
    approved: bool = True  # child shared writes start unapproved
    created_at: datetime = Field(default_factory=_now)


class ReminderCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    remind_at: datetime
    recurrence: Recurrence = Recurrence.NONE
    timezone: str = 'Asia/Kolkata'
    # Shared reminders notify the household; personal only the owner.
    scope: MemoryScope = MemoryScope.PERSONAL
    language: str = 'hi'


class Reminder(BaseModel):
    id: str
    household_id: str
    owner_uid: str
    title: str
    remind_at: datetime
    recurrence: Recurrence = Recurrence.NONE
    timezone: str = 'Asia/Kolkata'
    scope: MemoryScope = MemoryScope.PERSONAL
    language: str = 'hi'
    completed: bool = False
    created_at: datetime = Field(default_factory=_now)


class NotificationPreferences(BaseModel):
    uid: str
    household_id: str
    daily_summary_enabled: bool = True
    event_reminders_enabled: bool = True
    quiet_hours_start: str = '22:00'  # local HH:MM
    quiet_hours_end: str = '07:00'
    timezone: str = 'Asia/Kolkata'
    language: str = 'hi'


class SpeakerIdentification(BaseModel):
    """Voice identification result. Never sufficient auth for sensitive ops."""

    member_uid: Optional[str] = None
    confidence: float = 0.0
    identified: bool = False
    requires_confirmation: bool = True
