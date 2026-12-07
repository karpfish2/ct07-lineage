#!/system/bin/sh
# Trace what cameraserver sends to the flashlight driver while an app turns the torch on/off.
# Runs ON THE PHONE as root; needs /system/xbin/strace (present in the Lineage build).
#
#   su -c 'sh trace-cameraserver.sh [seconds]'
# Turn the torch on and off in any app during the capture window (default 10 s).
# FLASH_IOC_* numbers: 0x1e SET_DRIVER, 0x64 SET_TIME_OUT_TIME_MS, 0x69 SET_STEP,
# 0x6e SET_DUTY, 0x73 SET_ONOFF (each takes a pointer to {sensorDev, strobeId, arg}).
T=${1:-10}
P=$(pidof cameraserver) || { echo "cameraserver not running"; exit 1; }
OUT=/data/local/tmp/cameraserver.strace
rm -f $OUT
echo "tracing cameraserver ($P) for $T s ..."
strace -f -tt -p "$P" -e trace=open,openat,ioctl,close -o $OUT &
S=$!
sleep "$T"
kill $S
sleep 1
FD=$(grep -E 'openat?\(.*kd_camera_flashlight' $OUT | tail -1 | sed -n 's/.*= \([0-9]*\)$/\1/p')
if [ -z "$FD" ]; then
    echo "cameraserver did not open /dev/kd_camera_flashlight in this window"
    exit 0
fi
echo "flashlight fd: $FD"
grep -E "ioctl\($FD, _IOC\([^,]*, 0x53" $OUT
echo "full log: $OUT"
