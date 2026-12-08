#!/usr/bin/env python3
"""Pack frames from make-bootanim.swift into bootanimation.zip.

  python3 -I pack-bootanim.py <frames-dir> <out.zip>

bootanimation reads the zip in place, so every entry is STORED (no compression). Fixed timestamps
and sorted names keep the output byte-identical between runs.
"""
import os, sys, zipfile

STAMP = (2026, 12, 8, 0, 0, 0)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = sys.argv[1:]
    desc = os.path.join(src, 'desc.txt')
    if not os.path.isfile(desc):
        sys.exit('no desc.txt in ' + src)
    names = ['desc.txt']
    for line in open(desc).read().splitlines()[1:]:
        part = line.split()[3]
        names += ['%s/%s' % (part, f) for f in sorted(os.listdir(os.path.join(src, part))) if f.endswith('.png')]
    tmp = out + '.part'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_STORED) as z:
        for n in names:
            zi = zipfile.ZipInfo(n, STAMP)
            zi.external_attr = 0o644 << 16
            z.writestr(zi, open(os.path.join(src, n), 'rb').read())
    os.replace(tmp, out)
    print(out, len(names), 'entries', os.path.getsize(out), 'bytes')


if __name__ == '__main__':
    main()
