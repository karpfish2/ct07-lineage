#!/usr/bin/env python3
"""Build TWRP-flashable install and uninstall zips from an original and a patched boot image.

usage: make_twrp_zips.py boot-orig.img boot-patched.img out_dir [version]

The zips replace only the kernel region of the boot partition (header page excluded):
ceil(kernel_size / page) pages, which must be the only difference between the two images
apart from the header id. See twrp/update-binary.in.
"""
import hashlib
import os
import struct
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def region(path):
    d = open(path, 'rb').read()
    assert d[:8] == b'ANDROID!', path
    ksz, kaddr, rsz, raddr, ssz, saddr, taddr, psz = struct.unpack('<8I', d[8:40])
    pages = (ksz + psz - 1) // psz
    reg = d[psz:psz + pages * psz]
    assert reg[ksz:] == b'\0' * (len(reg) - ksz), 'kernel padding is not zero in ' + path
    return d, psz, ksz, rsz, pages, reg


def main():
    if len(sys.argv) not in (4, 5):
        sys.exit(__doc__)
    orig, patched, out = sys.argv[1], sys.argv[2], sys.argv[3]
    version = sys.argv[4] if len(sys.argv) == 5 else 'v1'
    a, psz, ksz, rsz, pages, ra = region(orig)
    b, psz2, ksz2, rsz2, pages2, rb = region(patched)
    assert (psz, ksz, rsz, pages) == (psz2, ksz2, rsz2, pages2), 'layouts differ'
    assert psz == 2048, 'update-binary assumes 2048-byte pages'
    end = psz + pages * psz
    # outside the header id and the kernel region the images must be identical
    assert a[:576] == b[:576] and a[608:psz] == b[608:psz], 'headers differ beyond the id'
    assert a[end:] == b[end:], 'ramdisk/tail differ: not a kernel-only patch'
    md5_orig = hashlib.md5(ra).hexdigest()
    md5_patched = hashlib.md5(rb).hexdigest()
    print('pages %d, kernel %d bytes' % (pages, ksz))
    print('kernel region md5 orig    %s' % md5_orig)
    print('kernel region md5 patched %s' % md5_patched)

    tmpl = open(os.path.join(ROOT, 'twrp', 'update-binary.in')).read()
    os.makedirs(out, exist_ok=True)
    jobs = [
        ('install', 'kernel-patched.bin', rb, md5_orig, md5_patched,
         'Install: torch on GPIO21 instead of the absent I2C chip',
         'The flashlight patch is already installed.', 'Flashlight patch installed.'),
        ('uninstall', 'kernel-original.bin', ra, md5_patched, md5_orig,
         'Uninstall: restore the original Lineage kernel',
         'The original kernel is already in place.', 'Original kernel restored.'),
    ]
    for mode, blob, data, md5_from, md5_to, title, already, done in jobs:
        script = (tmpl.replace('@MODE@', mode).replace('@PAGES@', str(pages))
                  .replace('@MD5_FROM@', md5_from).replace('@MD5_TO@', md5_to)
                  .replace('@BLOB@', blob).replace('@VERSION@', version)
                  .replace('@TITLE@', title).replace('@ALREADY@', already).replace('@DONE@', done))
        assert '@' not in script.replace('ui_print', ''), 'unreplaced placeholder'
        name = os.path.join(out, 'ct07-lineage-flashlight-%s-%s.zip' % (mode, version))
        with zipfile.ZipFile(name, 'w', zipfile.ZIP_DEFLATED) as z:
            zi = zipfile.ZipInfo('META-INF/com/google/android/update-binary', (2026, 12, 7, 0, 0, 0))
            zi.external_attr = 0o100755 << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, script)
            z.writestr(zipfile.ZipInfo('META-INF/com/google/android/updater-script', (2026, 12, 7, 0, 0, 0)),
                       '#dummy: TWRP runs update-binary\n')
            zb = zipfile.ZipInfo(blob, (2026, 12, 7, 0, 0, 0))
            zb.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zb, data)
            z.writestr(zipfile.ZipInfo('README.txt', (2026, 12, 7, 0, 0, 0)),
                       'CT07 LineageOS 14.1 flashlight kernel patch (%s, %s)\n'
                       'Flash in TWRP: Install -> select this zip -> swipe.\n'
                       'Replaces only the kernel region of the boot partition after an md5 check;\n'
                       'ramdisk and Magisk stay untouched. A backup of boot is saved next to the zip.\n'
                       'Kernel region md5: expects %s, writes %s.\n' % (mode, version, md5_from, md5_to))
        print('%s  %s' % (hashlib.md5(open(name, 'rb').read()).hexdigest(), name))


if __name__ == '__main__':
    main()
