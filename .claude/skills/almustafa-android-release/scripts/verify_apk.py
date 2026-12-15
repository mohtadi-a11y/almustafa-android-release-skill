"""Check an Al-Mustafa Academy APK before it is published, or after.

From the repository root, on any computer (Windows, macOS, Linux):

    python3 .claude/skills/almustafa-android-release/scripts/verify_apk.py android/app/build/outputs/apk/debug/app-debug.apk
    python3 .../verify_apk.py NEW.apk --against downloads/al-mustafa-academy.apk
    python3 .../verify_apk.py --live              # the file on almustafaacademy.com + the version API

Prints one line per check and exits 1 if any fails. It looks at what is actually
inside the APK, not at the sources:

  * the package name, versionCode and versionName that Android will compare
  * that they match android/app/build.gradle, the user-agent string in
    MainActivity.java, and the top entry of downloads/release-notes.json
    (the website and the in-app update prompt follow those)
  * the signing certificate. It MUST equal EXPECTED_CERT: a different key cannot
    update an installed app, ever ("App not installed"). If this check fails,
    STOP and tell the owner; do not publish.

Needs only the Android SDK (build-tools) and a JDK, both of which Android Studio
provides. Standard library only.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

# SHA-256 of the signing certificate of every release so far (the owner's debug
# key, ~/.android/debug.keystore on the original computer). Change only if the
# owner has deliberately moved to a new key, which strands existing installs.
EXPECTED_CERT = "db3efaec919c9e5c3c952d7d580c056fa5ec525403926edbc3f6253208db203d"
PACKAGE = "ca.amabc.almustafa"
SITE = "https://almustafaacademy.com"
APK_URL = SITE + "/downloads/al-mustafa-academy.apk"
VERSION_API = SITE + "/api/app-version.php"

REPO = Path(__file__).resolve().parents[4]
fails = 0


def check(label, ok, detail=""):
    global fails
    print(("  ok   " if ok else "  FAIL ") + label + ("" if ok or not detail else "  -> " + str(detail)))
    if not ok:
        fails += 1


def sdk_dir():
    cands = [os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT")]
    props = REPO / "android" / "local.properties"
    if props.exists():
        m = re.search(r"^sdk\.dir=(.+)$", props.read_text(), re.M)
        if m:
            cands.append(m.group(1).strip().replace("\\:", ":").replace("\\\\", "/"))
    home = Path.home()
    cands += [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk"),
        str(home / "Library" / "Android" / "sdk"),
        str(home / "Android" / "Sdk"),
    ]
    for c in cands:
        if c and (Path(c) / "build-tools").is_dir():
            return Path(c)
    sys.exit("Android SDK not found. Set ANDROID_HOME, or sdk.dir in android/local.properties.")


def build_tool(sdk, pattern):
    found = sorted(glob.glob(str(sdk / "build-tools" / "*" / pattern)),
                   key=lambda p: [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-rc]", Path(p).parent.name)])
    if not found:
        sys.exit("build-tools has no " + pattern)
    return found[-1]


def java():
    jh = os.environ.get("JAVA_HOME")
    cands = [Path(jh) / "bin" / "java" if jh else None,
             Path(r"C:\Program Files\Android\Android Studio\jbr\bin\java.exe"),
             Path("/Applications/Android Studio.app/Contents/jbr/Contents/Home/bin/java"),
             Path("/opt/android-studio/jbr/bin/java")]
    for c in cands:
        if c and c.exists():
            return str(c)
    return shutil.which("java") or sys.exit("No Java found. Install Android Studio (it bundles one) or set JAVA_HOME.")


def badging(sdk, apk):
    out = subprocess.run([build_tool(sdk, "aapt.exe" if os.name == "nt" else "aapt"), "dump", "badging", str(apk)],
                         capture_output=True, text=True).stdout
    m = re.search(r"package: name='([^']*)' versionCode='(\d+)' versionName='([^']*)'", out)
    return (m.group(1), int(m.group(2)), m.group(3)) if m else (None, None, None)


def cert(sdk, apk):
    """(verified, sha256) read with apksigner.jar directly: apksigner.bat breaks on spaces in the JDK path."""
    jar = build_tool(sdk, "lib/apksigner.jar")
    r = subprocess.run([java(), "-jar", jar, "verify", "--print-certs", str(apk)], capture_output=True, text=True)
    m = re.search(r"Signer #1 certificate SHA-256 digest: ([0-9a-f]{64})", r.stdout)
    return r.returncode == 0, (m.group(1) if m else None)


def source_versions():
    gradle = (REPO / "android/app/build.gradle").read_text()
    code = int(re.search(r"versionCode\s+(\d+)", gradle).group(1))
    name = re.search(r'versionName\s+"([^"]+)"', gradle).group(1)
    ua = re.search(r'AlMustafaApp/([0-9.]+)', (REPO / "android/app/src/main/java/ca/amabc/almustafa/MainActivity.java").read_text())
    notes = re.search(r'"version"\s*:\s*"([^"]+)"', (REPO / "downloads/release-notes.json").read_text())
    return code, name, ua.group(1) if ua else None, notes.group(1) if notes else None


def fetch(url):
    """GET, answering the host's bot check if it sends one: a one-line script that sets a humans_NNNNN cookie."""
    def get(cookie=None):
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (release check)"})
        if cookie:
            req.add_header("Cookie", cookie)
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    body = get()
    m = re.search(rb"(humans_\d+)=1", body[:2000]) if not body.startswith((b"PK", b"{")) else None
    return get(m.group(1).decode() + "=1") if m else body


def check_apk(sdk, apk, label):
    print(label)
    pkg, code, name = badging(sdk, apk)
    check("package is " + PACKAGE, pkg == PACKAGE, pkg)
    print("       versionCode=%s versionName=%s" % (code, name))
    ok, sha = cert(sdk, apk)
    check("signature verifies", ok)
    check("signed with the owner's key (" + EXPECTED_CERT[:12] + "...)", sha == EXPECTED_CERT,
          "got %s. STOP: a different key cannot update installed apps. Do not publish." % sha)
    return code, name, sha


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("apk", nargs="?", help="the APK to check")
    ap.add_argument("--against", help="the APK currently published; same key, and a higher versionCode")
    ap.add_argument("--live", action="store_true", help="download the published APK and read the version API")
    a = ap.parse_args()
    if not a.apk and not a.live:
        ap.error("give an APK, or --live")
    sdk = sdk_dir()
    src_code, src_name, src_ua, src_notes = source_versions()

    if a.apk:
        code, name, _ = check_apk(sdk, a.apk, "APK: " + a.apk)
        check("versionCode matches android/app/build.gradle (%s)" % src_code, code == src_code, code)
        check("versionName matches android/app/build.gradle (%s)" % src_name, name == src_name, name)
        check("MainActivity.java user agent says AlMustafaApp/%s" % src_name, src_ua == src_name, src_ua)
        check("downloads/release-notes.json starts with %s" % src_name, src_notes == src_name,
              "top entry is %s: add the notes for this version" % src_notes)
        if a.against:
            ocode, oname, _ = check_apk(sdk, a.against, "Currently published: " + a.against)
            check("new versionCode is higher (%s > %s)" % (code, ocode), code is not None and ocode is not None and code > ocode)

    if a.live:
        tmp = Path(tempfile.mkdtemp(prefix="amabc-live-"))
        f = tmp / "live.apk"
        f.write_bytes(fetch(APK_URL))
        print("Live download: %s (%d bytes)" % (APK_URL, f.stat().st_size))
        check("it is an APK, not the host's cookie page", zipfile.is_zipfile(f))
        if zipfile.is_zipfile(f):
            code, name, _ = check_apk(sdk, f, "Live APK")
            import json
            try:
                info = json.loads(fetch(VERSION_API))
            except Exception as e:  # noqa: BLE001
                info = {}
                check("version API answers", False, e)
            if info:
                print("Version API: " + VERSION_API)
                check("API version is %s" % name, info.get("version") == name, info.get("version"))
                check("API versionCode is %s" % code, info.get("versionCode") == code, info.get("versionCode"))
                check("API has release notes", bool(info.get("releases")))
                check("API size matches the download", info.get("size") == f.stat().st_size, info.get("size"))
        shutil.rmtree(tmp, ignore_errors=True)

    print("ALL CHECKS PASSED" if fails == 0 else "%d CHECK(S) FAILED" % fails)
    sys.exit(0 if fails == 0 else 1)


if __name__ == "__main__":
    main()
