#!/sbin/sh
# Test the TWRP zips on an image FILE inside TWRP (the boot partition is not touched).
# adb push build/zips/*.zip images/boot-orig.img twrp/test-in-twrp.sh /tmp/
# adb shell sh /tmp/test-in-twrp.sh v1
V=${1:-v1}
cd /tmp || exit 1
I=/tmp/ct07-flashlight-install-$V.zip
U=/tmp/ct07-flashlight-uninstall-$V.zip
[ -f "$I" ] || I=/tmp/ct07-lineage-flashlight-install-$V.zip
[ -f "$U" ] || U=/tmp/ct07-lineage-flashlight-uninstall-$V.zip
mkdir -p /tmp/t && cd /tmp/t || exit 1
unzip -o -q "$I" META-INF/com/google/android/update-binary && mv META-INF/com/google/android/update-binary ub-install
unzip -o -q "$U" META-INF/com/google/android/update-binary && mv META-INF/com/google/android/update-binary ub-uninstall
rm -rf META-INF

run() { # name script zip
    echo "=== $1"
    # OUTFD must be a pipe (as in TWRP): a file would be truncated by every ui_print
    (CT07_BOOT=/tmp/t/test.img sh "$2" 3 1 "$3"; echo "ui_print exit=$?") | sed -n 's/^ui_print \(..*\)/  \1/p'
    echo "  test.img md5 $(md5sum /tmp/t/test.img | cut -d' ' -f1)"
}

cp /tmp/boot-orig.img test.img
echo "orig md5 $(md5sum test.img | cut -d' ' -f1)"
run "install on original" ub-install "$I"
run "install again" ub-install "$I"
run "uninstall" ub-uninstall "$U"
run "uninstall again" ub-uninstall "$U"
dd if=/dev/zero of=test.img bs=1048576 count=16 2>/dev/null
run "install on a non-boot image (must fail)" ub-install "$I"
rm -f /tmp/boot-backup-ct07-flashlight-*.img /tmp/t/boot-backup-ct07-flashlight-*.img
cd /tmp && rm -rf /tmp/t
