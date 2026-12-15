# Al-Mustafa Android release skill

A Claude Code skill that teaches another Claude session how to build, sign,
verify, publish and test the Al-Mustafa Academy Android app
(`mohtadi-a11y/almustafa`, folder `android/`) on any computer.

It covers: whether a change needs a new APK at all, the signing key (the single
thing that can strand every installed phone), setting up a new machine, the
release procedure, a verification script, testing on an emulator, and the traps
met on the way.

## Install

The folder mirrors where Claude Code looks for skills. Copy it into the website
repository, from the root of a clone of `mohtadi-a11y/almustafa`:

```bash
git clone https://github.com/mohtadi-a11y/almustafa-android-release-skill.git /tmp/skill
mkdir -p .claude/skills
cp -r /tmp/skill/.claude/skills/almustafa-android-release .claude/skills/
```

(On Windows, copy the `almustafa-android-release` folder into
`.claude\skills\` of the website checkout in Explorer.)

Claude Code then lists it as `almustafa-android-release`. The same files are also
on the `android-skill` branch of the website repository, where they are tracked
under `.claude/skills/`.

## The check script

```bash
python .claude/skills/almustafa-android-release/scripts/verify_apk.py NEW.apk --against downloads/al-mustafa-academy.apk
python .claude/skills/almustafa-android-release/scripts/verify_apk.py --live
```

It must run from inside the website repository: it reads `android/app/build.gradle`,
`MainActivity.java` and `downloads/release-notes.json` there.

## What is not here

No keys. The signing keystore (`~/.android/debug.keystore` on the owner's
original computer) must never be committed or sent through chat. The skill says
so, and says what to do on a computer that does not have it.
