# Project Arena for PICO Space Pro

Project Arena is a free, open-source VR court sport: throw, curve and punch energy balls at your opponent, block
with your shield, dodge. This repository is its port to **PICO OS 6** (PICO Space Pro), an entry in the PICO Space
Program "Build with AI" competition as a port of an existing XR game (Meta Quest, PICO 4 and PC VR).

**This is the game itself, not a rewrite.** It is the same C++ and OpenXR program that runs on the other headsets
(its own custom engine), built for PICO OS 6 with what Space Pro adds: bare-hand play, and your room behind the court.

> **Where this stands (2026-12-22):** work in progress. The source here builds and plays in PICO's emulator with
> webcam hand tracking. It has not yet run on a Space Pro headset.

- **Download:** the APK is on the [release page](https://github.com/jendoebelin/ProjectArena-Spatial/releases/latest)
  (`ProjectArena-0.3.32-space-pro.apk`).

- **Asset viewer:** every model and sound the game ships, in your browser:
  [jendoebelin.github.io/ProjectArena-public](https://jendoebelin.github.io/ProjectArena-public/).

## What it does

- **A real throw, every time.** Project Arena is a physical sport, so nothing launches the ball for you. Your hand
  holds the ball; swing your arm and open your hand, and the ball leaves as fast and where your hand was going. Turn
  your wrist or swing in an arc to curve it.
- **Bare hands.** With PICO's hand tracking (`XR_EXT_hand_tracking`, `XR_EXT_hand_interaction`) your own hands play:
  the shield lies on the back of your hand, the ball sits in your palm, your knuckles punch. Controllers play the same
  way where there are any.
- **Your room behind the court.** PASSTHROUGH (in SETTINGS) shows your room through the arena's glass
  (`XR_FB_passthrough`).
- **The menu by hand.** Point with your hand and pinch to press. To open the menu in a match, hold both open palms
  up toward your face for half a second (or lay your left hand flat on top of your upright right hand, a T).
- **Everything else the game has:** practice against bots at several levels, training, online matches through the
  community server with players on the other headsets and PC, an avatar builder, replays, arenas.

## What was changed for PICO OS 6

All in `app/src/main.cpp`, `app/src/game.cpp` and `app/AndroidManifest.pico.xml`:

- Hand tracking turned on for PICO (permission, extensions, bindings) and the hands settings shown.
- The grip found from the hand's palm joint, so the shield and ball sit where they do with a controller.
- The system here gives no hand speeds, and a tracker can lose a fast hand for a moment, so a throw is measured from
  the hand's own places: the fastest stretch of the swing just before the release.
- Passthrough offered on Space Pro (PICO 4 builds are as they were).
- The pointer follows where your hand is rather than where a finger points, so pinching doesn't move it.
- The two menu gestures above.

## Building and running

You need what `docs/BUILD.md` lists (Android NDK r26, build tools 34, a JDK) and PICO's emulator (PICO OS 6, v6.3;
developer.picoxr.com, "PICO Emulator") or a PICO OS 6 headset.

```bash
PA_PICO_PACKAGE=com.projectarena.spatial PA_RAW_TEXTURES=1 ./build.sh debug open pico
adb -s emulator-5554 install -r -g build/ProjectArena-debug-open-pico-spatial.apk
adb -s emulator-5554 shell am start -n com.projectarena.spatial/android.app.NativeActivity
```

A build from this repository plays offline (practice); the released APK also knows the community server, and plays
the game's licensed music, which is not in this repository.

**In the emulator:**

1. Turn on the emulator's webcam hand tracking (PICO's emulator guide). On v6.3 here that took
   `hw.handtracking.enable = yes` in the AVD's `config.ini` and `guestEnabled=true` in its `controller_settings.ini`.
2. Start the game. The emulator switches to its simulated controller when an XR app starts: switch it back to
   eye-and-hand mode. The simulated controller only points and clicks; it can't swing, so it can't throw.
3. Sit back from the webcam so both hands fit in its picture, and keep the emulator's window in front: its camera
   stops a few seconds after the window loses focus.
4. Hands that touch or cross are lost by the webcam tracker, so use the both-palms gesture for the menu.

## Layout

- `app/src/`: the game. `main.cpp` (OpenXR, input, menus), `game.cpp` (rules, throws, bots), `net.cpp` (online
  play), `render.cpp` (drawing).
- `app/AndroidManifest.pico.xml`, `app/assets_pico/`: PICO's manifest and controller models.
- `app/assets_open/`: the game's own models, textures and sounds.
- `build.sh`: the build (`pico` selects PICO's manifest; `PA_PICO_PACKAGE` names the package).
- `server/`: the community server. `tools/`, `contrib/`: asset and test tools. `docs/`: how it is built and played.

## Licence

Code: MIT (`LICENSE`). Art and sound in `app/assets_open`: CC BY 4.0 (`LICENSE-ASSETS.md`).
