# Фонарик для Ctyon CT07 на LineageOS 14.1

Патч ядра, после которого на кнопочном телефоне **Ctyon CT07** (MT6737M) с прошивкой
**LineageOS 14.1** (сборка `lineage-14.1-CT07-MINIMAL` с 4PDA, ядро `3.18.140+`) работает задний светодиод:
фонарик через Camera API (Camera1 `FLASH_MODE_TORCH`, `CameraManager.setTorchMode`), то есть в любом приложении-фонарике.

Проверено на телефоне 2026-12-07 с KeyTorch и прямым ioctl: свет загорается и гаснет, ошибок I2C в журнале ядра
больше нет. Вспышка при фотосъёмке идёт через тот же драйвер, но отдельно не проверялась.

## В чём была проблема

На стоковой прошивке (Android 6, ядро 3.18.19) фонарик работал, а на Lineage — нет: приложения «включали» его без ошибок,
но светодиод не загорался.

Ядро Lineage собрано с драйвером вспышки `constant_flashlight` (`leds_strobe.c`) для **микросхемы-драйвера светодиода
на шине I2C** (шина 2, адрес 0x63, регистры 0x08/0x09/0x0A — похоже на LM3642). На CT07 такой микросхемы нет:
светодиод подключён к двум **GPIO**, и стоковое ядро управляло ими своим драйвером. Каждая попытка включить фонарик
заканчивалась в журнале ядра так:

```
ERROR,502: id=2,addr: 63, transfer error
ERROR,508: I2C_ACKERR
```

При этом описание пинов в device tree у Lineage осталось (узел `flashlight`, `compatible = "mediatek,mt6735-flashlight"`):

| Состояние pinctrl | GPIO | Назначение |
|---|---|---|
| `main_torch1/0` (`pins = <0x1500>`) | **21** | фонарик (torch) |
| `main_flash1/0` (`pins = <0x3b00>`) | **59** | вспышка (flash) |

Исходников этого ядра нет, а модули оно не поддерживает (`/proc/modules` отсутствует). Поэтому драйвер исправлен
**бинарным патчем** прямо в образе ядра.

## Что делает патч

Заменяет три функции драйвера `constant_flashlight` кодом на ассемблере ARM ([`src/patch.S`](src/patch.S)).
Логика повторяет стоковый драйвер, разобранный из стокового ядра:

| Функция | Адрес | Было | Стало |
|---|---|---|---|
| `FL_Enable` | `0xc0457300` | запись в регистры I2C-микросхемы | GPIO59 = 0, GPIO21 = 1 |
| `FL_Disable` | `0xc045740c` | регистр 0x0A = 0 по I2C | оба пина в 0 |
| `FL_Init` | `0xc04575e4` | инициализация микросхемы по I2C | оба пина в 0 (выходы) |

Пины переключаются функциями ядра MediaTek `mt_set_gpio_mode/dir/out()`, номер пина передаётся с флагом `0x80000000`.
Всего изменено 127 байт распакованного ядра. Ramdisk (вместе с Magisk), device tree и заголовок образа не меняются.

Подробный разбор (дизассемблирование, ioctl, strace, грабли) — в [`docs/analysis.md`](docs/analysis.md).

## Установка через TWRP (проще всего)

Готовый zip: `ct07-lineage-flashlight-install-v1.zip` в релизе (откат: `...-uninstall-v1.zip`).
Пошаговый гайд: **[`docs/twrp-guide.md`](docs/twrp-guide.md)**. Коротко:

```sh
adb reboot recovery
adb push ct07-lineage-flashlight-install-v1.zip /sdcard/
adb shell twrp install /sdcard/ct07-lineage-flashlight-install-v1.zip    # или Install в меню TWRP
adb reboot
```

Zip ничего не распаковывает (`magiskboot` под ядром TWRP на CT07 падает). Он проверяет md5 области ядра в разделе boot
(3002 страницы по 2048 байт после заголовка) и записывает на её место пропатченное ядро, затем сверяет записанное.
Ramdisk и Magisk не трогаются, бэкап boot кладётся рядом с zip. Чужое ядро zip не тронет, повторный запуск ничего не делает.
SHA1-id в заголовке boot не пересчитывается: загрузчик CT07 его не проверяет. Так и было проверено: телефон загрузился
с boot после zip, root и фонарик работают.

Проверено в TWRP 3.7.0_9 на CT07 2026-12-07: установка, повторная установка, откат, отказ на чужом образе,
настоящая запись в раздел boot и загрузка системы после неё.

## Установка на работающем телефоне (root)

Нужно: CT07 с этой сборкой Lineage, **root через Magisk** (нужен `/data/adb/magisk/magiskboot`), adb.

```sh
adb push phone/apply.sh phone/hexpatch.txt /data/local/tmp/
adb shell "su -c 'sh /data/local/tmp/apply.sh'"            # собрать образ и проверить, ничего не прошивая
adb shell "su -c 'sh /data/local/tmp/apply.sh --flash'"    # собрать и записать в boot
adb reboot
```

Что делает `apply.sh` на телефоне:
1. Сохраняет текущий раздел boot в `/data/local/tmp/ct07-flashlight/boot-orig.img` (это и есть бэкап для отката).
2. Распаковывает его через `magiskboot unpack` и проверяет md5 ядра. Чужое ядро скрипт не патчит без `--force`,
   а уже пропатченное просто узнаёт.
3. Накладывает три замены из `hexpatch.txt` (`magiskboot hexpatch`). Каждый шаблон встречается в ядре ровно один раз.
4. Сверяет md5 результата с ожидаемым и упаковывает образ (`magiskboot repack`).
5. С `--flash` пишет образ в boot и сверяет записанное.

Упаковка на телефоне занимает 2–3 минуты (gzip на слабом процессоре).

### Откат

```sh
adb shell "su -c 'dd if=/data/local/tmp/ct07-flashlight/boot-orig.img of=/dev/block/platform/mtk-msdc.0/11230000.msdc0/by-name/boot bs=1048576'"
adb reboot
```

Если телефон вдруг не загрузится: TWRP (recovery) или BROM/mtkclient, затем записать `boot-orig.img` в раздел boot.

### Когда патч слетает

Патч живёт в разделе boot. Его нужно наложить заново после всего, что перезаписывает boot:
обновления или переустановки Magisk, прошивки нового zip Lineage. Просто запустите `apply.sh` ещё раз.

## Проверка

Состояние пинов (колонки `MODE PULL_SEL DIN DOUT PULL_EN DIR IES SMT`):

```sh
adb shell "su -c 'grep -E \"^ *(21|59):\" /sys/devices/virtual/misc/mtgpio/pin'"
#  21:00111110   <- горит (DOUT = 1)
#  21:00001110   <- не горит
```

> Не верьте `/sys/devices/soc/0.pinctrl/mt_gpio`: подписи колонок там не совпадают со значениями,
> и фонарик по нему выглядит выключенным, даже когда горит.

Прямой тест драйвера в обход камеры: `build/fltest` (см. ниже) включает свет на заданное время через ioctl
`/dev/kd_camera_flashlight` и печатает состояние пинов:

```sh
adb push build/fltest /data/local/tmp/
adb shell "su -c 'chmod 755 /data/local/tmp/fltest; /data/local/tmp/fltest 1500'"
```

Посмотреть, что шлёт драйверу камера: `phone/trace-cameraserver.sh` (strace на cameraserver).

## Сборка из исходников

Нужны Android NDK (clang, ld.lld, llvm-objdump) и python3. Для установки собирать ничего не нужно:
готовый `phone/hexpatch.txt` уже лежит в репозитории.

```sh
tools/build.sh                      # build/patch.elf, build/patch.lst (листинг), build/fltest
tools/build.sh images/boot-orig.img # ... и заново сгенерировать phone/hexpatch.txt из ядра этого образа
python3 tools/verify_boot.py images/boot-orig.img images/boot-patched.img build/kernel-patched.Image
python3 tools/make_twrp_zips.py images/boot-orig.img images/boot-patched.img dist v1   # TWRP zip-ы
```

Проверить zip-ы в TWRP, не трогая раздел boot (на копии образа в `/tmp`):

```sh
adb reboot recovery
adb push dist/*.zip images/boot-orig.img twrp/test-in-twrp.sh /tmp/
adb shell sh /tmp/test-in-twrp.sh v1
```

| Файл | Что это |
|---|---|
| `src/patch.S` | новый код трёх функций драйвера |
| `tools/build.sh` | ассемблирует и линкует патч по адресам из `/proc/kallsyms`, собирает `fltest` |
| `tools/extract_kernel.py` | достаёт распакованный `Image` и DTB из boot.img |
| `tools/gen_hexpatch.py` | строит пары «было → стало» для `magiskboot hexpatch`, проверяет уникальность шаблонов |
| `tools/verify_boot.py` | сравнивает исходный и пропатченный boot.img по частям |
| `dist/` | готовые TWRP zip-ы при локальной сборке; в репозитории их нет — берите из релиза |
| `docs/twrp-guide.md` | пошаговый гайд по установке через TWRP |
| `twrp/update-binary.in` | шаблон установщика zip (shell, только dd/md5sum/unzip из TWRP) |
| `twrp/test-in-twrp.sh` | тест обоих zip в TWRP на копии образа |
| `tools/make_twrp_zips.py` | собирает zip-ы из исходного и пропатченного boot.img, проверяет, что отличие только в ядре |
| `phone/apply.sh` | наложение патча на работающем телефоне (magiskboot), опционально прошивка |
| `phone/hexpatch.txt` | готовые замены для ядра с md5 `5d0cc04cb30c12a083c474d8a310b38d` |
| `phone/fltest.c` | прямой тест ioctl драйвера вспышки |
| `phone/trace-cameraserver.sh` | strace ioctl, которые cameraserver шлёт драйверу вспышки |
| `docs/analysis.md` | как искали причину и как устроен патч |
| `images/` | `boot-orig.img` и `boot-patched.img` с телефона (не в git: там ядро Lineage и Magisk; нужны для локальной сборки zip) |

Адреса функций годятся только для этого ядра (`Linux version 3.18.140+ (nomorecoolnicknames@ct07)`,
md5 распакованного Image `5d0cc04c…d38d`). Для другой сборки их нужно взять из её `/proc/kallsyms`
и поправить в `tools/build.sh`.

## Контрольные суммы (md5)

| Что | md5 |
|---|---|
| ядро Lineage, распакованное | `5d0cc04cb30c12a083c474d8a310b38d` |
| то же с патчем | `ec56855c224a1e6aa11992d720ca74a4` |
| `images/boot-orig.img` (Lineage + Magisk 30.7, раздел boot целиком) | `13ca0611ba46d6e3e38c9649f2d285d5` |
| `images/boot-patched.img` (собран `apply.sh`/magiskboot, id пересчитан) | `b5f7c30112d49cb46a18f0bbbee53983` |
| `boot-orig.img` после TWRP zip (тот же boot, старый id) | `8971bc298919b5b62011e03753e0787b` |
| область ядра (3002 страницы после заголовка), исходная | `5d4129d6dd939d2e094e98eee4def248` |
| то же с патчем | `a8ea9c14274de7fa3c9519950b699b4d` |
| `ct07-lineage-flashlight-install-v1.zip` | `53fb342f531fb007fb77652d9a3fed5d` |
| `ct07-lineage-flashlight-uninstall-v1.zip` | `42ce3682040466d062490072824a6f66` |

## Ограничения

- Отдельного яркого режима вспышки для фото нет: при любой яркости (duty) горит фонарик (GPIO21).
  В стоковом `FL_Enable` ветка duty > 0 только пишет в лог; что сток делал для фотовспышки, не разбиралось.
- Таймаут вспышки из HAL (hrtimer драйвера) работает как раньше: по нему вызывается новый `FL_Disable`.

## Благодарности

- Сборка LineageOS 14.1 и TWRP для CT07 — с форума 4PDA (тема 1122859).
- Magisk (`magiskboot`) — topjohnwu.
