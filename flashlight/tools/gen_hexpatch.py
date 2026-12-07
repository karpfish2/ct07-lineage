#!/usr/bin/env python3
"""Turn the linked patch (patch.elf) into magiskboot hexpatch pairs for a kernel Image.

usage: gen_hexpatch.py kernel.Image patch.elf out_hexpatch.txt [out_patched.Image]

Each patch section (.p_*) is placed at its link address. The search pattern is the
original bytes at that address, widened until it is unique in the Image (magiskboot
hexpatch replaces every match, so a pattern must occur exactly once).
Output lines: <section> <address> <original hex> <replacement hex>
"""
import hashlib
import struct
import sys

BASE = 0xc0008000   # ARM zImage: Image offset 0 = virtual address 0xc0008000
MIN_SPAN = 16


def elf_sections(path):
    e = open(path, 'rb').read()
    assert e[:4] == b'\x7fELF' and e[4] == 1, 'need ELF32'
    shoff, = struct.unpack('<I', e[32:36])
    shentsize, shnum, shstrndx = struct.unpack('<HHH', e[46:52])
    hdrs = [struct.unpack('<10I', e[shoff + n * shentsize:shoff + n * shentsize + 40]) for n in range(shnum)]
    strtab = hdrs[shstrndx]
    names = e[strtab[4]:strtab[4] + strtab[5]]
    out = []
    for h in hdrs:
        name = names[h[0]:names.index(b'\x00', h[0])].decode()
        if name.startswith('.p_'):
            out.append((name, h[3], e[h[4]:h[4] + h[5]]))
    return sorted(out, key=lambda s: s[1])


def main():
    if len(sys.argv) not in (4, 5):
        sys.exit(__doc__)
    img = bytearray(open(sys.argv[1], 'rb').read())
    secs = elf_sections(sys.argv[2])
    lines = []
    for name, addr, new in secs:
        off = addr - BASE
        span = max(len(new), MIN_SPAN)
        while img.count(bytes(img[off:off + span])) != 1:
            span += 4
            if span > 256:
                sys.exit('%s: no unique pattern at %#x' % (name, addr))
        orig = bytes(img[off:off + span])
        if orig[:len(new)] == new:
            sys.exit('%s: Image is already patched' % name)
        repl = new + orig[len(new):]
        lines.append('%s %#x %s %s' % (name, addr, orig.hex().upper(), repl.hex().upper()))
        print('%-10s %#x  %3d bytes of code, pattern %3d bytes, unique' % (name, addr, len(new), span))
    for name, addr, new in secs:
        off = addr - BASE
        img[off:off + len(new)] = new
    open(sys.argv[3], 'w').write('\n'.join(lines) + '\n')
    print('patched Image md5', hashlib.md5(img).hexdigest())
    if len(sys.argv) == 5:
        open(sys.argv[4], 'wb').write(img)


if __name__ == '__main__':
    main()
