// Direct test of /dev/kd_camera_flashlight on CT07, bypassing the camera HAL.
// Turns the torch on for <ms> milliseconds and prints GPIO21/59 state around each step.
//
// build: tools/build.sh  (-> build/fltest)
// run:   adb push build/fltest /data/local/tmp/ && adb shell "su -c 'chmod 755 /data/local/tmp/fltest; /data/local/tmp/fltest 1500'"
//
// The MediaTek flashlight core (kd_flashlight) takes a 12-byte struct for every ioctl and
// passes .arg to the selected strobe driver (sensorDev 1 = main camera, strobeId 1 =
// constant_flashlight).
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

struct kd_arg { int sensorDev; int strobeId; int arg; };

#define FLASHLIGHTIOC_X_SET_DRIVER      0xc004531e
#define FLASH_IOC_SET_TIME_OUT_TIME_MS  0x80045364
#define FLASH_IOC_SET_DUTY              0x8004536e
#define FLASH_IOC_SET_ONOFF             0x80045373

static void gpio(const char *tag) {
    // columns: MODE PULL_SEL DIN DOUT PULL_EN DIR IES SMT
    // (the labels in /sys/devices/soc/0.pinctrl/mt_gpio do not match its values)
    char line[256];
    FILE *f = fopen("/sys/devices/virtual/misc/mtgpio/pin", "r");
    if (!f) { perror("mtgpio/pin"); return; }
    while (fgets(line, sizeof line, f)) {
        if (!strncmp(line, " 21:", 4) || !strncmp(line, " 59:", 4)) printf("  %-6s %s", tag, line);
    }
    fclose(f);
}

static int io(int fd, unsigned long cmd, int arg, const char *name) {
    struct kd_arg a = {1, 1, arg};
    int r = ioctl(fd, cmd, &a);
    printf("%-10s arg=%d -> %d%s%s\n", name, arg, r, r < 0 ? " " : "", r < 0 ? strerror(errno) : "");
    return r;
}

int main(int argc, char **argv) {
    int ms = argc > 1 ? atoi(argv[1]) : 1500;
    int fd = open("/dev/kd_camera_flashlight", O_RDWR);
    if (fd < 0) { perror("open /dev/kd_camera_flashlight"); return 1; }
    gpio("start");
    io(fd, FLASHLIGHTIOC_X_SET_DRIVER, 0, "SET_DRIVER");
    io(fd, FLASH_IOC_SET_DUTY, 0, "SET_DUTY");
    io(fd, FLASH_IOC_SET_TIME_OUT_TIME_MS, 0, "SET_TMO");
    io(fd, FLASH_IOC_SET_ONOFF, 1, "ON");
    gpio("on");
    usleep(ms * 1000);
    io(fd, FLASH_IOC_SET_ONOFF, 0, "OFF");
    gpio("off");
    close(fd);
    return 0;
}
