// Local-only Firebase options for the emulator harness.
// These values are intentionally non-secret placeholders. They keep the
// client project identity aligned with elara-app-5c1cb while Auth is routed to
// the local emulator by main.dart.
// ignore_for_file: type=lint
import 'package:firebase_core/firebase_core.dart' show FirebaseOptions;
import 'package:flutter/foundation.dart' show defaultTargetPlatform, kIsWeb, TargetPlatform;

class DefaultFirebaseOptions {
  static FirebaseOptions get currentPlatform {
    if (kIsWeb) return web;
    switch (defaultTargetPlatform) {
      case TargetPlatform.android:
        return android;
      case TargetPlatform.iOS:
        return ios;
      case TargetPlatform.macOS:
        return macos;
      case TargetPlatform.windows:
      case TargetPlatform.linux:
      case TargetPlatform.fuchsia:
        throw UnsupportedError('Local Firebase options are not configured for this platform.');
    }
  }

  static const android = FirebaseOptions(
    apiKey: 'AIzaSyBdjzEjk9FpGbFUsbzL60kbZhgj1zBYjRI',
    appId: '1:163519236777:android:a4ca939fa0a72dacfd37b8',
    messagingSenderId: '163519236777',
    projectId: 'elara-app-5c1cb',
    storageBucket: 'elara-app-5c1cb.firebasestorage.app',
  );

  static const ios = FirebaseOptions(
    apiKey: 'AIzaSyBdjzEjk9FpGbFUsbzL60kbZhgj1zBYjRI',
    appId: '1:163519236777:ios:1635192367770000',
    messagingSenderId: '163519236777',
    projectId: 'elara-app-5c1cb',
    storageBucket: 'elara-app-5c1cb.firebasestorage.app',
    iosBundleId: 'com.friend-app-with-wearable.ios12.development',
  );

  static const macos = FirebaseOptions(
    apiKey: 'AIzaSyBdjzEjk9FpGbFUsbzL60kbZhgj1zBYjRI',
    appId: '1:163519236777:ios:1635192367770000',
    messagingSenderId: '163519236777',
    projectId: 'elara-app-5c1cb',
    storageBucket: 'elara-app-5c1cb.firebasestorage.app',
    iosBundleId: 'com.friend-app-with-wearable.ios12.development',
  );

  static const web = FirebaseOptions(
    apiKey: 'AIzaSyBdjzEjk9FpGbFUsbzL60kbZhgj1zBYjRI',
    appId: '1:163519236777:web:1635192367770000',
    messagingSenderId: '163519236777',
    projectId: 'elara-app-5c1cb',
    authDomain: 'elara-app-5c1cb.firebaseapp.com',
    storageBucket: 'elara-app-5c1cb.firebasestorage.app',
  );
}
