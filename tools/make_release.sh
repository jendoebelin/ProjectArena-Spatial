#!/usr/bin/env bash
# Builds the release APKs and a release folder for GitHub: APK, SHA-256, release notes, install guide, PC zip.
# Usage: ./tools/make_release.sh [--github-only | --store-only | --pico-only | --pico-github [RELEASE_DIR]]
#   (no option)    everything: the store APK with your release key (asks for its password) and the GitHub files
#   --github-only  the GitHub files only, signed with the anonymous GitHub key (no password asked)
#   --store-only   only ProjectArena-<ver>-store.apk for the Meta upload (your key; asks for the password), added to
#                  the release folder without touching the GitHub files there (their SHA256SUMS stay valid)
#   --pico-only    only ProjectArena-<ver>-pico-store.apk for PICO's store (docs/PICO.md; your key, asks for the
#                  password), added to the release folder without touching the other files there
#   --pico-github  only ProjectArena-<ver>-pico.apk for GitHub and SideQuest, signed with the anonymous GitHub key (no
#                  password asked; the owner, 2026-11-24: "use the anonymous GitHub key for the PICO build"). With
#                  RELEASE_DIR (the GitHub release folder made by the main run), it is also copied there and its line
#                  put in that folder's SHA256SUMS.txt (and docs/PICO_README.txt as README-PICO.txt, if it is there).
#                  The PICO builds (./build.sh release open pico) are made only by these two: the others are as they
#                  were. The two PICO copies can't update each other (different keys), as Quest's GitHub and Meta ones.
#   --space-pro-store   the Space Pro build (the same game as package com.projectarena.spatial, the "Project Arena
#                  Spatial" listing; 2026-12-22) for PICO's store: ProjectArena-<ver>-space-pro-store.apk, your key
#   --space-pro-github  the Space Pro build for GitHub (the competition entry's release page): the anonymous GitHub
#                  key, and the textures kept raw, because it is judged on PICO's emulator, which can't read ASTC:
#                  ProjectArena-<ver>-space-pro.apk. Neither touches the PICO 4 copies or the other files.
# The store APK is its own build (./build.sh release open store): Meta's entitlement check, with the app's ID from
# meta.local.cfg. The GitHub APK is built without it (sideloaded copies never check).
# Your key: ~/projectarena-release.jks, alias projectarena (docs/META_STORE.md); never put its password on the command
# line. Override with PROJECTARENA_KEYSTORE / PROJECTARENA_KEY_ALIAS. The GitHub key (no personal details in its
# certificate; 2026-10-17): ~/projectarena-github.jks, alias projectarena-github, password in ~/.projectarena-github-key.pass.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WHAT="${1:-all}"
case "$WHAT" in all|--github-only|--store-only|--pico-only|--pico-github|--space-pro-store|--space-pro-github) ;; *) echo "unknown option $WHAT" >&2; exit 1 ;; esac
VER=$(sed -n 's/.*android:versionName="\([^"]*\)".*/\1/p' "$ROOT/app/AndroidManifest.xml")
OUT="$ROOT/build/release-$VER"
GHKS="${PROJECTARENA_GITHUB_KEYSTORE:-$HOME/projectarena-github.jks}"
BT="${ANDROID_HOME:-/c/Android/sdk}/build-tools/34.0.0"
APK="$ROOT/build/ProjectArena-release-open.apk"              # GitHub / SideQuest: no entitlement check
STOREAPK="$ROOT/build/ProjectArena-release-open-store.apk"    # the Meta store: with it
PICOAPK="$ROOT/build/ProjectArena-release-open-pico.apk"      # PICO (--pico-only: the store; --pico-github: GitHub)
PICODIR="${2:-}"
if [ -n "$PICODIR" ]; then
  [ "$WHAT" = --pico-github ] || { echo "a release folder goes only with --pico-github" >&2; exit 1; }
  [ -f "$PICODIR/SHA256SUMS.txt" ] || { echo "$PICODIR has no SHA256SUMS.txt: make the GitHub release folder first" >&2; exit 1; }
fi
# (review, 2026-12-03:) a release is never built with a developer's switches left on (raw textures: PICO's emulator; a
# wrong app ID: the store's failure page), never with the game saying another version than its manifest, and never
# over a version already released (the version not raised: its GitHub files there, SHA256SUMS last of all; again on
# purpose: PA_RELEASE_AGAIN=1)
unset PA_RAW_TEXTURES PROJECTARENA_STORE_FAILTEST PA_PICO_PACKAGE
SPACEPRO=""
case "$WHAT" in --space-pro-store|--space-pro-github)
  SPACEPRO=1; export PA_PICO_PACKAGE=com.projectarena.spatial
  PICOAPK="$ROOT/build/ProjectArena-release-open-pico-spatial.apk"
  if [ "$WHAT" = --space-pro-github ]; then export PA_RAW_TEXTURES=1; fi ;;   # (the emulator: no ASTC)
esac
CODEVER=$(sed -n 's/^static const char\* kAppVersion = "\([^"]*\)".*/\1/p' "$ROOT/app/src/main.cpp")
if [ "$CODEVER" != "$VER" ]; then
  echo "the manifest says $VER but the game says ${CODEVER:-nothing} (kAppVersion, app/src/main.cpp): raise both" >&2; exit 1
fi
# (only the runs that rewrite the GitHub files: a store-only run, and PICO's runs that add to the folder, still go)
if { [ "$WHAT" = all ] || [ "$WHAT" = --github-only ]; } && [ -f "$OUT/SHA256SUMS.txt" ] && [ "${PA_RELEASE_AGAIN:-}" != 1 ]; then
  echo "$VER's GitHub files were made already ($OUT): raise the version (AndroidManifest.xml and kAppVersion)," >&2
  echo "or, to make $VER again on purpose, PA_RELEASE_AGAIN=1" >&2; exit 1
fi
# (the dev session's review, 2026-12-05:) PICO's runs too: a pico tree still at the last version pointed at the new
# release folder put ProjectArena-<old>-pico.apk in it, and its SHA256SUMS still checked. The folder must be this
# version's (release-$VER, with this version's GitHub APK in it), and a PICO APK already made is not made over
# (PA_RELEASE_AGAIN=1 to on purpose)
if [ "$WHAT" = --pico-only ] || [ "$WHAT" = --pico-github ] || [ -n "$SPACEPRO" ]; then
  case "$WHAT" in
    --pico-only) PNAME="ProjectArena-$VER-pico-store.apk" ;;
    --pico-github) PNAME="ProjectArena-$VER-pico.apk" ;;
    --space-pro-store) PNAME="ProjectArena-$VER-space-pro-store.apk" ;;
    --space-pro-github) PNAME="ProjectArena-$VER-space-pro.apk" ;;
  esac
  if [ -n "$PICODIR" ]; then
    if [ "$(basename "$(cd "$PICODIR" && pwd -P)")" != "release-$VER" ] || [ ! -f "$PICODIR/ProjectArena-$VER.apk" ]; then
      echo "$PICODIR is not $VER's release folder (release-$VER with ProjectArena-$VER.apk): is this tree at the release's version?" >&2; exit 1
    fi
  fi
  if [ "${PA_RELEASE_AGAIN:-}" != 1 ] && { [ -f "$OUT/$PNAME" ] || { [ -n "$PICODIR" ] && [ -f "$PICODIR/$PNAME" ]; }; }; then
    echo "$PNAME was made already: raise the version, or PA_RELEASE_AGAIN=1 to make it again (a PICO-only rebuild: raise app/pico_revision.txt too; the Space Pro build: app/space_pro_revision.txt)" >&2; exit 1
  fi
fi
# the signers (the same check): the GitHub copy by the anonymous GitHub key (its certificate, public in every GitHub
# APK), the store's by yours: never the GitHub key, nor the debug key
GITHUB_CERT=01dbffee575e06c3676435ad1dad6c49abbf5544844cb76628289a3d094b1477
certOf() { "$BT/apksigner.bat" verify --print-certs "$1" | sed -n 's/.*certificate SHA-256 digest: //p' | head -1; }
checkSigner() {   # (file, github|store)
  local c dn
  c=$(certOf "$1"); dn=$("$BT/apksigner.bat" verify --print-certs "$1" | sed -n 's/.*certificate DN: //p' | head -1)
  if [ "$2" = github ] && [ "$c" != "$GITHUB_CERT" ]; then echo "$1 is not signed by the GitHub key" >&2; exit 1; fi
  if [ "$2" = store ] && { [ -z "$c" ] || [ "$c" = "$GITHUB_CERT" ] || [[ "$dn" == *"Android Debug"* ]]; }; then
    echo "$1 is not signed by your release key" >&2; exit 1
  fi
}

if [ "$WHAT" != --github-only ] && [ "$WHAT" != --pico-github ] && [ "$WHAT" != --space-pro-github ]; then   # your key
  export PROJECTARENA_KEYSTORE="${PROJECTARENA_KEYSTORE:-$HOME/projectarena-release.jks}"
  export PROJECTARENA_KEY_ALIAS="${PROJECTARENA_KEY_ALIAS:-projectarena}"
  if [ ! -f "$PROJECTARENA_KEYSTORE" ]; then
    echo "release key not found at $PROJECTARENA_KEYSTORE; refusing to publish a debug-signed build" >&2; exit 1
  fi
  if [ -z "${PROJECTARENA_KEY_PASS:-}" ]; then
    read -rsp "Password for $PROJECTARENA_KEYSTORE: " PROJECTARENA_KEY_PASS; echo
    export PROJECTARENA_KEY_PASS
  fi
else                                     # the anonymous GitHub key signs the build directly
  [ -f "$GHKS" ] && [ -f "$HOME/.projectarena-github-key.pass" ] || { echo "GitHub key or its password file missing" >&2; exit 1; }
  export PROJECTARENA_KEYSTORE="$GHKS" PROJECTARENA_KEY_ALIAS=projectarena-github
  PROJECTARENA_KEY_PASS="$(cat "$HOME/.projectarena-github-key.pass")"
  export PROJECTARENA_KEY_PASS
fi

cmd.exe //c "$(cygpath -w "$ROOT/tools/run_tests.bat")" | tail -1
python -I "$ROOT/server/test_relay.py" | tail -1
python -I "$ROOT/server/test_relay_sounds.py" | tail -1   # (SOUND STUDIO's library)
if [ "$WHAT" = --pico-only ] || [ "$WHAT" = --pico-github ] || [ -n "$SPACEPRO" ]; then   # PICO: its own build, nothing of Meta's in it
  "$ROOT/build.sh" release open pico
  python -I "$ROOT/tools/check_store_apk.py" "$PICOAPK" --release --pico
  python -I "$ROOT/tools/check_release_binary.py" "$ROOT/build/release-open-pico/apk/lib/arm64-v8a/libprojectarena.so"
  mkdir -p "$OUT"
  cp "$PICOAPK" "$OUT/$PNAME"
  DN=$("$BT/apksigner.bat" verify --print-certs "$OUT/$PNAME" | grep -i -m1 "certificate DN")
  echo "$DN"
  if [ "$WHAT" = --space-pro-github ]; then   # (as --pico-github: never a personal certificate in a public file)
    ( checkSigner "$OUT/$PNAME" github ) || { rm -f "$OUT/$PNAME"; exit 1; }
    (cd "$OUT" && sha256sum "$PNAME")
    echo "Space Pro APK for GitHub (raw textures, for PICO's emulator too): $OUT/$PNAME"
  elif [ "$WHAT" = --space-pro-store ]; then
    ( checkSigner "$OUT/$PNAME" store ) || { rm -f "$OUT/$PNAME"; exit 1; }
    echo "Space Pro APK: $OUT/$PNAME (upload it to the Project Arena Spatial listing; not for GitHub)"
  elif [ "$WHAT" = --pico-github ]; then   # never a personal certificate in a public file: the pinned GitHub key's
    ( checkSigner "$OUT/$PNAME" github ) || { rm -f "$OUT/$PNAME"; exit 1; }
    if [ -n "$PICODIR" ]; then
      # (the release folder may be this worktree's own: then the file is there already)
      [ "$(cd "$PICODIR" && pwd -P)" = "$(cd "$OUT" && pwd -P)" ] || cp "$OUT/$PNAME" "$PICODIR/$PNAME"
      (cd "$PICODIR" && grep -v "[ *]$PNAME$" SHA256SUMS.txt > SHA256SUMS.tmp || true; sha256sum "$PNAME" >> SHA256SUMS.tmp; mv SHA256SUMS.tmp SHA256SUMS.txt)
      if [ -f "$ROOT/docs/PICO_README.txt" ]; then   # (the step-by-step for PICO, beside README-Quest.txt)
        sed "s/<version>/$VER/g" "$ROOT/docs/PICO_README.txt" > "$PICODIR/README-PICO.txt"
        (cd "$PICODIR" && grep -v "[ *]README-PICO.txt$" SHA256SUMS.txt > SHA256SUMS.tmp || true; sha256sum README-PICO.txt >> SHA256SUMS.tmp; mv SHA256SUMS.tmp SHA256SUMS.txt)
      fi
      (cd "$PICODIR" && sha256sum -c SHA256SUMS.txt)
      echo "PICO APK for GitHub and SideQuest: $PICODIR/$PNAME (in its SHA256SUMS.txt)"
    else
      echo "PICO APK for GitHub and SideQuest: $OUT/$PNAME"
    fi
  else
    ( checkSigner "$OUT/$PNAME" store ) || { rm -f "$OUT/$PNAME"; exit 1; }   # your key: never the GitHub or debug key
    echo "PICO APK: $OUT/$PNAME (upload it on PICO's developer platform; not for GitHub or SideQuest)"
  fi
  exit 0
fi
if [ "$WHAT" != --github-only ]; then
  "$ROOT/build.sh" release open store
  python -I "$ROOT/tools/check_store_apk.py" "$STOREAPK" --release --store
  python -I "$ROOT/tools/check_release_binary.py" "$ROOT/build/release-open-store/apk/lib/arm64-v8a/libprojectarena.so"
fi

if [ "$WHAT" = --store-only ]; then
  mkdir -p "$OUT"
  cp "$STOREAPK" "$OUT/ProjectArena-$VER-store.apk"
  "$BT/apksigner.bat" verify --print-certs "$OUT/ProjectArena-$VER-store.apk" | grep -i "certificate DN"
  checkSigner "$OUT/ProjectArena-$VER-store.apk" store
  echo "store APK: $OUT/ProjectArena-$VER-store.apk (upload it in the Meta dashboard; not for GitHub)"
  exit 0
fi

"$ROOT/build.sh" release open
python -I "$ROOT/tools/check_store_apk.py" "$APK" --release --github
python -I "$ROOT/tools/check_release_binary.py" "$ROOT/build/release-open/apk/lib/arm64-v8a/libprojectarena.so"
mkdir -p "$OUT"   # start the GitHub files afresh, but keep a store APK already built (and maybe uploaded)
find "$OUT" -mindepth 1 -maxdepth 1 ! -name "ProjectArena-$VER-store.apk" ! -name "ProjectArena-$VER-pico.apk"   ! -name "ProjectArena-$VER-pico-store.apk" ! -name "ProjectArena-$VER-space-pro.apk" ! -name "ProjectArena-$VER-space-pro-store.apk" ! -name README-PICO.txt -exec rm -rf {} +
if [ "$WHAT" = --github-only ]; then
  cp "$APK" "$OUT/ProjectArena-$VER.apk"
else
  cp "$STOREAPK" "$OUT/ProjectArena-$VER-store.apk"   # for the Meta upload (your key; the entitlement check); not for GitHub
  "$BT/apksigner.bat" sign --ks "$(cygpath -w "$GHKS")" --ks-pass "file:$(cygpath -w "$HOME/.projectarena-github-key.pass")" \
    --ks-key-alias projectarena-github --out "$OUT/ProjectArena-$VER.apk" "$ROOT/build/release-open/aligned.apk"
fi
"$BT/apksigner.bat" verify --print-certs "$OUT/ProjectArena-$VER.apk" | grep -i "certificate DN"
checkSigner "$OUT/ProjectArena-$VER.apk" github
if [ "$WHAT" = all ]; then checkSigner "$OUT/ProjectArena-$VER-store.apk" store; fi
cp "$ROOT/docs/INSTALL.md" "$OUT/INSTALL.md"
[ -f "$ROOT/docs/RELEASE_NOTES_v$VER.md" ] && cp "$ROOT/docs/RELEASE_NOTES_v$VER.md" "$OUT/RELEASE_NOTES.md"
cp "$ROOT/docs/PC_README.txt" "$OUT/README-PC.txt"
sed "s/<version>/$VER/g" "$ROOT/docs/QUEST_README.txt" > "$OUT/README-Quest.txt"
# PC VR build (Windows): ProjectArena-<ver>-PC.zip
# (from the public form of the source, as the APKs: tools/public_source.py; the owner, 2026-11-18)
python -I "$ROOT/tools/public_source.py" "$ROOT/build/pc_src"
PA_SRC="$(cygpath -w "$ROOT/build/pc_src")" cmd.exe //c "$(cygpath -w "$ROOT/tools/build_pc.bat")" | tail -1
python -I "$ROOT/tools/check_release_binary.py" "$ROOT/build/pc/ProjectArena/ProjectArena.exe"
python -I "$ROOT/tools/check_pc_icon.py" "$(cygpath -w "$ROOT/build/pc/ProjectArena/ProjectArena.exe")" || exit 1   # every release has its icon
rm -rf "$ROOT/build/pc/ProjectArena/streaming" && cp -r "$ROOT/streaming" "$ROOT/build/pc/ProjectArena/streaming"   # backgrounds + OBS guide
(cd "$ROOT/build/pc" && rm -f "$OUT/ProjectArena-$VER-PC.zip" && powershell.exe -NoProfile -Command \
  "Compress-Archive -Path ProjectArena -DestinationPath '$(cygpath -w "$OUT")\ProjectArena-$VER-PC.zip'")
# the streaming kit (OBS backgrounds and guide) as its own download, as in every release since 0.3.8
powershell.exe -NoProfile -Command "Compress-Archive -Path '$(cygpath -w "$ROOT/streaming")' -DestinationPath '$(cygpath -w "$OUT")\ProjectArena-$VER-streaming-kit.zip' -Force"
# (the streaming kit too: a download like the others; review 2026-12-03)
(cd "$OUT" && sha256sum ProjectArena-$VER.apk ProjectArena-$VER-PC.zip ProjectArena-$VER-streaming-kit.zip README-PC.txt README-Quest.txt > SHA256SUMS.txt)
# (PICO's GitHub files, if --pico-github put them here before this run: their lines kept)
for f in "ProjectArena-$VER-pico.apk" README-PICO.txt; do
  if [ -f "$OUT/$f" ]; then (cd "$OUT" && sha256sum "$f" >> SHA256SUMS.txt); fi
done
echo "release folder: $OUT  (GitHub: ProjectArena-$VER.apk$([ "$WHAT" = all ] && echo "; Meta upload: ProjectArena-$VER-store.apk"))"
