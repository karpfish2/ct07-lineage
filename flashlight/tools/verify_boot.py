#!/usr/bin/env python3
"""Compare an original and a patched boot image part by part.

usage: verify_boot.py boot-orig.img boot-patched.img [expected_patched.Image]

Checks: header fields, zImage decompressor stub, appended DTB and ramdisk are unchanged;
the decompressed kernel differs only where expected (and equals expected_patched.Image if
given); the inflated-size word sits where the zImage decompressor reads it.
"""
import hashlib
import struct
import sys
import zlib

BASE = 0xc0008000


def parts(path):
    d = open(path, 'rb').read()
    d = d[d.find(b'ANDROID!'):]
    ksz, kaddr, rsz, raddr, ssz, saddr, taddr, psz = struct.unpack('<8I', d[8:40])

    def pg(n):
        return (n + psz - 1) // psz * psz
    k = d[psz:psz + ksz]
    r = d[psz + pg(ksz):psz + pg(ksz) + rsz]
    kb = k[512:] if k[:4] == b'\x88\x16\x88\x58' else k
    gz = kb.find(b'\x1f\x8b\x08')
    do = zlib.decompressobj(16 + zlib.MAX_WBITS)
    raw = do.decompress(kb[gz:])
    tail = do.unused_data
    dtb_at = kb.find(b'\xd0\x0d\xfe\xed', len(kb) - len(tail))
    return dict(hdr=(kaddr, raddr, taddr, psz, d[48:64], d[64:576]), ksz=ksz, kb=kb, gz=gz,
                raw=raw, dtb_at=dtb_at, dtb=kb[dtb_at:] if dtb_at >= 0 else b'',
                ramdisk=zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(r))


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    a, b = parts(sys.argv[1]), parts(sys.argv[2])
    ok = True

    def check(name, cond):
        nonlocal ok
        ok &= bool(cond)
        print('%-40s %s' % (name, 'OK' if cond else 'MISMATCH'))
    check('header (addresses, page, name, cmdline)', a['hdr'] == b['hdr'])
    check('kernel blob size', a['ksz'] == b['ksz'])
    check('zImage decompressor stub', a['kb'][:a['gz']] == b['kb'][:b['gz']])
    check('appended DTB', a['dtb'] == b['dtb'])
    check('ramdisk (decompressed)', a['ramdisk'] == b['ramdisk'])
    # zImage reads the inflated size from the 4 bytes before the end of the piggy data,
    # which lies just before the original gzip end; magiskboot pads and keeps it there.
    do = zlib.decompressobj(16 + zlib.MAX_WBITS)
    do.decompress(a['kb'][a['gz']:])
    piggy_end = len(a['kb']) - len(do.unused_data)
    isize = struct.unpack('<I', b['kb'][piggy_end - 4:piggy_end])[0]
    check('inflated size at piggy end', isize == len(b['raw']))
    diff = [i for i in range(min(len(a['raw']), len(b['raw']))) if a['raw'][i] != b['raw'][i]]
    if diff:
        print('kernel bytes changed: %d in %#x..%#x' % (len(diff), BASE + diff[0], BASE + diff[-1]))
    else:
        print('kernel bytes changed: none')
    if len(sys.argv) == 4:
        check('patched kernel == expected Image', b['raw'] == open(sys.argv[3], 'rb').read())
    print('orig kernel md5    ', hashlib.md5(a['raw']).hexdigest())
    print('patched kernel md5 ', hashlib.md5(b['raw']).hexdigest())
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
