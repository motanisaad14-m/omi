"""Elara family-companion API (RFP modules A-I family layer).

Reuses Omi Firebase auth (uid), conversations/memories/action-items, Groq
Whisper STT + LLM, existing TTS (/v1/tts) and account deletion/export.
This router adds: household + members + invitations, personal/shared family
memory with permission checks, reminders, proactive daily summary + quiet
hours, speaker-identification confidence contract, Elara data export/delete.

FCM/APNs push sending already exists in routers/notifications.py; proactive
delivery scheduling (cron -> push) is deployment wiring, documented in
ELARA.md, not faked here.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from database import elara as db
from models.elara import (
    ELARA_LANGUAGES,
    FamilyMemory,
    FamilyMemoryCreate,
    Household,
    HouseholdCreate,
    Invitation,
    InvitationCreate,
    MemberProfile,
    MemberRole,
    MemberUpdate,
    NotificationPreferences,
    Reminder,
    ReminderCreate,
    SpeakerIdentification,
)
from utils import elara_permissions as perm
from utils.other import endpoints as auth

router = APIRouter()


def _member_or_403(uid: str) -> MemberProfile:
    member = db.get_member(uid)
    if member is None:
        raise HTTPException(status_code=403, detail='Not a member of any Elara household')
    return member


def _admin_or_403(uid: str) -> MemberProfile:
    member = _member_or_403(uid)
    if not perm.can_manage_household(member):
        raise HTTPException(status_code=403, detail='Household admin only')
    return member


@router.get('/v1/elara/languages', tags=['elara'])
def list_languages(uid: str = Depends(auth.get_current_user_uid)) -> dict:
    return {'languages': ELARA_LANGUAGES, 'stt': 'groq-whisper-auto-detect', 'code_mixed': 'hinglish-supported'}


@router.post('/v1/elara/households', tags=['elara'], response_model=Household)
def create_household(req: HouseholdCreate, uid: str = Depends(auth.get_current_user_uid)) -> Household:
    if db.get_member(uid) is not None:
        raise HTTPException(status_code=409, detail='Already in a household')
    household = Household(id=db.new_id(), created_by=uid, **req.model_dump())
    admin = MemberProfile(
        uid=uid, household_id=household.id, role=MemberRole.ADMIN, language=req.default_language
    )
    return db.create_household(household, admin)


@router.get('/v1/elara/household', tags=['elara'])
def get_my_household(uid: str = Depends(auth.get_current_user_uid)) -> dict:
    member = _member_or_403(uid)
    household = db.get_household(member.household_id)
    return {'household': household, 'me': member, 'members': db.list_members(member.household_id)}


@router.patch('/v1/elara/members/{member_uid}', tags=['elara'], response_model=MemberProfile)
def update_member(member_uid: str, req: MemberUpdate, uid: str = Depends(auth.get_current_user_uid)) -> MemberProfile:
    me = _member_or_403(uid)
    if member_uid != uid and not perm.can_manage_household(me):
        raise HTTPException(status_code=403, detail='Admin only for other members')
    target = db.get_member(member_uid)
    if target is None or target.household_id != me.household_id:
        raise HTTPException(status_code=404, detail='Member not found')
    if req.role is not None and not perm.can_manage_household(me):
        raise HTTPException(status_code=403, detail='Only admin can change roles')
    updated = target.model_copy(update={k: v for k, v in req.model_dump().items() if v is not None})
    if updated.role == MemberRole.CHILD:
        updated = updated.model_copy(update={'parental_controls': True})
    if updated.role == MemberRole.ELDERLY and req.accessibility_large_text is None:
        updated = updated.model_copy(update={'accessibility_large_text': True})
    return db.upsert_member(updated)


@router.delete('/v1/elara/members/{member_uid}', tags=['elara'])
def remove_member(member_uid: str, uid: str = Depends(auth.get_current_user_uid)) -> dict:
    me = _admin_or_403(uid)
    target = db.get_member(member_uid)
    if target is None or target.household_id != me.household_id:
        raise HTTPException(status_code=404, detail='Member not found')
    db.remove_member(member_uid)
    return {'removed': member_uid}


@router.post('/v1/elara/invitations', tags=['elara'], response_model=Invitation)
def create_invitation(req: InvitationCreate, uid: str = Depends(auth.get_current_user_uid)) -> Invitation:
    me = _admin_or_403(uid)
    if not req.email and not req.phone:
        raise HTTPException(status_code=422, detail='email or phone required')
    invitation = Invitation(id=db.new_id(), household_id=me.household_id, invited_by=uid, **req.model_dump())
    return db.create_invitation(invitation)


@router.post('/v1/elara/invitations/{invitation_id}/accept', tags=['elara'], response_model=MemberProfile)
def accept_invitation(
    invitation_id: str, display_name: str = '', uid: str = Depends(auth.get_current_user_uid)
) -> MemberProfile:
    invitation = db.get_invitation(invitation_id)
    if invitation is None or invitation.status != 'pending':
        raise HTTPException(status_code=404, detail='Invitation not found or already used')
    if db.get_member(uid) is not None:
        raise HTTPException(status_code=409, detail='Already in a household')
    member = MemberProfile(
        uid=uid,
        household_id=invitation.household_id,
        display_name=display_name,
        role=invitation.role,
        parental_controls=invitation.role == MemberRole.CHILD,
        accessibility_large_text=invitation.role == MemberRole.ELDERLY,
    )
    db.upsert_member(member)
    db.update_invitation(invitation.model_copy(update={'status': 'accepted'}))
    return member


@router.post('/v1/elara/memories', tags=['elara'], response_model=FamilyMemory)
def create_family_memory(req: FamilyMemoryCreate, uid: str = Depends(auth.get_current_user_uid)) -> FamilyMemory:
    me = _member_or_403(uid)
    if me.role == MemberRole.GUEST and req.scope.value == 'shared':
        raise HTTPException(status_code=403, detail='Guests cannot write shared memory')
    memory = FamilyMemory(
        id=db.new_id(),
        household_id=me.household_id,
        owner_uid=uid,
        approved=perm.shared_memory_starts_approved(me) if req.scope.value == 'shared' else True,
        **req.model_dump(),
    )
    return db.create_memory(memory)


@router.get('/v1/elara/memories', tags=['elara'], response_model=list[FamilyMemory])
def list_family_memories(
    scope: Optional[str] = None, uid: str = Depends(auth.get_current_user_uid)
) -> list[FamilyMemory]:
    me = _member_or_403(uid)
    memories = [m for m in db.list_memories(me.household_id) if perm.can_access_memory(me, m)]
    if scope:
        memories = [m for m in memories if m.scope.value == scope]
    return memories


@router.post('/v1/elara/memories/{memory_id}/approve', tags=['elara'])
def approve_family_memory(memory_id: str, uid: str = Depends(auth.get_current_user_uid)) -> dict:
    me = _admin_or_403(uid)
    for memory in db.list_memories(me.household_id):
        if memory.id == memory_id:
            db.create_memory(memory.model_copy(update={'approved': True}))
            return {'approved': memory_id}
    raise HTTPException(status_code=404, detail='Memory not found')


@router.delete('/v1/elara/memories/{memory_id}', tags=['elara'])
def delete_family_memory(memory_id: str, uid: str = Depends(auth.get_current_user_uid)) -> dict:
    me = _member_or_403(uid)
    for memory in db.list_memories(me.household_id):
        if memory.id == memory_id:
            if memory.owner_uid != uid and not perm.can_manage_household(me):
                raise HTTPException(status_code=403, detail='Owner or admin only')
            db.delete_memory(memory_id)
            return {'deleted': memory_id}
    raise HTTPException(status_code=404, detail='Memory not found')


@router.post('/v1/elara/reminders', tags=['elara'], response_model=Reminder)
def create_reminder(req: ReminderCreate, uid: str = Depends(auth.get_current_user_uid)) -> Reminder:
    me = _member_or_403(uid)
    reminder = Reminder(id=db.new_id(), household_id=me.household_id, owner_uid=uid, **req.model_dump())
    return db.create_reminder(reminder)


@router.get('/v1/elara/reminders', tags=['elara'], response_model=list[Reminder])
def list_reminders(uid: str = Depends(auth.get_current_user_uid)) -> list[Reminder]:
    me = _member_or_403(uid)
    return [r for r in db.list_reminders(me.household_id) if perm.can_access_reminder(me, r)]


@router.post('/v1/elara/reminders/{reminder_id}/complete', tags=['elara'], response_model=Reminder)
def complete_reminder(reminder_id: str, uid: str = Depends(auth.get_current_user_uid)) -> Reminder:
    me = _member_or_403(uid)
    reminder = db.get_reminder(reminder_id)
    if reminder is None or not perm.can_access_reminder(me, reminder):
        raise HTTPException(status_code=404, detail='Reminder not found')
    return db.update_reminder(reminder.model_copy(update={'completed': True}))


@router.get('/v1/elara/preferences', tags=['elara'], response_model=NotificationPreferences)
def get_preferences(uid: str = Depends(auth.get_current_user_uid)) -> NotificationPreferences:
    me = _member_or_403(uid)
    return db.get_preferences(uid) or NotificationPreferences(
        uid=uid, household_id=me.household_id, language=me.language
    )


@router.put('/v1/elara/preferences', tags=['elara'], response_model=NotificationPreferences)
def put_preferences(
    req: NotificationPreferences, uid: str = Depends(auth.get_current_user_uid)
) -> NotificationPreferences:
    me = _member_or_403(uid)
    prefs = req.model_copy(update={'uid': uid, 'household_id': me.household_id})
    return db.upsert_preferences(prefs)


@router.get('/v1/elara/daily-summary', tags=['elara'])
def daily_summary(uid: str = Depends(auth.get_current_user_uid)) -> dict:
    me = _member_or_403(uid)
    prefs = db.get_preferences(uid)
    now = datetime.now(timezone.utc)
    summary = perm.build_daily_summary(me, db.list_reminders(me.household_id), db.list_memories(me.household_id), now)
    summary['quiet_hours_active'] = bool(
        prefs and perm.in_quiet_hours(now, prefs.quiet_hours_start, prefs.quiet_hours_end)
    )
    summary['daily_summary_enabled'] = prefs.daily_summary_enabled if prefs else True
    return summary


class SpeakerCandidates(BaseModel):
    candidates: list[tuple[str, float]]


@router.post('/v1/elara/speaker/identify', tags=['elara'], response_model=SpeakerIdentification)
def identify_speaker(req: SpeakerCandidates, uid: str = Depends(auth.get_current_user_uid)) -> SpeakerIdentification:
    """Confidence contract for enrolled-speaker matches from the diarizer.

    Identification personalises only; sensitive operations still require the
    signed-in account (voice is never authentication).
    """
    _member_or_403(uid)
    return perm.identify_speaker(req.candidates)


@router.get('/v1/elara/export', tags=['elara'])
def export_my_elara_data(uid: str = Depends(auth.get_current_user_uid)) -> dict:
    return db.export_member_data(uid)


@router.delete('/v1/elara/me', tags=['elara'])
def delete_my_elara_data(uid: str = Depends(auth.get_current_user_uid)) -> dict:
    """Delete Elara personal data + membership. Full account deletion remains
    DELETE /v1/users/delete-account (existing Omi flow)."""
    return {'deleted': db.delete_member_data(uid)}
