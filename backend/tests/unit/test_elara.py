"""Elara family layer: permissions, reminders, quiet hours, storage, export."""

import os
from datetime import datetime, timedelta, timezone

os.environ.setdefault('ENCRYPTION_SECRET', 'test-secret-for-unit-tests-only-32chars!!')

from database import elara as db
from models.elara import (
    ELARA_LANGUAGES,
    FamilyMemory,
    Household,
    MemberProfile,
    MemberRole,
    MemoryScope,
    NotificationPreferences,
    Recurrence,
    Reminder,
)
from utils import elara_permissions as perm


class _Snap:
    def __init__(self, data):
        self._data = data
        self.exists = data is not None

    def to_dict(self):
        return dict(self._data)


class _Doc:
    def __init__(self, store, doc_id):
        self.store, self.doc_id = store, doc_id

    def set(self, data):
        self.store[self.doc_id] = dict(data)

    def get(self):
        return _Snap(self.store.get(self.doc_id))

    def delete(self):
        self.store.pop(self.doc_id, None)


class _Query:
    def __init__(self, store, field, value):
        self.store, self.field, self.value = store, field, value

    def stream(self):
        return [_Snap(d) for d in self.store.values() if d.get(self.field) == self.value]


class _Collection:
    def __init__(self, store):
        self.store = store

    def document(self, doc_id):
        return _Doc(self.store, doc_id)

    def where(self, field, op, value):
        assert op == '=='
        return _Query(self.store, field, value)


class FakeFirestore:
    def __init__(self):
        self.data = {}

    def collection(self, name):
        return _Collection(self.data.setdefault(name, {}))


def _member(uid='u1', role=MemberRole.MEMBER, household='h1', **kw):
    return MemberProfile(uid=uid, household_id=household, role=role, **kw)


def _memory(owner='u1', scope=MemoryScope.PERSONAL, approved=True, household='h1'):
    return FamilyMemory(
        id='m1', household_id=household, owner_uid=owner, content='x', scope=scope, approved=approved
    )


def test_languages_cover_rfp():
    for code in ('en', 'hi', 'mr', 'gu', 'ur', 'ur-roman'):
        assert code in ELARA_LANGUAGES


def test_personal_memory_owner_only():
    mem = _memory()
    assert perm.can_access_memory(_member('u1'), mem)
    assert not perm.can_access_memory(_member('u2'), mem)
    assert not perm.can_access_memory(_member('u1', household='h2'), mem)
    assert not perm.can_access_memory(None, mem)


def test_shared_memory_members_not_guests_and_approval():
    mem = _memory(scope=MemoryScope.SHARED)
    assert perm.can_access_memory(_member('u2'), mem)
    assert not perm.can_access_memory(_member('u3', role=MemberRole.GUEST), mem)
    unapproved = _memory(scope=MemoryScope.SHARED, approved=False)
    assert not perm.can_access_memory(_member('u2'), unapproved)
    assert perm.can_access_memory(_member('u9', role=MemberRole.ADMIN), unapproved)


def test_child_shared_write_needs_approval():
    child = _member(role=MemberRole.CHILD, parental_controls=True)
    assert not perm.shared_memory_starts_approved(child)
    assert perm.shared_memory_starts_approved(_member())


def test_speaker_identification_confidence():
    assert perm.identify_speaker([]).identified is False
    low = perm.identify_speaker([('u1', 0.4)])
    assert low.member_uid is None and low.requires_confirmation
    mid = perm.identify_speaker([('u1', 0.6), ('u2', 0.9)])
    assert mid.member_uid == 'u2' and mid.identified
    unsure = perm.identify_speaker([('u1', 0.6)])
    assert unsure.member_uid == 'u1' and not unsure.identified and unsure.requires_confirmation


def test_reminder_recurrence_and_quiet_hours():
    now = datetime(2026, 12, 30, 9, 0, tzinfo=timezone.utc)
    daily = Reminder(
        id='r1', household_id='h1', owner_uid='u1', title='dawai',
        remind_at=now - timedelta(days=2), recurrence=Recurrence.DAILY,
    )
    assert perm.next_reminder_occurrence(daily, now) == now + timedelta(days=1)
    once = daily.model_copy(update={'recurrence': Recurrence.NONE})
    assert perm.next_reminder_occurrence(once, now) is None
    assert perm.in_quiet_hours(datetime(2026, 12, 30, 23, 0), '22:00', '07:00')
    assert perm.in_quiet_hours(datetime(2026, 12, 30, 6, 0), '22:00', '07:00')
    assert not perm.in_quiet_hours(datetime(2026, 12, 30, 12, 0), '22:00', '07:00')


def test_household_storage_export_delete():
    fake = FakeFirestore()
    household = Household(id='h1', name='Sharma Parivaar', created_by='u1')
    admin = _member('u1', role=MemberRole.ADMIN)
    db.create_household(household, admin, firestore_client=fake)
    db.upsert_member(_member('u2'), firestore_client=fake)
    assert db.get_household('h1', firestore_client=fake).name == 'Sharma Parivaar'
    assert {m.uid for m in db.list_members('h1', firestore_client=fake)} == {'u1', 'u2'}

    db.create_memory(_memory(owner='u2'), firestore_client=fake)
    shared = _memory(owner='u2', scope=MemoryScope.SHARED).model_copy(update={'id': 'm2'})
    db.create_memory(shared, firestore_client=fake)
    db.upsert_preferences(
        NotificationPreferences(uid='u2', household_id='h1'), firestore_client=fake
    )
    exported = db.export_member_data('u2', firestore_client=fake)
    assert exported['member']['uid'] == 'u2'
    assert len(exported['personal_memories']) == 2
    assert exported['preferences'] is not None

    deleted = db.delete_member_data('u2', firestore_client=fake)
    assert deleted['memories'] == 1  # personal only; shared stays with family
    assert db.get_member('u2', firestore_client=fake) is None
    assert [m.id for m in db.list_memories('h1', firestore_client=fake)] == ['m2']


def test_daily_summary_respects_permissions():
    now = datetime(2026, 12, 30, 9, 0, tzinfo=timezone.utc)
    me = _member('u1')
    mine = Reminder(
        id='r1', household_id='h1', owner_uid='u1', title='meeting',
        remind_at=now + timedelta(hours=2),
    )
    theirs = Reminder(
        id='r2', household_id='h1', owner_uid='u2', title='private',
        remind_at=now + timedelta(hours=3),
    )
    summary = perm.build_daily_summary(me, [mine, theirs], [], now)
    assert [r['id'] for r in summary['upcoming_reminders']] == ['r1']
