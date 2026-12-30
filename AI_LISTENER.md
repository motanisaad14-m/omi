# AI Listener — phone-first fork of Omi

Fork of BasedHardware/Omi (MIT, see `LICENSE`) turning the phone into the
primary listening device. A pendant/wearable is optional, never required.
Upstream branding, bundle IDs and Firebase projects are **not** part of this
fork's identity and must be replaced before any distribution.

Base commit: `c13b0daf`. Branch: `ai-listener/phone-first`.
Audit + plan: see the project notes (`audit-flutter.md`, `audit-backend.md`,
`audit-repo.md`, Phase 1 report) kept outside this repo.

## Fork changes so far (Phase 2, slice 1 — 2026-12-27)

1. `app/android/app/src/main/AndroidManifest.xml` — Bluetooth LE
   `android:required="false"`: phones without BLE are no longer excluded;
   the phone microphone is the primary capture device.
2. `app/lib/services/experiments/phone_microphone_gate.dart` — upstream's
   remote kill switch (`mobile-phone-mic-disabled`) can no longer disable or
   stop phone-mic recording. Gate API unchanged for callers. Recording still
   requires explicit user action + OS microphone permission + platform
   recording indicators (Android foreground-service notification).
3. `app/lib/services/retention_tuning.dart` — `onboarding_connect_first`
   pinned to 0 (`max: 0`), so no server payload can put a phone-only user
   into the device-gate onboarding waiting room.

**Verification status:** static inspection + XML well-formedness only.
Flutter/Dart are not installed in the current dev environment, so
`flutter analyze`/`bash test.sh` have **not** been run yet. Tests that
exercise the old gates (`app/test/unit/retention_tuning_test.dart`,
`app/test/widgets/device_gate*_test.dart`,
`app/test/services/capture/microphone_custody_test.dart`, onboarding order
tests) must be updated and run in Phase 3 once the toolchain exists.
Nothing here is claimed device-verified.

## Fork changes (Phase 2, slice 2 — 2026-12-27)

4. First recording without a pendant. Both onboarding flows
   (`variants/pocket/pocket_onboarding_flow.dart`,
   `device_gate/device_gate_flow.dart`) no longer bypass the first-memory
   step when no Omi is connected (stale SCA-4440 logic): `_canTeach` is
   always true. `TeachVoiceView` lost its needs-device phase/connect prompt
   and only waits for a pendant that is actually connected
   (`expectDevice: deviceConnected`); copy switches to the existing
   phone variants (`firstMemoryFreeTalkPhone`, `firstMemoryListeningPhone`).
   `PipelineActivationCapture.start()` now starts the phone microphone via
   the existing explicit Start (`CaptureProvider.startPhoneMic`, SCA-6403)
   when no pendant is streaming, maps a denied microphone to the page's
   Allow ask (`ActivationStart.needsMicrophone`), and stops the phone it
   started on Finish (`finishCaptureWithOutcome`, the one phone Finish) and
   on Skip/Back/dispose (`stopPhoneMic`). Pendant streaming is unchanged.
   Known gap: no phone PCM tap exists, so the voice-profile sample is not
   collected from the phone mic yet (Continue unlocks via heard words) and
   the level meter stays flat on the phone path.
5. Phone mic as primary Home action. New `HomePhoneMicRecordButton`
   (key `home_phone_mic_record`) in the Home header, visible in every
   pendant state: tap starts the phone mic when capture custody allows,
   opens the Listening page while any recording is live (a pendant's
   recording cannot be joined by the phone), and otherwise says so. The
   device-pill sheet entry remains as before.
6. Capture gates audit: no paywall/usage/free-minutes check blocks
   *starting* a phone recording — `canStartPhoneMic` is custody, call,
   Transcribe Later (batch), auth, microphone availability and the (now
   open) kill switch only; freemium/credits handling is mid-session
   (on-device STT switch, prompts), not a start gate, and was left alone.
   The one tuning gate that could block the first recording,
   `onboarding_skip: ['first_memory']`, is pinned out:
   `first_memory` is no longer a listable skip id in
   `retention_tuning.dart`.

Tests added/updated (all hermetic, **unrun** — no Flutter toolchain yet):
new `app/test/unit/activation_capture_phone_test.dart` (phone start,
custody refusal, denied-then-retry, Skip stops, Finish sends phone
Finish); Home record-button tests in `home_phone_mic_test.dart`; phone
copy test in `teach_voice_view_test.dart`; updated
`retention_tuning_test.dart` (skip list, connect-first pin),
`onboarding_step_order_test.dart`, `onboarding_signup_order_parity_test.dart`
and the no-Omi group of `onboarding_trial_paywall_after_connect_test.dart`.
Other tests in that last file still expect the survey right after skipping
pairing and will need the same treatment when the suite first runs.

**Verification status:** code-written only. Flutter/Dart are not installed,
so nothing here is analyzed, formatted by `dart format`, tested or built,
and nothing is device-verified. Reviewer hot spots:
`activation_capture.dart` start/finish/cancel phone branches (incl. the
notes-wait when the live conversation is already listed), the Home header
layout with the extra button on narrow screens, and onboarding Back paths
around the now-always-shown first-memory step.

## Phase 3 verification (2026-12-27)

Toolchain (outside the repo, `~/workspace/ai-listener/toolchain/env.sh`):
Flutter 3.44.5/Dart 3.12.2, Temurin JDK 21, Android SDK 36/NDK
28.2.13676358, uv + Python 3.11.18, firebase-tools 16.0.1 (repo pins
15.22.0, installed locally in `node_modules/` for the harness).

App setup: `bash setup.sh android` ends in `flutter run` (no device here),
so its exact dev steps were run instead — `prepare_mobile_build_env dev`,
`setup_keystore_android`, `setup_firebase` (prebuilt local configs, no prod
credentials), `flutter pub get`, `dart run build_runner build` — with
`.dev.env` then set to loopback (`http://127.0.0.1:8000/`) so the hermetic
test check passes; the Android-emulator host `10.0.2.2` is passed as a
dart-define for APK builds, as `setup.sh` does.

- **Analyzed:** full `flutter analyze`: 0 errors, 3 warnings, 68 info.
  One warning was slice-caused (fixed); the other two are pre-existing in
  generated `lib/utils/manifest/manifest.g.dart`. Changed files re-analyze
  clean. Slice files are `dart format`-clean (page width 120).
- **Tests passed (hermetic, 363 total):** retention tuning 38, activation
  phone capture 5, device-gate standing 10, device gate 30, device-gate
  render 33, microphone custody 16, onboarding step order 29, sign-up order
  parity 10, home phone mic 97, teach voice 24, trial paywall after
  Connect 71. Tests asserting upstream gating were updated to phone-first
  behavior (Not Now for everyone at Connect; the waiting room is now only
  reached from a wait saved by an earlier build; the first recording comes
  before the survey). The full `bash test.sh` suite has **not** been run.
- **Bugs found by running the tests, fixed in `cca14a9b`:**
  `capture_controller.dart` still refused offline phone-mic starts when a
  legacy `mobile-phone-mic-disabled=true` was persisted (slice 1 missed
  that check); `_phoneEnabled` is now always true and the periodic refresh
  only clears the legacy value. Backing into Connect from the first
  recording now stays there instead of auto-advancing on a connected Omi
  (including after a relaunch).
- **Backend verified locally (offline):** `make dev-init` created
  `backend/.env.local-dev` and the Python 3.11 venv, but its
  `pip install -r backend/requirements.txt` failed on this box (truncated
  wheel download, then a `grpclib` sdist build failure); the same
  requirements were installed with
  `uv pip install --python backend/.venv/bin/python -r backend/requirements.txt`
  (3m51s, `pip check` clean), after which `make dev-init` passes its
  dependency step and only fails installing git hooks because this
  environment sets `core.hooksPath=/dev/null`. `import main` succeeds
  (with a local dummy `ENCRYPTION_SECRET`). Unit subset
  `bash test.sh tests/unit/test_cloud_live_stt_mode.py tests/unit/test_conversation_analytics.py`:
  **29 passed**. `redis-server` 8.12.2 (built from source) and
  `typesense-server` 27.1 (the harness pin) were installed into the
  toolchain `bin/`; the pinned firebase-tools and its Firestore emulator
  jar + Emulator UI were pre-downloaded because harness child processes do
  not inherit this box's egress-proxy env. Then
  `PROVIDER_MODE=offline OMI_TYPESENSE_RUNTIME=native make dev-up` brought
  the whole stack up healthy — Firestore emulator, Auth emulator, Redis,
  Typesense, fake LLM, local Stripe, task queue, LLM gateway, backend
  (`http://127.0.0.1:8000/`, HTTP 200) and desktop backend — and seeded
  the `happy_path` scenario. It was then stopped with `make dev-down` to
  free memory; restart with the same `dev-up` command after sourcing the
  toolchain env.
- **APK not built — environment blocker, not code.** Java IPv4 TCP is
  intercepted on this box: the Gradle wrapper download dies in proxy
  tunneling (`NoSuchElementException` in `HttpURLConnection.doTunneling`),
  and with the Gradle 8.14.2 distribution fetched via curl instead, the
  Gradle client cannot talk to its daemon on `127.0.0.1`
  (`Could not receive a message from the daemon`; a minimal Java socket
  test to `127.0.0.1` reads an intercept byte instead of the peer's data,
  while IPv6 loopback works and Gradle binds IPv4). Heap was capped
  (1536M, 2 workers, Kotlin daemon 512M) for the attempt; temporary build
  file edits were reverted. **To unblock:** allow direct network protocols
  for this environment (Muse settings → Permissions → Direct network
  protocols → `other_tcp`: Deny → Ask), then run
  `flutter build apk --flavor dev --debug --dart-define=OMI_APP_PROFILE=local_dev --dart-define=OMI_API_BASE_URL=http://10.0.2.2:8000/ --dart-define=OMI_FIREBASE_AUTH_EMULATOR_HOST=10.0.2.2`
  from `app/` after sourcing the toolchain env. For a physical phone,
  replace `10.0.2.2` with the dev machine's LAN address (and start the
  harness with the matching `OMI_DEV_HOST`).
- **Not device-tested.** Nothing here has run on a physical phone or
  emulator; microphone permission, foreground-service indicator, Hindi
  transcription and end-to-end recording remain unverified on hardware.

## Next

- Unblock Java TCP (above), build the dev APK, sideload to a physical
  phone against the offline harness; verify mic permission + indicator +
  first recording end to end.
- Phase 4: real STT with Hindi (Modulate/Soniox) + LLM key; Hinglish eval.
- Replace upstream branding, bundle IDs and Firebase projects before any
  distribution.

## Groq route (2026-12-30)

One Groq key powers both intelligence surfaces in a self-hosted backend.
The key lives **server-side only** (`GROQ_API_KEY` in the backend env) —
never in the Flutter app, never committed.

```bash
GROQ_API_KEY=...                 # from console.groq.com
MODEL_QOS=groq                   # every LLM feature -> Groq
GROQ_LLM_MODEL=openai/gpt-oss-120b   # optional override (default shown)
STT_PRERECORDED_MODEL=groq-whisper   # batch STT -> whisper-large-v3-turbo
MEMORY_ENABLED=on                # summaries/memories need this on
```

- **LLM:** `groq` added to `OPENAI_COMPATIBLE_PROVIDERS`
  (`backend/utils/llm/providers.py`, base `https://api.groq.com/openai/v1`)
  and a `groq` Model-QoS profile (`backend/utils/llm/model_config.py`)
  routing all features to Groq; `get_llm` bypasses the Omi gateway for Groq
  (the gateway has no Groq lane). Default model verified against Groq
  `/models` on 2026-12-30: `llama-3.3-70b-versatile` was **not** offered on
  this account; `openai/gpt-oss-120b` is the strongest chat model listed.
  `web_search` stays Perplexity-only.
- **STT (batch):** Groq Whisper (`whisper-large-v3-turbo`, or
  `whisper-large-v3`) added as a pre-recorded provider
  (`config/stt_provider_policy.py`, `config/prerecorded_stt.py`,
  `utils/stt/pre_recorded.py`), selectable via
  `STT_PRERECORDED_MODEL=groq-whisper`. Hindi works; word timestamps are
  returned. Whisper does **not diarize** — words arrive as `SPEAKER_00`
  until speaker assignment/rename.
- **Live streaming STT is NOT Groq.** Groq has no websocket STT API, so the
  Groq route is recording -> upload -> batch transcription
  (Transcribe-Later / sync path). Live captions still need
  Modulate/Soniox or on-device STT. This is not faked.
- **Embeddings are not Groq** (Groq serves none): memory vector search still
  needs the existing OpenAI/Gemini embedding route or a future local model.
- **Verified live 2026-12-30** with the owner's key (env only, not stored):
  Hindi LLM prompt answered in Hindi via `get_llm('conv_structure')`;
  a 6.4s Hindi TTS sample transcribed by `prerecorded_from_bytes` to
  "नमस्ते, मेरा नाम प्रिंस है और मुझे कल सुबह दस बजे मीटिंग में जाना है."
  with word timestamps, language `hi`. Unit tests:
  `backend/tests/unit/test_groq_ai_listener.py` (5 passed) plus
  prerecorded/policy suites (38 passed).
- **To use it:** host this backend somewhere the phone can reach (own
  Firebase project + the env above), then build the app pointing at that
  backend (`OMI_API_BASE_URL`). The key alone does not make the installed
  APK intelligent — the app talks to a backend, not to Groq directly.
- **Languages (20+):** Whisper large-v3 supports ~99 languages with
  automatic detection — the Groq route sends **no forced language hint**
  by default (pin one only via `GROQ_WHISPER_LANGUAGE=<iso>`), which is
  what makes **Hinglish / code-switched Hindi+English** work: Whisper
  detects the mix itself. Verified live 2026-12-30 on a Hinglish sample
  ("Bhai kal meeting hai, please report ready rakhna aur client ko call
  kar lena") -> "भाई कल मीटिंग है, फ्लीज रिपोर्ट रेडी रखना और क्लाइंट को
  कॉल कर लेना." (language `hi`). Main supported languages include Indian:
  Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam,
  Punjabi, Urdu, Odia, Assamese, Nepali, Sanskrit; and world: English,
  Spanish, French, German, Italian, Portuguese, Russian, Arabic, Chinese,
  Japanese, Korean, Turkish, Dutch, Polish, Indonesian, Vietnamese, Thai,
  Persian, Hebrew, Ukrainian, Swedish, Norwegian, Danish, Finnish, Greek,
  Czech, Romanian, Hungarian, Swahili, Filipino — well over 20, one key.
  Quality varies by language; Hindi/Hinglish/English are the tested path.
- **Summary language:** existing summary prompts already instruct
  "Use the same language {language_code} for your response"
  (`backend/utils/llm/conversation_processing.py`), so a Hindi/Hinglish
  conversation (detected `hi`) gets its summary in Hindi/Hinglish style
  rather than English. No prompt change was made (one prompt is
  byte-identical-tested upstream).
