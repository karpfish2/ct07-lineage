#!/usr/bin/env python3
"""Unpack and repack the MediaTek logo partition (splash shown by LK before the kernel).

  python3 -I mtk-logo.py info   <logo.bin>
  python3 -I mtk-logo.py unpack <logo.bin> <out-dir>                 # 000.png ... NNN.png
  python3 -I mtk-logo.py pack   <logo.bin> <out.bin> <index>=<png> ...  # replace images, keep the rest

Layout: 512-byte header (magic 88 16 88 58, payload size, name "logo", extended header at 0x30), then the payload:
u32 count, u32 payload size, u32 offsets[count] (from payload start), then zlib streams. On CT07 every image
is a raw 240x320 frame, 4 bytes per pixel in B,G,R,A order (MTK "BGRA8888"). The output keeps the partition
size of the input (padded with zeros) so it can be written straight to the block device.
"""
import os, struct, sys, zlib

W, H = 240, 320
MAGIC = b'\x88\x16\x88\x58'


def read_logo(path):
    data = open(path, 'rb').read()
    if data[:4] != MAGIC or data[8:12] != b'logo':
        sys.exit('not an MTK logo partition: ' + path)
    size = struct.unpack_from('<I', data, 4)[0]
    payload = data[512:512 + size]
    count, psize = struct.unpack_from('<II', payload, 0)
    offs = list(struct.unpack_from('<%dI' % count, payload, 8))
    ends = offs[1:] + [psize]
    images = [payload[a:b] for a, b in zip(offs, ends)]
    return data, images


def build_logo(images, orig):
    head = 8 + 4 * len(images)
    offs, pos = [], head
    for img in images:
        offs.append(pos)
        pos += len(img)
    payload = struct.pack('<II', len(images), pos) + struct.pack('<%dI' % len(images), *offs) + b''.join(images)
    # keep the original header (it has an extended part at 0x30), only the payload size changes
    hdr = orig[:4] + struct.pack('<I', len(payload)) + orig[8:512]
    out = hdr + payload
    total = len(orig)
    if len(out) > total:
        sys.exit('new logo (%d bytes) does not fit the partition (%d)' % (len(out), total))
    return out + b'\0' * (total - len(out))


# ---- minimal PNG I/O (8-bit, non-interlaced RGB/RGBA) ----
def png_write(path, w, h, rgba):
    raw = b''.join(b'\0' + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def png_read(path):
    data = open(path, 'rb').read()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        sys.exit('not a PNG: ' + path)
    pos, idat, ihdr = 8, b'', None
    while pos < len(data):
        n, t = struct.unpack_from('>I4s', data, pos)
        d = data[pos + 8:pos + 8 + n]
        if t == b'IHDR':
            ihdr = struct.unpack('>IIBBBBB', d)
        elif t == b'IDAT':
            idat += d
        pos += 12 + n
    w, h, depth, ctype, _, _, interlace = ihdr
    if depth != 8 or ctype not in (2, 6) or interlace:
        sys.exit('PNG must be 8-bit RGB/RGBA, not interlaced: ' + path)
    bpp = 3 if ctype == 2 else 4
    raw = zlib.decompress(idat)
    stride = w * bpp
    out, prev = bytearray(), bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += line if bpp == 4 else b''.join(bytes(line[i:i + 3]) + b'\xff' for i in range(0, stride, 3))
        prev = line
    return w, h, bytes(out)


def bgra_to_rgba(b):
    a = bytearray(b)
    a[0::4], a[2::4] = b[2::4], b[0::4]
    return bytes(a)


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == 'info':
        _, images = read_logo(a[1])
        for i, img in enumerate(images):
            print('%3d  %7d -> %7d bytes' % (i, len(img), len(zlib.decompress(img))))
    elif len(a) == 3 and a[0] == 'unpack':
        _, images = read_logo(a[1])
        os.makedirs(a[2], exist_ok=True)
        for i, img in enumerate(images):
            raw = zlib.decompress(img)
            if len(raw) != W * H * 4:
                print('skip %d: %d bytes' % (i, len(raw)))
                continue
            png_write(os.path.join(a[2], '%03d.png' % i), W, H, bgra_to_rgba(raw))
        print(len(images), 'images ->', a[2])
    elif len(a) >= 3 and a[0] == 'pack':
        data, images = read_logo(a[1])
        for spec in a[3:]:
            idx, path = spec.split('=', 1)
            w, h, rgba = png_read(path)
            if (w, h) != (W, H):
                sys.exit('%s is %dx%d, need %dx%d' % (path, w, h, W, H))
            px = bytearray(bgra_to_rgba(rgba))
            px[3::4] = b'\xff' * (W * H)   # stock frames are fully opaque
            images[int(idx)] = zlib.compress(bytes(px), 9)
        out = build_logo(images, data)
        open(a[2], 'wb').write(out)
        print(a[2], len(out), 'bytes,', len(images), 'images')
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
