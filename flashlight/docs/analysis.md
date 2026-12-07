# Разбор: почему не горел фонарик и как устроен патч

Хронология диагностики на CT07 (LineageOS 14.1, 2026-12-07) и все найденные детали.

## 1. Симптом

KeyTorch (Camera1: `Camera.open(0)` → `setFlashMode(FLASH_MODE_TORCH)`) включает фонарик без исключений,
`dumpsys media.camera` показывает у клиента `flash-mode: torch`, `flash-mode-values: off,on,auto,red-eye,torch`,
CameraService сообщает `Torch status ... newStatus=0/1`. Светодиод не горит. На стоке то же приложение работало.

## 2. Камера в порядке, драйвер молчит

- HAL камеры: MediaTek, `Camera module API 0x204`, устройства HAL1 (`Device version 0x100`).
- Узлы ядра: `/dev/kd_camera_flashlight` (239,0), `/dev/kd_camera_hw`. Платформенный драйвер `kd_camera_flashlight` есть.
- В `/sys/class/leds` только подсветка экрана и клавиш.

## 3. Сравнение ядер

Строки, связанные со вспышкой, в стоковом ядре (3.18.19, `shen@shen-All-Series`, 2018) и в Lineage
(3.18.140+, `nomorecoolnicknames@ct07`):

- В стоке есть GPIO-драйвер: `flashlight_gpio_set`, `flashlight_pinctrl`, состояния pinctrl
  `torch_high/low`, `flash_high/low`, `hwen_high/low`, `FLASHLIGHT_PIN_TORCH/FLASH`, `compatible`
  `mediatek,mt6735-flashlight`, логи `[FL_Init] FL_Enable, g_duty=%d`, `set FLASHLIGHT_PIN_TORCH fail`.
- В Lineage ничего этого нет, есть только `constant_flashlight_*` и пустые `strobe_*` / `sub_strobe_*`.

Device tree у Lineage прежний (`/proc/device-tree/flashlight`):

```
compatible    = "mediatek,mt6735-flashlight"
pinctrl-names = hwen_high hwen_low torch_high torch_low flash_high flash_low flash_led_high
                flash_led_low flash_pwm sub_flashlight_en_high sub_flashlight_en_low
status        = "okay"
```

По phandle из DTB (декомпилирован `dtc`): `main_torch1` → `pins = <0x1500>` (GPIO 21, mode 0, `output-high`),
`main_flash1` → `pins = <0x3b00>` (GPIO 59). Кодировка MediaTek: `pins = (gpio << 8) | mode`.

## 4. Что делает драйвер Lineage

`/proc/kallsyms` (root, `echo 0 > /proc/sys/kernel/kptr_restrict`, потом вернуть 2) и дизассемблирование
распакованного Image (база `0xc0008000`, `llvm-objdump --triple=armv7`):

| Символ | Адрес | Что делает |
|---|---|---|
| `flashlight_ioctl` (ядро kd_flashlight) | `0xc0456200` | копирует из user `{sensorDev, strobeId, arg}` (12 байт), выбирает драйвер, зовёт его `ioctl(cmd, arg)` |
| `strobeInit_main_sid2_part1` + `constant_flashlight_*` | `0xc0456b48..0xc0457164` | пустышка: только `pr_debug` |
| I2C probe/запись регистров | `0xc0457198`, `0xc0457238` | `i2c_smbus_write_byte_data` |
| `FL_Enable` | `0xc0457300` | пишет регистры 0x09 (ток) и 0x0A (режим) микросхемы |
| `FL_Disable` | `0xc045740c` | регистр 0x0A = 0 |
| `constant_flashlight_ioctl` | `0xc045744c` | `0x64` таймаут, `0x6e` duty, `0x73` ON/OFF → `FL_Enable` / `FL_Disable` |
| `FL_Init` | `0xc04575e4` | регистры 0x0A=0, 0x08=0x47, 0x09=0x35, чтение 0x00 |
| `constant_flashlight_open` | `0xc04576e4` | при первом открытии `FL_Init` + hrtimer таймаута |
| `constantFlashlightInit` | `0xc0457744` | отдаёт таблицу `{open, release, ioctl}` = `0xc0ce5be8` |
| `mt_set_gpio_mode/dir/out` | `0xc036a808 / 0xc0369b10 / 0xc036a590` | GPIO API MediaTek |

Ядро выбирает `constantFlashlightInit` для основной камеры (`sensorDev=1, strobeId=1, partId=1`) в обработчике
`FLASHLIGHTIOC_X_SET_DRIVER` (`0xc004531e`).

Подтверждение в журнале ядра при включении фонарика:

```
[Binder:340_3]ERROR,502: id=2,addr: 63, transfer error
[Binder:340_3]ERROR,508: I2C_ACKERR
[I2C]SLAVE_ADDR=c6 ...
```

## 5. Стоковая логика

В стоковом ядре `FL_Enable` нашёлся по ссылке на строку `[FL_Init] FL_Enable, g_duty=%d` (`0xc04a56e4`):

```
if (g_duty == 0) {
    flashlight_gpio_set(FLASHLIGHT_PIN_FLASH, 0);   // pin id 2
    flashlight_gpio_set(FLASHLIGHT_PIN_TORCH, 1);   // pin id 1
} else {
    printk(...);   // только лог
}
```

`FL_Disable` (`0xc04a5844`) сбрасывает оба пина. Патч повторяет ветку `g_duty == 0` для любого duty.

## 6. Патч

`src/patch.S` линкуется `ld.lld` прямо по адресам функций (`--section-start`) с адресами GPIO API (`--defsym`):

```
c0457300 <fl_enable>:   set_pin(GPIO59|F, 0); set_pin(GPIO21|F, 1); return 0
c045732c <fl_off>:      set_pin(GPIO21|F, 0); set_pin(GPIO59|F, 0); return 0
c0457358 <set_pin>:     mt_set_gpio_mode(p, 0); mt_set_gpio_dir(p, 1); mt_set_gpio_out(p, v)
c045740c (FL_Disable):  b fl_off
c04575e4 (FL_Init):     b fl_off
```

- `F = 0x80000000`: `mt_gpio_pin_decrypt` (`0xc036b684`) снимает этот бит; без него печатает ошибку и `dump_stack`, хотя пин
  всё равно ставится. Константы `0x80000015` и `0x8000003b` кодируются как непосредственные значения ARM.
- Новый `FL_Enable` занимает 0x90 из 0x104 байт старого. Остаток старого кода не используется: на него никто не прыгает.
- Кадр стека — APCS (`push {.., r11, r12, lr, pc}`), как во всём ядре, поэтому backtrace в oops остаётся читаемым.
- `FL_Enable` вызывается из ioctl (контекст процесса), `FL_Disable` ещё и из workqueue по таймауту. `mt_set_gpio_*` берут
  spinlock и не спят — это безопасно в обоих случаях.

## 7. Сборка образа

boot у CT07: Android boot v0, page 2048, zImage с gzip внутри и DTB в конце, ramdisk gzip (там Magisk).
`magiskboot` правильно упаковывает zImage: дополняет сжатые данные нулями до прежнего размера и оставляет ISIZE
(размер распакованного ядра) на старом месте в конце piggy, откуда его читает распаковщик. `tools/verify_boot.py`
это проверяет.

Патч накладывается через `magiskboot hexpatch` с шаблонами, уникальными в Image (`gen_hexpatch.py` расширяет шаблон,
пока он не станет уникальным).

## 8. Грабли

1. **Неверные подписи в `/sys/devices/soc/0.pinctrl/mt_gpio`.** Заголовок `[MODE] [DIR] [DOUT] [DIN] ...`
   не соответствует значениям: по нему GPIO21 «оставался 0», когда уже горел. Из-за этого первая проверка после
   прошивки выглядела как провал, и я начал искать причину в HAL (превью камеры, strace). Верный источник —
   `/sys/devices/virtual/misc/mtgpio/pin`, колонки `MODE PULL_SEL DIN DOUT PULL_EN DIR IES SMT`.
2. **Превью для torch не нужно.** На время проверки KeyTorch держал камеру с невидимым превью: казалось, что HAL MediaTek
   применяет torch только при превью. strace показал, что HAL и так шлёт `SET_ONOFF`, и без превью всё работает,
   поэтому правка KeyTorch откачена.
3. HAL шлёт ioctl с указателем на структуру `{sensorDev, strobeId, arg}`, а драйвер получает уже `arg`.
   Последовательность при включении: `SET_DRIVER (0x1e)`, `ONOFF(0)` ×4, `SET_DUTY (0x6e)`, `SET_TIME_OUT (0x64)`,
   `0x83`/`0x82` (драйвер отвечает EPERM, это нормально), `ONOFF(1)`.
4. `dmesg` на CT07 хранит всего ~30 минут: проверяй сразу после действия.
5. Magisk из TWRP на этом телефоне не ставится (`magiskboot`: Illegal instruction под ядром TWRP), поэтому образ
   собирается в Android под root.
