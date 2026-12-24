"""Check an APK against Meta Horizon Store manifest rules (VRC.Quest.Packaging.1 / .4) before uploading.
Rules from https://developers.meta.com/horizon/resources/publish-mobile-manifest/ (checked October 2026).

    python -I tools/check_store_apk.py build/ProjectArena-release-open.apk [--release] [--store | --github | --pico]
--store: the Meta upload must carry the entitlement check (Meta's lib/arm64-v8a/libovrplatformloader.so, VRC.Quest.Security.1);
--github: the GitHub / SideQuest APK must not (sideloaded copies never check, and Meta's SDK isn't ours to share there).
--pico: the PICO build (./build.sh <mode> open pico, docs/PICO.md) against PICO's rules instead: nothing of Meta's in it
(manifest or libraries), PICO's VR app metadata, and installable on a PICO 4 (Android 10).
"""
import os
import re
import subprocess
import sys
import zipfile

AAPT2 = os.path.join(os.environ.get('ANDROID_HOME', r'C:\Android\sdk'), 'build-tools', '34.0.0', 'aapt2.exe')


def check_pico(apk, release, badging, tree, need):
    """The PICO build: PICO's manifest (app/AndroidManifest.pico.xml) and nothing of Meta's."""
    m = re.search(r"sdkVersion:'(\d+)'", badging)
    t = re.search(r"targetSdkVersion:'(\d+)'", badging)
    need(m and int(m.group(1)) <= 29, 'minSdkVersion 29 or lower (PICO 4 and 4 Pro run Android 10): %s' % (m.group(1) if m else '?'))
    need(t and int(t.group(1)) >= 29, 'targetSdkVersion 29 or higher: %s' % (t.group(1) if t else '?'))
    need('oculus' not in tree.lower() and 'oculus' not in badging.lower(), "nothing of Meta's in the manifest (no com.oculus.*)")
    # PICO's rules, read 2026-11-22 (docs/PICO.md has the pages): the three settings of an OpenXR app, minSdk 29 when
    # PICO 4 is among the headsets, target 23 or higher, no sharedUserId, the package name's form
    need(re.search(r'pvr\.app\.type[\s\S]{0,200}"vr"', tree) is not None, 'meta-data pvr.app.type = vr (PICO: a VR app)')
    need(re.search(r'pvr\.sdk\.version"[\s\S]{0,200}"OpenXR"', tree) is not None, 'meta-data pvr.sdk.version = OpenXR')
    vc = re.search(r'"pxr\.sdk\.version_code" \(Raw[^\n]*\n[^\n]*value\(0x01010024\)="?(\d+)', tree)   # (a number: =5900)
    code = int(vc.group(1)) if vc else 0
    need(code >= 5900, "meta-data pxr.sdk.version_code: the oldest PICO OS it runs on, 5900 (5.9.0, the standard OpenXR loader's "
         "first) or higher; PICO's store refuses an upload without it: %s" % (code or 'missing'))
    need('sharedUserId' not in tree, 'no android:sharedUserId')
    pkg = re.search(r"package: name='([^']*)'", badging)
    name = pkg.group(1) if pkg else ''
    banned = ('com.epicgames', 'com.unity', 'com.test', 'com.DefaultCompany', 'com.vr', 'com.xr', 'com.UnityTechnologies')
    need(re.fullmatch(r'\w+(\.\w+)+', name) is not None and len(name) <= 100 and
         not any(name == b or name.startswith(b + '.') for b in banned), "the package name's form: %s" % (name or '?'))
    need('android.intent.action.MAIN' in tree and 'android.intent.category.LAUNCHER' in tree and
         'org.khronos.openxr.intent.category.IMMERSIVE_HMD' in tree, 'launcher intent: MAIN + LAUNCHER + OpenXR IMMERSIVE_HMD')
    need('org.khronos.openxr.permission.OPENXR' in tree and 'org.khronos.openxr.OpenXRRuntimeService' in tree,
         'the OpenXR loader finds the runtime: its permissions and <queries>')
    if release:
        need(re.search(r'debuggable\(0x0101000f\)=true', tree) is None, 'not debuggable (release)')
    lab = re.search(r"application: label='([^']*)'", badging)
    need(lab is not None and lab.group(1).strip() != '', 'application label: %s' % (lab.group(1) if lab else '?'))
    with zipfile.ZipFile(apk) as z:
        libs = sorted(n for n in z.namelist() if n.startswith('lib/'))
        game = z.read('lib/arm64-v8a/libprojectarena.so') if 'lib/arm64-v8a/libprojectarena.so' in libs else b''
    # the game's library: built with PA_PICO (PICO's controllers), and without Meta's store link, SDK or permissions
    # (the OpenXR path of the Touch controllers, /interaction_profiles/oculus/touch_controller, is the standard's own)
    need(b'bytedance/pico4_controller' in game, "the game's library is the PICO build (PICO's controller bindings)")
    meta = [w.decode() for w in (b'meta.com', b'com.oculus', b'ovr_', b'ovrplatform', b'META BUTTON', b'SIDEQUEST') if w in game]
    need(not meta, "nothing of Meta's in the game's library: %s" % (', '.join(meta) if meta else 'yes'))
    need(all(n.startswith('lib/arm64-v8a/') for n in libs) and libs, '64-bit only (arm64-v8a)')
    extra = [n for n in libs if n.rsplit('/', 1)[-1] not in ('libprojectarena.so', 'libopenxr_loader.so')]
    need(not extra, "only the game's own native libraries (nothing of Meta's): %s" % (', '.join(extra) if extra else 'yes'))
    size = os.path.getsize(apk)
    need(size < 1 << 30, 'APK under 1 GB: %.1f MB' % (size / 1e6))


def main():
    apk = sys.argv[1]
    release = '--release' in sys.argv
    badging = subprocess.run([AAPT2, 'dump', 'badging', apk], capture_output=True, text=True).stdout
    tree = subprocess.run([AAPT2, 'dump', 'xmltree', '--file', 'AndroidManifest.xml', apk], capture_output=True, text=True).stdout
    fails = []

    def need(ok, what):
        print('  %s %s' % ('ok  ' if ok else 'FAIL', what))
        if not ok:
            fails.append(what)

    if '--pico' in sys.argv:
        check_pico(apk, release, badging, tree, need)
        print('PICO manifest check: %s' % ('PASS' if not fails else 'FAIL (%d)' % len(fails)))
        return 1 if fails else 0

    m = re.search(r"sdkVersion:'(\d+)'", badging)
    t = re.search(r"targetSdkVersion:'(\d+)'", badging)
    c = re.search(r"compileSdkVersion='(\d+)'", badging)
    need(m and 29 <= int(m.group(1)) <= 34, 'minSdkVersion 29..34 (32 recommended): %s' % (m.group(1) if m else '?'))
    need(t and int(t.group(1)) == 34, 'targetSdkVersion 34 (required for apps created after 1 March 2026): %s' % (t.group(1) if t else '?'))
    need(not c or int(c.group(1)) >= int(t.group(1) if t else 0), 'compileSdkVersion absent or >= target: %s' % (c.group(1) if c else 'absent'))
    need(re.search(r'installLocation\(0x010102b7\)=0\b', tree) is not None, 'installLocation auto')
    need(re.search(r"uses-feature: name='android.hardware.vr.headtracking'", badging) is not None and
         re.search(r'android\.hardware\.vr\.headtracking[\s\S]{0,200}required\(0x0101028e\)=true', tree) is not None,
         'uses-feature android.hardware.vr.headtracking required=true version=1')
    need('com.oculus.supportedDevices' in tree, 'meta-data com.oculus.supportedDevices')
    # the store's upload checker: features that need a matching permission (rejected otherwise)
    for feature, perm in (('oculus.software.handtracking', 'com.oculus.permission.HAND_TRACKING'),):
        if feature in tree:
            need(perm in tree, 'uses-feature %s needs uses-permission %s' % (feature, perm))
    need('com.oculus.intent.category.VR' in tree and 'android.intent.action.MAIN' in tree, 'launcher intent: MAIN + com.oculus.intent.category.VR')
    need(re.search(r'excludeFromRecents\(0x01010017\)=true', tree) is not None, 'excludeFromRecents true')
    debuggable = re.search(r'debuggable\(0x0101000f\)=true', tree) is not None
    if release:
        need(not debuggable, 'not debuggable (release)')
    lab = re.search(r"application: label='([^']*)'", badging)
    need(lab is not None and lab.group(1).strip() != '', 'application label: %s' % (lab.group(1) if lab else '?'))
    with zipfile.ZipFile(apk) as z:
        meta = 'lib/arm64-v8a/libovrplatformloader.so' in z.namelist()
        libs = sorted(n for n in z.namelist() if n.startswith('lib/'))
        if release:   # (0.3.28's slimmer assets, all of them: a packing step that failed had shipped the raw ones; review 12-03)
            mdl = [n for n in z.namelist() if n.startswith('assets/') and n.endswith('.mdl')]
            tex = [n for n in z.namelist() if n.startswith('assets/tex/') and n.endswith('.tex')]
            wav = [n for n in z.namelist() if n.startswith('assets/') and n.lower().endswith('.wav')]
            # a model the packer keeps whole on purpose (packing it would move it past its limits: stadium_fx's soft
            # lines since 96beef7, 2026-12-05, 0.68 texels against 0.5) counts as packed; one it would pack doesn't,
            # nor one it can't read (empty, cut short, not a model: the 0.3.29 review, 12-07); an empty model stays whole
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import compress_models

            def packed(raw):
                if raw[:4] == b'SMDQ':
                    return True
                out, dm = compress_models.convert(raw)
                if dm is not None:
                    return out is None
                m = compress_models.parse(raw)
                return m is not None and m['nv'] == 0
            slim = sum(packed(z.read(n)) for n in mdl)
            astc = sum(z.open(n).read(4) == b'STXA' for n in tex)
            adpcm = sum(z.open(n).read(22)[20:22] == b'\x11\x00' for n in wav)   # (its fmt chunk's format: 0x11, IMA ADPCM)
            need(mdl and slim == len(mdl), 'the models slim (SMDQ): %d of %d' % (slim, len(mdl)))
            need(tex and astc >= len(tex) // 2, 'the textures as ASTC (STXA; a few stay raw): %d of %d' % (astc, len(tex)))
            need(wav and adpcm >= len(wav) // 2, 'the sounds as IMA ADPCM: %d of %d' % (adpcm, len(wav)))
    extra = [n for n in libs if n.rsplit('/', 1)[-1] not in ('libprojectarena.so', 'libopenxr_loader.so', 'libovrplatformloader.so')]
    need(not extra, "only the game's own native libraries: %s" % (', '.join(extra) if extra else 'yes'))
    if '--store' in sys.argv:
        need(meta, "the entitlement check: Meta's libovrplatformloader.so in the APK (./build.sh release open store)")
    if '--github' in sys.argv:
        need(not meta, "no entitlement check in the GitHub / SideQuest APK (no Meta SDK library)")
    size = os.path.getsize(apk)
    need(size < 1 << 30, 'APK under 1 GB: %.1f MB' % (size / 1e6))
    print('store manifest check: %s' % ('PASS' if not fails else 'FAIL (%d)' % len(fails)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
