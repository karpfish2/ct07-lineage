#!/usr/bin/env python3
"""Build lineage-14.1-CT07-Key.zip: the Lineage 14.1 CT07 package with Key apps put into /system.

  python3 -I scripts/los-make-zip.py pull  <apk-dir>                 # pull installed Key APKs from the phone
  python3 -I scripts/los-make-zip.py build <los.zip> <apk-dir> <out.zip> [--bootanim F] [--logo F]

Apps go to /system/priv-app/<Name>/ (TT9 to /system/app/TT9). Native libraries are unpacked to
<Name>/lib/arm/: PackageManager on Android 7 does not extract them for bundled apps.
Duplicates of Key apps are removed from /system; Dialer and Messaging stay (112, fallback InCallUI,
cell broadcast). The original signature files are dropped: TWRP does not verify zips by default.
--bootanim puts a bootanimation.zip into /system/media; --logo writes an MTK logo image (splash shown by LK)
to the logo partition (mmcblk0p9). Before "Patching system image" the installer prints a CT07 Key banner.
"""
import os, subprocess, sys, zipfile

APPS = {  # package -> (dir name, partition dir)
    'io.github.keylauncher': ('KeyLauncher', 'priv-app'),
    'io.github.keyphone': ('KeyPhone', 'priv-app'),
    'io.github.keysms': ('KeySMS', 'priv-app'),
    'io.github.keycontacts': ('KeyContacts', 'priv-app'),
    'io.github.keyclock': ('KeyClock', 'priv-app'),
    'io.github.keycal': ('KeyCalendar', 'priv-app'),
    'io.github.keycalc': ('KeyCalc', 'priv-app'),
    'io.github.keymusic': ('KeyMusic', 'priv-app'),
    'io.github.keygallery': ('KeyGallery', 'priv-app'),
    'io.github.keyfiles': ('KeyFiles', 'priv-app'),
    'io.github.keyrec': ('KeyRecorder', 'priv-app'),
    'io.github.keybrowser': ('KeyBrowser', 'priv-app'),
    'io.github.keytorch': ('KeyTorch', 'priv-app'),
    'io.github.keygames': ('KeyGames', 'priv-app'),
    'io.github.keycamera': ('KeyCamera', 'priv-app'),
    'io.github.keymagisk': ('KeyMagisk', 'priv-app'),
    'io.github.keylock': ('KeyLock', 'priv-app'),
    'io.github.sspanak.tt9': ('TT9', 'app'),
}

# Lineage apps replaced by Key apps (paths inside /system).
REMOVE = [
    'app/MonoLaunch',        # -> KeyLauncher
    'priv-app/Contacts',     # -> KeyContacts (ContactsProvider stays)
    'app/DeskClock',         # -> KeyClock
    'app/Calendar',          # -> KeyCalendar (CalendarProvider stays)
    'app/ExactCalculator',   # -> KeyCalc
    'priv-app/Eleven',       # -> KeyMusic
    'priv-app/Gallery2',     # -> KeyGallery
    'priv-app/Recorder',     # -> KeyRecorder
    'app/Jelly',             # -> KeyBrowser
    'app/Camera2',           # -> KeyCamera
    'app/TraditionalT9',     # unofficial TT9 build (versionCode 1) -> official TT9 v60 full
]

ANCHOR = 'show_progress(0.050000, 5);\npackage_extract_file("boot.img"'
# Magisk's addon.d (v1) would be backed up and restored by backuptool, then run in the background:
# it fails to repatch boot under TWRP and unmounts /system while keyapps are being extracted.
# The boot.img in this zip already carries Magisk, so drop the script before the backup.
BACKUP = 'run_program("/tmp/install/bin/backuptool.sh", "backup");'
NO_MAGISK_ADDON = 'delete("/system/addon.d/99-magisk.sh");\n'

# Shown in the TWRP console (DroidSansMono 10 px, 224 px wide: ~37 columns) before the system image is written.
PATCH = 'ui_print("Patching system image unconditionally...");'
BANNER = r'''
  ____ _____ ___  _____
 / ___|_   _/ _ \|___  |
| |     | || | | |  / /
| |___  | || |_| | / /
 \____| |_| \___/ /_/

 +---+---+---+
 | 1 | 2 | 3 |   K E Y
 +---+---+---+
 | 4 |[5]| 6 |   LineageOS 14.1
 +---+---+---+   Android 7.1.2
 | 7 | 8 | 9 |   Key apps + TT9
 +---+---+---+   Magisk inside
 | * | 0 | # |
 +---+---+---+
'''
LOGO_DEV = '/dev/block/mmcblk0p9'


def edify_banner(text):
    out = []
    for line in text.strip('\n').split('\n'):
        line = line.rstrip() or ' '
        out.append('ui_print("%s");' % line.replace('\\', '\\\\').replace('"', '\\"'))
    return '\n'.join(out) + '\n'


def pull(apk_dir):
    os.makedirs(apk_dir, exist_ok=True)
    for pkg, (name, _) in APPS.items():
        path = subprocess.run(['adb', 'shell', 'pm', 'path', pkg], capture_output=True, text=True).stdout.strip()
        if not path.startswith('package:'):
            sys.exit('not installed: ' + pkg)
        dst = os.path.join(apk_dir, name + '.apk')
        for attempt in range(5):
            r = subprocess.run(['adb', 'pull', path[8:], dst], capture_output=True, text=True)
            if r.returncode == 0 and 'error' not in r.stdout.lower():
                break
            subprocess.run(['adb', 'wait-for-device'])
        else:
            sys.exit('pull failed: ' + pkg)
        print(name, os.path.getsize(dst))


BOOTANIM = 'media/bootanimation.zip'


def edify_block(dirs, bootanim=False, logo=False):
    out = ['ui_print("Key apps for CT07...");',
           'mount("ext4", "EMMC", "/dev/block/mmcblk0p20", "/system", "");']
    out += ['delete_recursive("/system/%s");' % p for p in REMOVE]
    out.append('package_extract_dir("keyapps", "/system") || abort("Key apps: extracting to /system failed");')
    for d in dirs:
        out.append('set_metadata_recursive("/system/%s", "uid", 0, "gid", 0, "dmode", 0755, "fmode", 0644, '
                   '"capabilities", 0x0, "selabel", "u:object_r:system_file:s0");' % d)
    if bootanim:
        out.append('set_metadata("/system/%s", "uid", 0, "gid", 0, "mode", 0644, '
                   '"capabilities", 0x0, "selabel", "u:object_r:system_file:s0");' % BOOTANIM)
    out.append('unmount("/system");')
    if logo:
        out.append('ui_print("Splash screen...");')
        out.append('package_extract_file("logo.bin", "%s") || abort("Splash: writing logo failed");' % LOGO_DEV)
    return '\n'.join(out) + '\n'


def build(los_zip, apk_dir, out_zip, bootanim=None, logo=None):
    src = zipfile.ZipFile(los_zip)
    script = src.read('META-INF/com/google/android/updater-script').decode()
    if script.count(ANCHOR) != 1 or script.count(BACKUP) != 1 or script.count(PATCH) != 1:
        sys.exit('updater-script anchor not found')
    script = script.replace(BACKUP, NO_MAGISK_ADDON + BACKUP)
    script = script.replace(PATCH, edify_banner(BANNER) + PATCH)
    dirs, payload = [], []
    for pkg, (name, part) in APPS.items():
        apk = os.path.join(apk_dir, name + '.apk')
        base = '%s/%s' % (part, name)
        dirs.append(base)
        payload.append(('keyapps/%s/%s.apk' % (base, name), open(apk, 'rb').read(), zipfile.ZIP_STORED))
        with zipfile.ZipFile(apk) as z:
            for n in z.namelist():
                if n.startswith('lib/armeabi-v7a/') and n.endswith('.so'):
                    payload.append(('keyapps/%s/lib/arm/%s' % (base, n.rsplit('/', 1)[1]), z.read(n), zipfile.ZIP_DEFLATED))
    if bootanim:
        payload.append(('keyapps/' + BOOTANIM, open(bootanim, 'rb').read(), zipfile.ZIP_STORED))
    if logo:
        data = open(logo, 'rb').read()
        if data[:4] != b'\x88\x16\x88\x58' or data[8:12] != b'logo':
            sys.exit('not an MTK logo image: ' + logo)
        payload.append(('logo.bin', data, zipfile.ZIP_DEFLATED))
    script = script.replace(ANCHOR, edify_block(dirs, bool(bootanim), bool(logo)) + ANCHOR)
    tmp = out_zip + '.part'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as out:
        for info in src.infolist():
            n = info.filename
            if n in ('META-INF/CT07.SF', 'META-INF/CT07.RSA', 'META-INF/MANIFEST.MF'):
                continue
            data = script.encode() if n == 'META-INF/com/google/android/updater-script' else src.read(n)
            out.writestr(zipfile.ZipInfo(n, info.date_time), data, info.compress_type)
        for n, data, ct in payload:
            zi = zipfile.ZipInfo(n, (2026, 12, 7, 0, 0, 0))
            zi.external_attr = 0o644 << 16
            out.writestr(zi, data, ct)
            print('+', n, len(data))
    os.replace(tmp, out_zip)
    total = sum(len(d) for _, d, _ in payload)
    print('payload MB', total // 1048576)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'pull':
        pull(sys.argv[2])
    elif len(sys.argv) >= 5 and sys.argv[1] == 'build':
        pos, opt, rest = [], {}, sys.argv[2:]
        while rest:
            a = rest.pop(0)
            if a in ('--bootanim', '--logo') and rest:
                opt[a[2:]] = rest.pop(0)
            elif a.startswith('-'):
                sys.exit(__doc__)
            else:
                pos.append(a)
        if len(pos) != 3:
            sys.exit(__doc__)
        build(*pos, **opt)
    else:
        sys.exit(__doc__)
