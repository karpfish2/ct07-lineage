#!/usr/bin/env python3
"""Extract the decompressed kernel Image from an Android boot image (zImage + gzip,
optional MediaTek 512-byte header, appended DTB). Also writes the DTB if present.

usage: extract_kernel.py boot.img out_prefix
       -> out_prefix.Image, out_prefix.dtb
"""
import hashlib
import re
import struct
import sys
import zlib


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = sys.argv[1], sys.argv[2]
    d = open(src, 'rb').read()
    i = d.find(b'ANDROID!')
    if i < 0:
        sys.exit('not an Android boot image')
    d = d[i:]
    ksz = struct.unpack('<I', d[8:12])[0]
    psz = struct.unpack('<I', d[36:40])[0]
    k = d[psz:psz + ksz]
    if k[:4] == b'\x88\x16\x88\x58':  # MediaTek header
        k = k[512:]
    gz = k.find(b'\x1f\x8b\x08')
    if gz < 0:
        sys.exit('gzip stream not found in kernel')
    do = zlib.decompressobj(16 + zlib.MAX_WBITS)
    raw = do.decompress(k[gz:])
    open(out + '.Image', 'wb').write(raw)
    m = re.search(rb'Linux version [^\n\x00]+', raw)
    print('Image: %d bytes, md5 %s' % (len(raw), hashlib.md5(raw).hexdigest()))
    print(m.group(0).decode(errors='replace') if m else 'Linux version string not found')
    tail = do.unused_data
    j = tail.find(b'\xd0\x0d\xfe\xed')
    if j >= 0:
        size = struct.unpack('>I', tail[j + 4:j + 8])[0]
        open(out + '.dtb', 'wb').write(tail[j:j + size])
        print('DTB: %d bytes' % size)


if __name__ == '__main__':
    main()
