// AI Listener (phone-first fork): the first-recording capture starts the phone microphone when
// no pendant is streaming, maps a denied microphone to the page's Allow ask, and stops the phone
// it started on Finish and on Skip. Hermetic: fakes only, no device, no network.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:omi/backend/preferences.dart';
import 'package:omi/backend/schema/conversation.dart';
import 'package:omi/backend/schema/transcript_segment.dart';
import 'package:omi/pages/voice_profile/activation_capture.dart';
import 'package:omi/providers/capture_provider.dart';
import 'package:omi/providers/conversation_provider.dart';
import 'package:omi/providers/home_provider.dart';
import 'package:omi/services/audio_sources/microphone_access.dart';
import 'package:omi/services/capture/finish_outcome.dart';
import 'package:omi/services/capture/empty_recording_notice.dart';
import 'package:omi/services/live_preview/live_preview_controller.dart';
import 'package:omi/utils/enums.dart';

/// Only what [PipelineActivationCapture] reads on the phone path; anything else throws.
class _Capture extends ChangeNotifier implements CaptureProvider {
  bool canStart = true;
  Object? startError;
  int starts = 0;
  int stops = 0;
  int finishes = 0;
  int suspends = 0;

  @override
  RecordingState recordingState = RecordingState.stop;
  @override
  String? liveCaptureSource;
  @override
  bool get isCallActive => false;
  @override
  bool get pendantPausedForCall => false;
  @override
  bool get isPaused => false;
  @override
  List<TranscriptSegment> segments = [];
  @override
  List<ConversationPhoto> photos = [];
  @override
  DateTime? liveTranscriptStartedAt;
  @override
  bool suppressShortCaptureNotice = false;
  @override
  LivePreviewController? get livePreview => null;
  bool get capturingForLiveWords => liveCaptureSource != null;
  @override
  set deviceAudioTap(void Function(List<int> packet)? tap) {}

  @override
  Future<void> suspendBatchModeForOnboarding() async => suspends++;
  @override
  Future<void> restoreBatchModeAfterOnboarding() async {}

  @override
  bool get canStartPhoneMic => canStart;
  @override
  Future<void> startPhoneMic() async {
    starts++;
    if (startError != null) throw startError!;
    liveCaptureSource = 'phone';
    recordingState = RecordingState.record;
    notifyListeners();
  }

  @override
  Future<void> stopPhoneMic() async {
    stops++;
    liveCaptureSource = null;
    recordingState = RecordingState.stop;
    notifyListeners();
  }

  @override
  Future<InProgressProcessOutcome> finishCaptureWithOutcome({String? liveConversationId}) async {
    finishes++;
    liveCaptureSource = null;
    recordingState = RecordingState.stop;
    throw FinishMadeNoRequest();
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _Conversations extends ChangeNotifier implements ConversationProvider {
  @override
  List<ServerConversation> conversations = [];

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    await SharedPreferencesUtil.init();
  });

  PipelineActivationCapture captureFor(_Capture capture) =>
      PipelineActivationCapture.withProviders(capture, _Conversations(), HomeProvider());

  test('no pendant streaming: start listens through the phone microphone', () async {
    final capture = _Capture();
    final activation = captureFor(capture);
    expect(await activation.start(), ActivationStart.listening);
    expect(capture.starts, 1);
    expect(activation.usesDevice, isFalse);
  });

  test('custody refuses the phone: start fails without taking the microphone', () async {
    final capture = _Capture()..canStart = false;
    final activation = captureFor(capture);
    expect(await activation.start(), ActivationStart.failed);
    expect(capture.starts, 0);
  });

  test('a denied microphone asks first, then a retry can start', () async {
    final capture = _Capture()..startError = const MicrophonePermissionDenied();
    final activation = captureFor(capture);
    expect(await activation.start(), ActivationStart.needsMicrophone);
    capture.startError = null;
    expect(await activation.start(), ActivationStart.listening);
    expect(capture.starts, 2);
  });

  test('Skip stops the phone microphone this page started', () async {
    final capture = _Capture();
    final activation = captureFor(capture);
    expect(await activation.start(), ActivationStart.listening);
    await activation.cancel();
    expect(capture.stops, 1);
    expect(capture.liveCaptureSource, isNull);
  });

  test('Finish sends the phone Finish, which stops and seals the recording', () async {
    final capture = _Capture();
    final activation = captureFor(capture);
    expect(await activation.start(), ActivationStart.listening);
    final result = await activation.finish(timeout: const Duration(milliseconds: 10));
    expect(capture.finishes, 1);
    expect(capture.stops, 0, reason: 'the Finish is the stop; no separate stop follows it');
    expect(result.transcript, isEmpty);
  });
}
