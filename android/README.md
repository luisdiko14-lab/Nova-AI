# NOVA Android native app

NOVA Android is a native Java Android application. It does not embed a WebView or open the NOVA website.

- Application ID: `com.luisapps.nova`
- Minimum SDK: 23 (Android 6.0)
- Compile/target SDK: 35
- Java: 17
- Gradle: 8.9

## Included

- Native dark NOVA dashboard.
- Movable, closable floating terminal overlay (requires Android's Display over other apps approval).
- Notification channels for **Errors**, **Debugging**, and **Message Done**.
- Network connectivity status (connection type/state only; it does not inspect other apps' traffic).
- Model ZIP import using Android's document picker, local app-private storage, and archive format detection for GGUF, SafeTensors, PyTorch, and ONNX.
- Optional bundled model ZIP copied into app-private storage on first launch.

## Model runtime status

The app can import and identify common model archive formats. **The on-device inference engine is not included yet**, so imported weights cannot currently generate responses locally. GGUF is the first planned runtime integration. The floating terminal is a NOVA command/diagnostics console, not an unrestricted Android/Linux shell.

A ZIP supplied to the APK workflow is bundled as an APK asset (maximum 1.5 GB). For large model packages, publish the ZIP as a separate GitHub Release asset and import it from the app instead; bundling large weights increases APK size substantially.

## Permissions

- Internet and network state.
- Notifications (Android 13+ runtime approval).
- Display over other apps (user must enable it in Android settings).
- Request package installs (only relevant to a future APK-based runtime installer; Android requires explicit user confirmation).

Model ZIP import uses Android's system file picker and does not request broad storage access. ZIP packages are not Android apps, so the unknown-apps permission is not needed to import them.

## Build and publish

Run **Build and Release NOVA Android App** from GitHub Actions. Optionally supply a direct HTTPS `model_zip_url`; the workflow downloads and validates the ZIP, bundles it into the APK, builds the app, uploads an Actions artifact, and publishes `NOVA-AI.apk` plus its SHA-256 checksum as a GitHub Release.

The workflow is `.github/workflows/build-android-apk.yml`.
