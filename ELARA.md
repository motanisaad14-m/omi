# Elara — AI Family Companion (on the AI Listener / Omi fork)

Prince approved building the Elara RFP concept into this app and keeping the
name **Elara**. App display name is now Elara (Android `app_name`, iOS
`BUNDLE_DISPLAY_NAME`); bundle IDs are unchanged until own store accounts exist.

## Honest module status (RFP A–I)

| Module | Status | Where |
|---|---|---|
| A Registration/auth | Existing Omi Firebase auth reused (email/mobile providers depend on own Firebase project config) | `routers/auth.py`, app onboarding |
| B Family management | **New, tested**: household, members (admin/member/child/elderly/guest), invitations, child parental controls, elderly large-text flag | `routers/elara.py`, `models/elara.py`, `database/elara.py` |
| C AI conversation | Existing Omi chat + Groq LLM profile (`MODEL_QOS=groq`); interruption/barge-in not verified on device | `routers/chat.py`, `utils/llm/` |
| D Voice intelligence | Groq Whisper batch STT (auto language, Hinglish, 99 languages); existing speaker enrolment/voiceprints (`routers/speech_profile.py`, `people.py`); **new** confidence contract `/v1/elara/speaker/identify` — voice is never auth for sensitive ops; TTS exists `/v2/tts/synthesize` (Gemini/ElevenLabs keys needed, Groq has no TTS here) | `utils/stt/pre_recorded.py`, `routers/tts.py` |
| E Family memory | **New, tested**: personal vs shared scope, guest restriction, child shared-write approval, categories (birthday/anniversary/shopping/appointment…) | `/v1/elara/memories` |
| F Reminders | **New, tested**: create/list/complete, daily/weekly/monthly recurrence, timezone, personal/shared. Voice-created reminders flow through existing action-item extraction, then this API | `/v1/elara/reminders` |
| G Proactive | **New**: daily-summary endpoint, quiet hours, notification preferences. Push sending exists (`routers/notifications.py`, FCM/APNs); scheduler→push wiring is deployment work, not yet done | `/v1/elara/daily-summary`, `/v1/elara/preferences` |
| H Mobile dashboard | Partial: existing Home/Tasks/chat/memories UI + phone-mic record; dedicated Family/Reminder dashboards not built yet | `app/lib/` |
| I Security/admin | Existing account deletion `DELETE /v1/users/delete-account`, export `GET /v1/users/export`, memory deletion; **new** Elara export `GET /v1/elara/export` + delete `DELETE /v1/elara/me`; role checks enforced in Elara router. Admin dashboard UI not built | `routers/account_deletion.py`, `routers/users.py` |

## Languages

English, Hindi, Marathi, Gujarati, Urdu (+ Roman Urdu as display-layer
evaluation) — `GET /v1/elara/languages`. Groq Whisper auto-detects language
(no forced hint), which is what makes Hinglish/code-mixing work. Native-speaker
quality evaluation per language is still required before claiming quality.

## What is NOT done (no fake claims)

- Backend hosting: phone cannot use any of this until backend is hosted and
  the app is rebuilt pointing at it (`OMI_API_BASE_URL`), with env
  `GROQ_API_KEY`, `MODEL_QOS=groq`, `STT_PRERECORDED_MODEL=groq-whisper`,
  `MEMORY_ENABLED=on`. Keys never go in the app.
- Live streaming captions via Groq (no websocket API): record → upload →
  batch transcription. Live needs Modulate/Soniox or on-device STT.
- Family dashboard UI in Flutter, proactive push scheduler, TTS provider key,
  speaker-ID wiring from diarizer candidates into `/v1/elara/speaker/identify`,
  embeddings provider for memory vector search (Groq serves none).
- Firestore indexes for `elara_*` household_id queries must be deployed with
  the own Firebase project.

## Tests

`backend/tests/unit/test_elara.py` — 8 passed (permissions, guest/child rules,
speaker confidence, recurrence, quiet hours, storage/export/delete with fake
Firestore, daily-summary permission filtering).
