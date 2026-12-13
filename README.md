# DownloadPro – Android Kivy project

A starter Android download manager built with Python + Kivy.

## Included features
- Download from permitted direct HTTP/HTTPS file URLs.
- Open a website in the device browser, then paste an allowed direct file link.
- Show active download progress and downloaded file history.
- Cancel an active download.
- Store downloads in the app's private storage directory.

## Important limitations in this first version
- Website pages are opened in the external browser. The app does not scrape websites or bypass logins, DRM, paywalls, or platform restrictions.
- Pause/resume, background downloads, Android notification controls, and exporting files to the public Downloads folder are not included yet.
- Downloads are app-private; uninstalling the app removes its private files.
- Test with files you own or are authorized to download.

## Build locally
Install Buildozer and Android build dependencies, then run:

```bash
buildozer android debug
```

The APK is generated in `bin/`.

## Build with GitHub Actions
1. Create a GitHub repository.
2. Upload all project files, including the hidden `.github` folder.
3. Push to the `main` branch, or open Actions and run **Build DownloadPro Android APK**.
4. Download the `DownloadPro-debug-apk` artifact from the completed workflow.

## Before Google Play release
The GitHub workflow creates a **debug APK for testing**, not a Play Store release.
A release AAB must be built and signed with your own private upload keystore. Keep the keystore and passwords private; never commit them to GitHub.
Check the current Google Play target API and app signing requirements before release.

## Package identity
Current application ID: `com.downloadpro.downloadpro`
Choose a final unique ID before publishing. Changing it later creates a different Play Store app.
