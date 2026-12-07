#!/usr/bin/env python3
"""Chunked adb transfers for CT07, whose USB link drops every 20-60 s. Every step is resumable and
the result is checked with md5 on both ends (stock toybox has no sha256sum).

  python3 -I scripts/ct07-xfer.py push  <local file> <remote file> [--su] [--stage DIR]
  python3 -I scripts/ct07-xfer.py write <local image> <block device>  [--su] [--stage DIR]
  python3 -I scripts/ct07-xfer.py pull  <block device or file> <local file> [--su]

push/write: 32 MiB pieces go to the stage dir (default: next to the target for push, /tmp for write)
and are written with dd seek=N conv=notrunc, so a dropped piece is simply sent again.
pull: dd skip=N in 32 MiB pieces appended to the local file; rerun continues from its size.
--su wraps device commands in su -c (stock Android with Magisk); in TWRP adb is already root.
"""
import hashlib, os, shlex, subprocess, sys, time

CHUNK = 32 * 1048576


def wait_device():
    for _ in range(600):
        st = subprocess.run(['adb', 'get-state'], capture_output=True, text=True).stdout.strip()
        if st in ('device', 'recovery'):
            return
        time.sleep(1)
    sys.exit('device did not come back')


def sh(cmd, su, binary=False, tries=8):
    full = "su -c %s" % shlex.quote(cmd) if su else cmd
    for _ in range(tries):
        wait_device()
        r = subprocess.run(['adb', 'exec-out' if binary else 'shell', full], capture_output=True)
        if r.returncode == 0:
            return r.stdout if binary else r.stdout.decode(errors='replace').strip()
        time.sleep(1)
    sys.exit('adb failed: ' + cmd)


def adb_push(local, remote, tries=8):
    for _ in range(tries):
        wait_device()
        r = subprocess.run(['adb', 'push', local, remote], capture_output=True, text=True)
        if r.returncode == 0 and 'error' not in (r.stdout + r.stderr).lower():
            return
        time.sleep(1)
    sys.exit('push failed: ' + local)


def md5_local(path, limit=None):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        left = limit
        while True:
            b = f.read(1 << 20 if left is None else min(1 << 20, left))
            if not b:
                break
            h.update(b)
            if left is not None:
                left -= len(b)
                if not left:
                    break
    return h.hexdigest()


def read_range(path, off, length):
    """Shell snippet printing bytes [off, off+length) of path; toybox head has no -c."""
    assert off % 4096 == 0
    full, tail = divmod(length, 4096)
    parts = []
    if full:
        parts.append('dd if=%s bs=4096 skip=%d count=%d' % (path, off // 4096, full))
    if tail:
        parts.append('dd if=%s bs=1 skip=%d count=%d' % (path, off + full * 4096, tail))
    return '( %s ) 2>/dev/null' % '; '.join(parts)


def remote_size(path, su):
    if path.startswith('/dev/'):
        name = sh('readlink -f %s' % path, su).rsplit('/', 1)[-1]
        return int(sh('cat /sys/class/block/%s/size' % name, su)) * 512
    return int(sh('stat -c %%s %s' % path, su))


def md5_remote(path, su, size=None):
    if size is None:
        out = sh('md5sum %s' % path, su)
    else:  # block device: hash only the image length
        out = sh('%s | md5sum' % read_range(path, 0, size), su)
    return out.split()[0]


def send(local, target, su, stage, block):
    size = os.path.getsize(local)
    n = (size + CHUNK - 1) // CHUNK
    tmp_local = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'ct07-xfer.part')
    piece = stage.rstrip('/') + '/ct07-xfer.part'
    if not block:
        sh('touch %s' % target, su)
    with open(local, 'rb') as f:
        for i in range(n):
            f.seek(i * CHUNK)
            data = f.read(CHUNK)
            want = hashlib.md5(data).hexdigest()
            for attempt in range(6):
                have = sh('%s | md5sum' % read_range(target, i * CHUNK, len(data)), su).split()[0]
                if have == want:
                    break
                open(tmp_local, 'wb').write(data)
                adb_push(tmp_local, piece)
                conv = '' if block else ' conv=notrunc'  # stock dd: 'conv option disabled'
                sh('dd if=%s of=%s bs=1048576 seek=%d%s 2>/dev/null; sync; rm -f %s' % (piece, target, i * 32, conv, piece), su)
            else:
                sys.exit('piece %d did not verify' % i)
            print('piece %d/%d ok' % (i + 1, n), flush=True)
    if not block:
        sh('truncate -s %d %s' % (size, target), su)
    a, b = md5_local(local), md5_remote(target, su, size if block else None)
    print('md5 local ', a)
    print('md5 remote', b)
    sys.exit(0 if a == b else 'MISMATCH')


def pull(src, local, su):
    size = remote_size(src, su)
    done = os.path.getsize(local) if os.path.exists(local) else 0
    done -= done % CHUNK
    with open(local, 'r+b' if os.path.exists(local) else 'wb') as f:
        f.truncate(done)
        while done < size:
            want = min(CHUNK, size - done)
            data = sh(read_range(src, done, want), su, binary=True)
            if len(data) != want:
                print('short read %d at %d, retry' % (len(data), done), flush=True)
                continue
            f.seek(done)
            f.write(data)
            done += want
            print('%d/%d MiB' % (done >> 20, size >> 20), flush=True)
    a = md5_local(local)
    b = md5_remote(src, su, size)
    print('md5 local ', a)
    print('md5 remote', b)
    sys.exit(0 if a == b else 'MISMATCH (live partition?)')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    su = '--su' in sys.argv
    stage = None
    if '--stage' in sys.argv:
        stage = sys.argv[sys.argv.index('--stage') + 1]
        args.remove(stage)
    if len(args) != 3:
        sys.exit(__doc__)
    cmd, a, b = args
    if cmd == 'push':
        send(a, b, su, stage or os.path.dirname(b) or '.', False)
    elif cmd == 'write':
        send(a, b, su, stage or '/tmp', True)
    elif cmd == 'pull':
        pull(a, b, su)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
