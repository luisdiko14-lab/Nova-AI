# NOVA Android client

This project builds the installable NOVA Android WebView client.

- Application ID: `com.luisapps.nova`
- Minimum SDK: 23 (Android 6.0)
- Compile/target SDK: 35
- Java: 17
- Gradle: 8.9

The client connects to the existing NOVA FastAPI web server over HTTPS. It does not bundle model weights or run inference locally. On first launch, enter the URL from a running NOVA Cloud Test session. The URL is stored locally using Android SharedPreferences.

Build locally from this directory with `gradle :app:assembleDebug`. Optionally pass `-PnovaServerUrl=https://your-server.example` to preconfigure a server URL.

The GitHub Actions workflow `Build NOVA Android APK` builds `app/build/outputs/apk/debug/app-debug.apk` and publishes it as `NOVA-AI.apk` in the `NOVA-AI-Android-APK` artifact.
