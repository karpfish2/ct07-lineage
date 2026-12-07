#!/system/bin/sh
# Patch the CT07 Lineage 14.1 boot image so the flashlight works (runs ON THE PHONE, as root).
#
#   su -c 'sh apply.sh'                   dump boot partition, build patched image, do NOT flash
#   su -c 'sh apply.sh --flash'           ... and write it to the boot partition (then reboot yourself)
#   su -c 'sh apply.sh --image boot.img'  patch a boot image file instead of the partition (test)
#   su -c 'sh apply.sh --force'           allow a kernel whose md5 is not the known one
#
# Needs Magisk's magiskboot (/data/adb/magisk/magiskboot) and hexpatch.txt next to this script.
# Output and the backup of the original boot: /data/local/tmp/ct07-flashlight/
set -e

DIR=$(cd "$(dirname "$0")" && pwd)
MB=${MAGISKBOOT:-/data/adb/magisk/magiskboot}
BOOT=/dev/block/platform/mtk-msdc.0/11230000.msdc0/by-name/boot
OUT=/data/local/tmp/ct07-flashlight
KERNEL_ORIG=5d0cc04cb30c12a083c474d8a310b38d      # 4PDA lineage-14.1-CT07 kernel, decompressed
KERNEL_PATCHED=ec56855c224a1e6aa11992d720ca74a4   # the same with this patch

FLASH=0; FORCE=0; IMAGE=
while [ $# -gt 0 ]; do
    case "$1" in
        --flash) FLASH=1 ;;
        --force) FORCE=1 ;;
        --image) shift; IMAGE=$1 ;;
        *) echo "unknown option: $1"; exit 2 ;;
    esac
    shift
done

die() { echo "ERROR: $*"; exit 1; }
[ "$(id -u)" = 0 ] || die "run as root: su -c 'sh $0'"
[ -x "$MB" ] || die "magiskboot not found at $MB (set MAGISKBOOT=...)"
[ -f "$DIR/hexpatch.txt" ] || die "hexpatch.txt not found next to the script"
[ "$FLASH" = 1 ] && [ -n "$IMAGE" ] && die "--flash only with the boot partition, not with --image"

mkdir -p "$OUT"
rm -rf "$OUT/work"
mkdir "$OUT/work"
cd "$OUT/work"

# read the input into a temporary file; it becomes the rollback backup only if its kernel is unpatched
IN=../boot-input.img
if [ -n "$IMAGE" ]; then
    cp "$IMAGE" $IN
else
    [ -e "$BOOT" ] || die "boot partition $BOOT not found"
    dd if="$BOOT" of=$IN bs=1048576 2>/dev/null
fi

"$MB" unpack $IN >/dev/null 2>&1 || die "magiskboot unpack failed"
[ -f kernel ] || die "no kernel in the boot image"
K=$(md5sum kernel | cut -d' ' -f1)
echo "kernel md5: $K"
if [ "$K" = "$KERNEL_PATCHED" ]; then
    rm -f $IN
    cd ..
    rm -rf work
    echo "This kernel is already patched, nothing to do."
    exit 0
fi
if [ "$K" != "$KERNEL_ORIG" ]; then
    if [ "$FORCE" != 1 ]; then
        rm -f $IN
        die "unknown kernel (expected $KERNEL_ORIG). Addresses may differ; use --force only if you know it is the same build."
    fi
    echo "WARNING: unknown kernel, continuing because of --force"
fi
mv $IN ../boot-orig.img
if [ -z "$IMAGE" ]; then
    echo "boot partition saved: $OUT/boot-orig.img (keep it for rollback)"
fi

while read -r NAME ADDR ORIG NEW; do
    [ -z "$NAME" ] && continue
    case "$NAME" in \#*) continue ;; esac
    "$MB" hexpatch kernel "$ORIG" "$NEW" >/dev/null 2>&1 || die "pattern for $NAME ($ADDR) not found"
    echo "patched $NAME at $ADDR"
done < "$DIR/hexpatch.txt"

K2=$(md5sum kernel | cut -d' ' -f1)
echo "patched kernel md5: $K2"
if [ "$K" = "$KERNEL_ORIG" ] && [ "$K2" != "$KERNEL_PATCHED" ]; then
    die "unexpected result (expected $KERNEL_PATCHED)"
fi

"$MB" repack ../boot-orig.img ../boot-patched.img >/dev/null 2>&1 || die "magiskboot repack failed"
cd ..
rm -rf work
md5sum boot-orig.img boot-patched.img
echo "patched image: $OUT/boot-patched.img"

if [ "$FLASH" = 1 ]; then
    dd if=boot-patched.img of="$BOOT" bs=1048576 2>/dev/null
    sync
    SZ=$(wc -c < boot-patched.img)
    N=$((SZ / 1048576))
    if [ $((N * 1048576)) -eq "$SZ" ]; then
        A=$(md5sum boot-patched.img | cut -d' ' -f1)
        B=$(dd if="$BOOT" bs=1048576 count=$N 2>/dev/null | md5sum | cut -d' ' -f1)
        [ "$A" = "$B" ] || die "readback mismatch! Restore: dd if=$OUT/boot-orig.img of=$BOOT bs=1048576"
        echo "flashed and verified ($A). Reboot to use the new kernel."
    else
        echo "flashed (size not a multiple of 1 MiB, readback skipped). Reboot to use the new kernel."
    fi
    echo "rollback: dd if=$OUT/boot-orig.img of=$BOOT bs=1048576"
else
    echo "not flashed. To flash: sh $0 --flash   (or dd if=$OUT/boot-patched.img of=$BOOT bs=1048576)"
fi
