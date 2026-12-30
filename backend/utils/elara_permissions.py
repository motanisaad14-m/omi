"""Elara permission + proactive pure logic (RFP modules B, D, E, F, G, I).

Pure functions only: no I/O, fully unit-testable. Routers enforce these
decisions; voice identification is never authentication for sensitive ops.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from models.elara import FamilyMemory, MemberProfile, MemberRole, MemoryScope, Recurrence, Reminder, SpeakerIdentification

# Below this, a voice match is a suggestion, not an identification.
SPEAKER_IDENTIFY_THRESHOLD = 0.75
# Below this, do not even suggest a member.
SPEAKER_SUGGEST_THRESHOLD = 0.5


def is_household_member(member: MemberProfile | None) -> bool:
    return member is not None


def can_manage_household(member: MemberProfile | None) -> bool:
    return member is not None and member.role == MemberRole.ADMIN


def can_invite(member: MemberProfile | None) -> bool:
    return can_manage_household(member)


def can_access_memory(member: MemberProfile | None, memory: FamilyMemory) -> bool:
    """Personal = owner only. Shared = approved + household member, no guests."""
    if member is None or member.household_id != memory.household_id:
        return False
    if memory.scope == MemoryScope.PERSONAL:
        return member.uid == memory.owner_uid
    if member.role == MemberRole.GUEST:
        return False
    return memory.approved or member.uid == memory.owner_uid or can_manage_household(member)


def shared_memory_starts_approved(member: MemberProfile) -> bool:
    """Child profiles with parental controls need admin approval for shared writes."""
    return not (member.role == MemberRole.CHILD and member.parental_controls)


def can_access_reminder(member: MemberProfile | None, reminder: Reminder) -> bool:
    if member is None or member.household_id != reminder.household_id:
        return False
    if reminder.scope == MemoryScope.PERSONAL:
        return member.uid == reminder.owner_uid
    return member.role != MemberRole.GUEST


def identify_speaker(candidates: list[tuple[str, float]]) -> SpeakerIdentification:
    """Pick best enrolled-speaker candidate with confidence handling.

    Identification only personalises responses. It must never authorise
    sensitive operations (payments, deletion, sharing) — those need the
    signed-in account. Ambiguous/low-confidence matches ask for confirmation.
    """
    if not candidates:
        return SpeakerIdentification()
    uid, confidence = max(candidates, key=lambda c: c[1])
    if confidence < SPEAKER_SUGGEST_THRESHOLD:
        return SpeakerIdentification(confidence=confidence)
    identified = confidence >= SPEAKER_IDENTIFY_THRESHOLD
    return SpeakerIdentification(
        member_uid=uid,
        confidence=confidence,
        identified=identified,
        requires_confirmation=not identified,
    )


def next_reminder_occurrence(reminder: Reminder, after: datetime) -> datetime | None:
    """Next fire time strictly after `after`, honouring recurrence."""
    if reminder.completed and reminder.recurrence == Recurrence.NONE:
        return None
    current = reminder.remind_at
    if current > after:
        return current
    if reminder.recurrence == Recurrence.NONE:
        return None
    step = {
        Recurrence.DAILY: timedelta(days=1),
        Recurrence.WEEKLY: timedelta(weeks=1),
        Recurrence.MONTHLY: timedelta(days=30),
    }[reminder.recurrence]
    while current <= after:
        current += step
    return current


def _parse_hhmm(value: str) -> time:
    hour, minute = value.split(':')
    return time(int(hour), int(minute))


def in_quiet_hours(now_local: datetime, start: str, end: str) -> bool:
    """Quiet hours may wrap midnight (e.g. 22:00-07:00)."""
    current = now_local.time()
    start_t, end_t = _parse_hhmm(start), _parse_hhmm(end)
    if start_t <= end_t:
        return start_t <= current < end_t
    return current >= start_t or current < end_t


def build_daily_summary(
    member: MemberProfile,
    reminders: list[Reminder],
    shared_memories: list[FamilyMemory],
    now: datetime,
) -> dict:
    """Deterministic daily summary payload (LLM phrasing is a client concern)."""
    horizon = now + timedelta(days=1)
    upcoming = []
    for reminder in reminders:
        if not can_access_reminder(member, reminder):
            continue
        nxt = next_reminder_occurrence(reminder, now)
        if nxt is not None and nxt <= horizon:
            upcoming.append({'id': reminder.id, 'title': reminder.title, 'remind_at': nxt.isoformat()})
    upcoming.sort(key=lambda item: item['remind_at'])
    events = [
        {'id': m.id, 'content': m.content, 'category': m.category}
        for m in shared_memories
        if can_access_memory(member, m) and m.category in {'event', 'birthday', 'anniversary', 'appointment'}
    ]
    return {
        'household_id': member.household_id,
        'member_uid': member.uid,
        'language': member.language,
        'upcoming_reminders': upcoming,
        'family_events': events,
        'generated_at': now.isoformat(),
    }
