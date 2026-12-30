"""Elara Firestore storage (RFP modules B, E, F, G).

Collections (top-level, household_id field on every document):
  elara_households, elara_members (doc id = uid), elara_invitations,
  elara_family_memories, elara_reminders, elara_notification_prefs (doc id = uid)

Every helper accepts an injectable firestore_client for hermetic tests, per
backend house rules. No client is constructed at import time.
"""

from __future__ import annotations

import uuid
from typing import Any, Optional

from database._client import get_firestore_client
from models.elara import (
    FamilyMemory,
    Household,
    Invitation,
    MemberProfile,
    NotificationPreferences,
    Reminder,
)

HOUSEHOLDS = 'elara_households'
MEMBERS = 'elara_members'
INVITATIONS = 'elara_invitations'
MEMORIES = 'elara_family_memories'
REMINDERS = 'elara_reminders'
PREFS = 'elara_notification_prefs'


def _client(firestore_client: Any = None) -> Any:
    return firestore_client if firestore_client is not None else get_firestore_client()


def _dump(model: Any) -> dict:
    return model.model_dump(mode='json')


def create_household(household: Household, admin: MemberProfile, *, firestore_client: Any = None) -> Household:
    client = _client(firestore_client)
    client.collection(HOUSEHOLDS).document(household.id).set(_dump(household))
    client.collection(MEMBERS).document(admin.uid).set(_dump(admin))
    return household


def get_household(household_id: str, *, firestore_client: Any = None) -> Optional[Household]:
    snap = _client(firestore_client).collection(HOUSEHOLDS).document(household_id).get()
    return Household(**snap.to_dict()) if snap.exists else None


def get_member(uid: str, *, firestore_client: Any = None) -> Optional[MemberProfile]:
    snap = _client(firestore_client).collection(MEMBERS).document(uid).get()
    return MemberProfile(**snap.to_dict()) if snap.exists else None


def list_members(household_id: str, *, firestore_client: Any = None) -> list[MemberProfile]:
    query = _client(firestore_client).collection(MEMBERS).where('household_id', '==', household_id)
    return [MemberProfile(**doc.to_dict()) for doc in query.stream()]


def upsert_member(member: MemberProfile, *, firestore_client: Any = None) -> MemberProfile:
    _client(firestore_client).collection(MEMBERS).document(member.uid).set(_dump(member))
    return member


def remove_member(uid: str, *, firestore_client: Any = None) -> None:
    _client(firestore_client).collection(MEMBERS).document(uid).delete()


def create_invitation(invitation: Invitation, *, firestore_client: Any = None) -> Invitation:
    _client(firestore_client).collection(INVITATIONS).document(invitation.id).set(_dump(invitation))
    return invitation


def get_invitation(invitation_id: str, *, firestore_client: Any = None) -> Optional[Invitation]:
    snap = _client(firestore_client).collection(INVITATIONS).document(invitation_id).get()
    return Invitation(**snap.to_dict()) if snap.exists else None


def update_invitation(invitation: Invitation, *, firestore_client: Any = None) -> Invitation:
    _client(firestore_client).collection(INVITATIONS).document(invitation.id).set(_dump(invitation))
    return invitation


def create_memory(memory: FamilyMemory, *, firestore_client: Any = None) -> FamilyMemory:
    _client(firestore_client).collection(MEMORIES).document(memory.id).set(_dump(memory))
    return memory


def list_memories(household_id: str, *, firestore_client: Any = None) -> list[FamilyMemory]:
    query = _client(firestore_client).collection(MEMORIES).where('household_id', '==', household_id)
    return [FamilyMemory(**doc.to_dict()) for doc in query.stream()]


def delete_memory(memory_id: str, *, firestore_client: Any = None) -> None:
    _client(firestore_client).collection(MEMORIES).document(memory_id).delete()


def create_reminder(reminder: Reminder, *, firestore_client: Any = None) -> Reminder:
    _client(firestore_client).collection(REMINDERS).document(reminder.id).set(_dump(reminder))
    return reminder


def get_reminder(reminder_id: str, *, firestore_client: Any = None) -> Optional[Reminder]:
    snap = _client(firestore_client).collection(REMINDERS).document(reminder_id).get()
    return Reminder(**snap.to_dict()) if snap.exists else None


def list_reminders(household_id: str, *, firestore_client: Any = None) -> list[Reminder]:
    query = _client(firestore_client).collection(REMINDERS).where('household_id', '==', household_id)
    return [Reminder(**doc.to_dict()) for doc in query.stream()]


def update_reminder(reminder: Reminder, *, firestore_client: Any = None) -> Reminder:
    _client(firestore_client).collection(REMINDERS).document(reminder.id).set(_dump(reminder))
    return reminder


def get_preferences(uid: str, *, firestore_client: Any = None) -> Optional[NotificationPreferences]:
    snap = _client(firestore_client).collection(PREFS).document(uid).get()
    return NotificationPreferences(**snap.to_dict()) if snap.exists else None


def upsert_preferences(prefs: NotificationPreferences, *, firestore_client: Any = None) -> NotificationPreferences:
    _client(firestore_client).collection(PREFS).document(prefs.uid).set(_dump(prefs))
    return prefs


def new_id() -> str:
    return uuid.uuid4().hex


def export_member_data(uid: str, *, firestore_client: Any = None) -> dict:
    """Elara-scoped data export for one member (RFP module I).

    Full account export/deletion already exist in Omi (routers/users.py,
    routers/account_deletion.py); this covers the Elara family layer.
    """
    member = get_member(uid, firestore_client=firestore_client)
    if member is None:
        return {'member': None, 'personal_memories': [], 'reminders': [], 'preferences': None}
    memories = [m for m in list_memories(member.household_id, firestore_client=firestore_client) if m.owner_uid == uid]
    reminders = [r for r in list_reminders(member.household_id, firestore_client=firestore_client) if r.owner_uid == uid]
    prefs = get_preferences(uid, firestore_client=firestore_client)
    return {
        'member': _dump(member),
        'personal_memories': [_dump(m) for m in memories],
        'reminders': [_dump(r) for r in reminders],
        'preferences': _dump(prefs) if prefs else None,
    }


def delete_member_data(uid: str, *, firestore_client: Any = None) -> dict:
    """Delete a member's Elara personal data; shared memories stay with family."""
    client = _client(firestore_client)
    member = get_member(uid, firestore_client=client)
    deleted = {'memories': 0, 'reminders': 0}
    if member is not None:
        for memory in list_memories(member.household_id, firestore_client=client):
            if memory.owner_uid == uid and memory.scope.value == 'personal':
                delete_memory(memory.id, firestore_client=client)
                deleted['memories'] += 1
        for reminder in list_reminders(member.household_id, firestore_client=client):
            if reminder.owner_uid == uid and reminder.scope.value == 'personal':
                client.collection(REMINDERS).document(reminder.id).delete()
                deleted['reminders'] += 1
    client.collection(PREFS).document(uid).delete()
    remove_member(uid, firestore_client=client)
    return deleted
