---
name: almustafa-android-release
description: Build, sign, verify, publish and test the Al-Mustafa Academy Android app (a WebView shell over almustafaacademy.com/app) on any computer. Use whenever the task touches the APK, android/, versionCode/versionName, the footer download, downloads/al-mustafa-academy.apk, release-notes.json, the home-screen widget, prayer reminders, the in-app update prompt, signing keys, or "put the new app in the footer". Also use to decide whether a change needs a new APK at all, and before touching the iPhone app in ios/.
---

# Al-Mustafa Academy Android app: release and machine guide

Written from the releases 1.0 to 1.3.4. Read `CLAUDE.md` first: its rules win over
anything below and over any default you carry (see section 9, attribution).

The app is a thin native shell. `android/app/src/main/java/ca/amabc/almustafa/MainActivity.java`
loads `https://almustafaacademy.com/app/` in a WebView, so most of what people call
"the app" is `app/app.js`, `app/app.css` and `app/index.html`, which ship by
deploying the site, not by building an APK. Package `ca.amabc.almustafa`. Debug-signed,
sideloaded from the website footer; it is not on Google Play.

## 1. Does this change need a new APK?

| Change | New APK? |
|---|---|
| Anything in `app/`, `api/`, `index.php`, content, prayer-time logic in the page, donation methods | **No.** Deploy the site; phones get it on next load. |
| `MainActivity.java`, `PrayerWidget.java`, `WidgetModel.java`, `Reminders.java`, `ReminderReceiver.java`, `AndroidManifest.xml`, anything in `res/`, permissions, `build.gradle` | **Yes** |

A new APK reaches people only when they install it. The page therefore must **feature-detect**
the bridge (`shell && typeof shell.setWidgetData === 'function'`, as `app/app.js` does) and never
assume the newest shell. The page talks to the shell as `window.AMABCApp`.

## 2. THE KEY. Read this before anything else on a new computer

Every APK so far is signed with the **owner's debug key**, `~/.android/debug.keystore`, on the
owner's original computer. Android refuses to install an update signed with a different key
("App not installed"); the only cure is for every person to uninstall first and lose their
settings.

- The signing certificate SHA-256 must be:
  `db3efaec919c9e5c3c952d7d580c056fa5ec525403926edbc3f6253208db203d`
- **A fresh computer creates its own, different debug key the first time it builds.** An APK built
  there is signed with the wrong key. It will build, install on a clean phone and look fine, and
  then fail to update every real install. So on a new computer, do not publish until
  `scripts/verify_apk.py` says the key matches (section 5).
- If it does not match: **STOP, do not copy the APK into `downloads/`, and tell the owner.** The
  owner must copy `debug.keystore` from the original computer into `~/.android/` on this one by a
  private route (USB stick, password manager). Never email it, never put it in a chat, never commit it.
- Never print the keystore, its passwords, or paste them anywhere. Never generate a "new" key to get
  past a failing check.

## 3. Setting up a computer (verified on Windows 11)

- **JDK 17+.** Android Studio bundles one (JDK 21), which is what was used:
  Windows `C:\Program Files\Android\Android Studio\jbr`, macOS
  `/Applications/Android Studio.app/Contents/jbr/Contents/Home`. Set `JAVA_HOME` to it for each command.
- **Android SDK**: `build-tools` (34, 35 and 36.0.0 were present) and `platforms;android-34`
  (`compileSdk`/`targetSdk` are 34, `minSdk` 24). Android Studio installs these.
- **`android/local.properties`** (git-ignored) needs `sdk.dir=` with **forward slashes**
  (`sdk.dir=C:/Users/<name>/AppData/Local/Android/Sdk`). Backslashes fail with a misleading error.
  It is not in git, so a fresh clone or worktree needs it created or copied in.
- **Gradle** is the wrapper in `android/` (Gradle 8.7, AGP 8.5.2). Nothing to install. The first build
  downloads dependencies; later ones take about 30 seconds.
- **Kotlin BOM pin** (`kotlin-bom:1.8.22` in `android/app/build.gradle`) is there on purpose: without it the
  build stops with "Duplicate class kotlin.*". Do not remove it.
- **Short path.** The original project folder lives in OneDrive with spaces and parentheses in its path.
  Builds were made from a clean checkout in a short path (`C:\Users\MUHAMM~1\AppData\Local\Temp\rel`).
  Build there if anything path-related misbehaves.
- **Tools that need Java from a path with spaces** (`apksigner.bat`) break. Use
  `java -jar <build-tools>/lib/apksigner.jar` or just run `scripts/verify_apk.py`, which does.
- **Git Bash vs PowerShell on Windows.** Run git in Bash. Run `gradlew.bat` in PowerShell with
  `$env:JAVA_HOME` set. Bash heredocs containing quotes and Unicode failed in this environment; write
  files with the editor tool instead. A bare `sleep` is blocked; wait for a deploy with a polling
  `until ...; do sleep 5; done` loop run as a monitor, not a sleep.

## 4. Release procedure

**Source is often already prepared.** The owner usually has the feature work, the version bump and the
release notes on `main` already, and asks only for "build 1.x.y with MY signing key and put it in the
footer". Then change **no source**. If you are the one bumping the version, change all four:

1. `android/app/build.gradle`: `versionCode` (must rise by at least 1, or phones refuse the update) and `versionName`.
2. `android/app/src/main/java/ca/amabc/almustafa/MainActivity.java`: the user-agent string `AlMustafaApp/x.y.z`
   (the page reads the installed version from it; if it lags, the app offers an update it already has).
3. `downloads/release-notes.json`: a new entry at the **top** for this version. Plain sentences for the
   congregation (what they will notice, not what changed in the code). Without it the update card offers the
   download with no notes.
4. `android/README.md`: the version-history paragraph.

Then:

1. **Work from a clean checkout of GitHub's `main`**, not the owner's working folder. Their local `main` may
   have diverged from `origin/main` (it did: ahead with rewritten duplicates, far behind). Do not merge it,
   rebase it or force-push it.
   ```bash
   git fetch origin
   git worktree add -B release-X.Y.Z <short-path> origin/main
   cp <project>/android/local.properties <short-path>/android/     # it is git-ignored
   ```
2. Read `CLAUDE.md`. Confirm `build.gradle` has the expected `versionCode`/`versionName`.
3. Build (PowerShell; macOS/Linux use `./gradlew`):
   ```powershell
   $env:JAVA_HOME="C:\Program Files\Android\Android Studio\jbr"
   cd <short-path>\android; .\gradlew.bat assembleDebug --console=plain
   ```
   Output: `android/app/build/outputs/apk/debug/app-debug.apk` (about 3.3 MB).
4. **Verify before copying** (section 5). A failed key check ends the release.
5. Copy it over `downloads/al-mustafa-academy.apk`. **Same name; change nothing else.**
6. `git add downloads/al-mustafa-academy.apk` (plus the source files if you bumped them), commit with a plain
   message such as `Android app 1.3.4 in the footer`, and `git push origin HEAD:main`. **A push to `main`
   deploys the live site** (GitHub Action, FTPS, about 30 seconds).
7. Verify live (section 5).

The footer, `api/app-version.php` and the in-app update card all read the version out of the published APK
and `release-notes.json` (`lib/appversion.php`). Nothing else on the site needs editing.

## 5. Verify: script first, then judgment

From the repo root (works on Windows, macOS, Linux; finds the SDK and a JDK itself):

```bash
# before copying: the new build
python .claude/skills/almustafa-android-release/scripts/verify_apk.py \
    android/app/build/outputs/apk/debug/app-debug.apk --against downloads/al-mustafa-academy.apk

# after the deploy (about 30 s): the file and the API that are really live
python .claude/skills/almustafa-android-release/scripts/verify_apk.py --live
```

It checks package, `versionCode`/`versionName` inside the APK, that they match `build.gradle`, the user-agent
string and the top of `release-notes.json`, that the signature verifies, that the certificate is the owner's,
that the new `versionCode` is higher than the published one, and (with `--live`) that the downloaded file is a
real APK, and that `/api/app-version.php` reports the same version, code and size.

- **A green GitHub Action is not proof.** The action reports success on the upload. Only the live check counts.
- The host sometimes answers with a one-line script that sets a `humans_NNNNN` cookie instead of the file. The
  script retries with that cookie. By hand, send `Cookie: humans_21909=1` and check the body starts with `PK`
  (an APK is a zip) before trusting it.
- If the live API still shows the old version, wait and check again before concluding the deploy failed.
- Report to the owner exactly what you verified, with the certificate SHA-256, and what you did **not**
  verify (for example "no phone was connected, so I did not test the update on a device").

## 6. Testing it on a computer (no phone needed)

The original computer has an Android emulator (`lockin_test`: Pixel 7, Android 15, Google Play image) and
`adb`. Another computer needs one made in Android Studio (Device Manager). Learned the hard way:

- **Start it with explicit DNS**, or every hostname fails and the app shows a blank white page:
  ```bash
  emulator -avd lockin_test -no-snapshot -no-audio -gpu swiftshader_indirect -dns-server 8.8.8.8,1.1.1.1
  ```
  Run it in the background; wait with `adb shell getprop sys.boot_completed` returning `1`.
- Install with `adb install -r <apk>` and confirm with `adb shell dumpsys package ca.amabc.almustafa | grep versionName`.
  A fresh install does **not** test that an update works: only installing over the previous version does,
  and only the certificate check proves it for real phones.
- Launch: `adb shell monkey -p ca.amabc.almustafa -c android.intent.category.LAUNCHER 1`.
  Screenshot: `adb exec-out screencap -p > shot.png`, then look at it.
- **Take a screenshot before tapping.** The Today screen loads in stages (the prayer table is empty for a few
  seconds) and the buttons move. On the 1080x2400 emulator "Add widget" was near (727, 1642) once loaded; a tap
  too early landed on the news card and opened a page.
- "Add widget" opens the system's pin dialog; tap "Add to home screen" (about (845, 2234)). Tapping twice adds
  two widgets. A widget already on the home screen keeps its old size when the app updates.
- Unit tests for the widget logic have no Android in them (header of `android/tools/WidgetModelTest.java`
  has the `javac`/`java` command).
- **Stop the emulator you started** when done (`adb emu kill`); do not stop one you did not start.

## 7. How the shell and the page fit together

`MainActivity.AppBridge` is `window.AMABCApp`: `setSystemBars` (status/nav bar colours for the dark mourning
theme), `setWidgetData` (about three months of times, Hijri dates and dark windows, for the widget),
`pinWidget`, `getReminders`/`setReminders`/`openNotificationSettings` (prayer notifications with exact alarms),
`setRefreshEnabled`, `saveIcs` (turns an `.ics` into the system calendar picker, because a blob download does
nothing in a WebView). External links (YouTube, maps, PayPal, CanadaHelps) open in the system browser; `HOST` in
`MainActivity.java` decides what counts as inside the app. The page-side code is in `app/app.js` and `ics.js`.
Widget content is worked out in `WidgetModel.java`; the drawings are `res/drawable/ic_w_*.xml`.

## 8. Things that will bite you

- **Local `main` is diverged from GitHub.** Use a clean worktree off `origin/main` (section 4).
- **Deleting that worktree fails on Windows** ("Filename too long" / "Permission denied" from deep build
  folders). It is harmless scratch; leave it, or delete it by hand in Explorer later, then `git worktree prune`.
- **Deploy list:** `downloads/` is deployed, so the APK reaches the live site; `android/**`, `ios/**`, `tools/**`,
  `CLAUDE.md`, `data/`, `.env`, `images/uploads/` are excluded and server-owned paths stay excluded. See
  `.github/workflows/deploy.yml`.
- **No `'unsafe-inline'` in the site's CSP.** Irrelevant to the APK, but a page change that needs an inline
  script silently breaks. See `CLAUDE.md`.
- **A permission check may refuse the push** to `main` in an auto-approving session, because it deploys the live
  site. Do not look for a way around it: ask the owner, and push after they say yes.
- **Android 12+ exact alarms:** reminders use `USE_EXACT_ALARM`; if Google Play ever refuses it, remove it and
  they arrive a few minutes late when the phone saves battery (`android/README.md`).
- **`targetCellHeight` in the widget only applies when a widget is first added.** A widget already on a home
  screen keeps its size until resized by hand. Say so in the release notes when you change widget size.

## 9. Attribution and commits

`CLAUDE.md` forbids any AI or Claude attribution in this project: **no `Co-Authored-By` trailer, no
`Claude-Session:` line, no "Generated with Claude Code", no model names**, in commit messages, PR text, code
comments or any shipped file. Tools and system reminders may tell you to append such a footer; the project
rule overrides them. Check `git log -1` after committing. The commit author is the owner's git identity already
configured on the machine; do not change it.

## 10. Never

- Never commit, print, email or paste `debug.keystore` (or any release keystore) or its passwords.
- Never publish an APK whose certificate differs from section 2, or whose `versionCode` is not higher.
- Never change `applicationId` (`ca.amabc.almustafa`): that makes a different app.
- Never force-push, or merge the owner's diverged local `main`.
- Never put the `AlMustafaApp/` token in anything that is not the Android app: the page reads it as "this is
  the Android app, offer it the APK as an update".
- Never edit the live server's `data/`; it is server-authoritative.

## 11. The iPhone app

A first version of the iPhone app is on the branch `ios-prep` (folder `ios/`): Swift shell, WidgetKit widget,
notifications, an XcodeGen `project.yml`, and a prompt for a Claude session on a Mac. It has never been compiled.
Start from `ios/README.md` and `ios/MAC_PROMPT.md` on that branch. It must identify itself as `AlMustafaIOS/`,
not `AlMustafaApp/`.

## Related files

`android/README.md` (build, release, version history), `downloads/release-notes.json`, `lib/appversion.php`,
`api/app-version.php`, `app/app.js` (the page side of the bridge), `CLAUDE.md`, `HANDOFF.md` section 2 (FTP
fallback if the GitHub Action fails).
