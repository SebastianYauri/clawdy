# Clawdy for Android

The phone half of Clawdy's watch notices. You scan the QR code in **Clawdy → Settings →
Connect your watch…**. From then on the app turns each notice from your PC (Claude finished,
Claude needs you, a limit is close) into a phone notification. Your watch app (Mi Fitness,
Zepp, Gadgetbridge…) mirrors it, and the watch buzzes.

- **Linking:** the QR is `clawdy://link?server=<ntfy server>&topic=<private topic>`. If the camera
  can't open it, the app also takes the topic typed by hand. Once linked, the app posts a short
  hidden hello (tag `clawdy-linked`), and the PC's window turns into "✓ Phone connected".
- **Receiving:** a foreground service keeps one streaming connection open to
  `<server>/<topic>/json`. It resumes from the last message after a drop and starts again after
  a reboot. Android requires a small "Clawdy is listening" notification while the service runs;
  its channel is set to minimum importance.
- **No dependencies:** plain Java and the Android SDK, no AndroidX. The UI is built in code.

## Build

GitHub Actions builds it (`.github/workflows/build.yml`, job *Android companion*). Each run
uploads `Clawdy-android.apk` as an artifact, and each release attaches it. To build it locally
you need Android Studio, or the Android SDK plus Gradle 8.9+ and JDK 17:

```sh
gradle -p android assembleDebug
```

The APK is signed with a debug key, which is fine for installing it by hand. For the Play Store,
or to update without uninstalling, sign it with a fixed release key.
