#!/bin/bash
# Build the CT07 flashlight kernel patch.
#
#   tools/build.sh                 assemble + link -> build/patch.elf, build/patch.lst, build/fltest
#   tools/build.sh <boot.img>      ... and regenerate phone/hexpatch.txt from that boot image's kernel
#
# Needs the Android NDK (clang, ld.lld, llvm-objdump) and python3.
# NDK: $ANDROID_NDK, else the newest one in ~/Library/Android/sdk/ndk or ~/Android/Sdk/ndk.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
B="$ROOT/build"
mkdir -p "$B"

NDK="${ANDROID_NDK:-}"
if [ -z "$NDK" ]; then
    for d in "$HOME/Library/Android/sdk/ndk" "$HOME/Android/Sdk/ndk"; do
        if [ -d "$d" ]; then NDK="$d/$(ls "$d" | sort -V | tail -1)"; break; fi
    done
fi
BIN="$(ls -d "$NDK"/toolchains/llvm/prebuilt/*/bin 2>/dev/null | head -1)"
[ -x "$BIN/clang" ] || { echo "NDK not found; set ANDROID_NDK" >&2; exit 1; }

# Addresses in the 4PDA lineage-14.1-CT07 kernel (3.18.140+, Image md5 5d0cc04cb30c12a083c474d8a310b38d),
# from /proc/kallsyms (root, kptr_restrict=0). Different kernel -> different addresses.
FL_ENABLE=0xc0457300     # FL_Enable  (static, leds_strobe.c)
FL_DISABLE=0xc045740c    # FL_Disable
FL_INIT=0xc04575e4       # FL_Init
MT_SET_GPIO_MODE=0xc036a808
MT_SET_GPIO_DIR=0xc0369b10
MT_SET_GPIO_OUT=0xc036a590

# "use of PC in the list is deprecated" warnings are expected: the kernel uses the same APCS frame push
"$BIN/clang" --target=armv7a-linux-androideabi23 -c "$ROOT/src/patch.S" -o "$B/patch.o"
"$BIN/ld.lld" -m armelf --no-dynamic-linker -e 0 \
    --section-start=.p_enable=$FL_ENABLE \
    --section-start=.p_disable=$FL_DISABLE \
    --section-start=.p_init=$FL_INIT \
    --defsym=mt_set_gpio_mode=$MT_SET_GPIO_MODE \
    --defsym=mt_set_gpio_dir=$MT_SET_GPIO_DIR \
    --defsym=mt_set_gpio_out=$MT_SET_GPIO_OUT \
    "$B/patch.o" -o "$B/patch.elf"
"$BIN/llvm-objdump" -d "$B/patch.elf" > "$B/patch.lst"

# FL_Enable has 0x10c bytes before the next function's literal pool is needed; keep a margin
hex=$("$BIN/llvm-objdump" -h "$B/patch.elf" | awk '$2==".p_enable"{print $3}')
size=$((16#$hex))
[ "$size" -le 260 ] || { echo ".p_enable is $size bytes, does not fit FL_Enable (0x104)" >&2; exit 1; }
echo "patch.elf ok (.p_enable $size bytes), listing: build/patch.lst"

"$BIN/armv7a-linux-androideabi23-clang" -O2 -o "$B/fltest" "$ROOT/phone/fltest.c"
echo "fltest ok: build/fltest"

if [ $# -ge 1 ]; then
    python3 -I "$ROOT/tools/extract_kernel.py" "$1" "$B/kernel"
    python3 -I "$ROOT/tools/gen_hexpatch.py" "$B/kernel.Image" "$B/patch.elf" "$ROOT/phone/hexpatch.txt" "$B/kernel-patched.Image"
    echo "phone/hexpatch.txt regenerated"
fi
