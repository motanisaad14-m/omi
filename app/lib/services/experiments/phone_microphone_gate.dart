// AI Listener (phone-first fork): the phone microphone is the primary capture
// device, so upstream's remote kill switch (`mobile-phone-mic-disabled`) must
// never disable or stop a recording in this fork. The API is kept so callers
// in capture_controller/capture_microphone are unchanged; the gate is always
// open. Recording still requires explicit user action and OS microphone
// permission, with the platform recording indicators.
class PhoneMicrophoneGate {
  static const killSwitchFlag = 'mobile-phone-mic-disabled';

  static bool get cachedDisabled => false;

  static Future<bool?> refresh() async => false;
}
