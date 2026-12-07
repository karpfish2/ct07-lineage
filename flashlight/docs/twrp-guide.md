# Гайд: как поставить патч фонарика через TWRP

Пошаговая инструкция для Ctyon CT07 с LineageOS 14.1 (сборка с 4PDA). Компьютер нужен только для того,
чтобы положить zip на телефон и запустить установку. Займёт минут пять.

## Что понадобится

- **Ctyon CT07** с прошивкой **lineage-14.1-CT07** с 4PDA и **TWRP** в разделе recovery.
- Компьютер с **adb** (Android Platform Tools) и USB-кабель.
- Файл **`ct07-lineage-flashlight-install-v1.zip`** (из папки `dist/` или из релиза).
  Для отката понадобится `ct07-lineage-flashlight-uninstall-v1.zip`.

Magisk не нужен: если он стоит, патч его не трогает, root остаётся.

Проверьте контрольную сумму скачанного файла (необязательно, но полезно):

```sh
md5sum ct07-lineage-flashlight-install-v1.zip      # macOS: md5 ct07-lineage-flashlight-install-v1.zip
# должно быть 53fb342f531fb007fb77652d9a3fed5d
```

## Что делает zip

1. Находит раздел boot и проверяет, что в нём именно ядро этой сборки Lineage (по md5).
   Если ядро другое, zip останавливается и **ничего не пишет**.
2. Сохраняет копию всего раздела boot (`boot-backup-ct07-flashlight-<дата>.img`) рядом с zip.
3. Записывает поверх только ядро (около 6 МБ сразу после заголовка boot) и проверяет записанное по md5.
   Ramdisk, Magisk и остальное не меняются.
4. Если патч уже стоит, пишет «already installed» и ничего не делает. Запускать повторно безопасно.

## Шаг 1. Загрузиться в TWRP

Телефон включён, отладка по USB разрешена, кабель подключён:

```sh
adb reboot recovery
```

Подождите, пока появится TWRP (около 15 секунд), и проверьте, что adb видит recovery:

```sh
adb devices
# 0123456789ABCDEF    recovery
```

## Шаг 2. Положить zip на телефон

SD-карта на CT07 обычно отформатирована как внутренняя память, и TWRP её не видит.
Поэтому zip проще всего передать через adb прямо в TWRP:

```sh
adb push ct07-lineage-flashlight-install-v1.zip /sdcard/
```

(`/sdcard` в TWRP — это внутренняя память телефона, `/data/media/0`. Туда же zip положит бэкап boot.)

## Шаг 3. Установить

**Вариант А — командой (удобнее всего на CT07: экран не сенсорный):**

```sh
adb shell twrp install /sdcard/ct07-lineage-flashlight-install-v1.zip
```

**Вариант Б — из меню TWRP**, если вы им управляете: **Install** → выбрать
`ct07-lineage-flashlight-install-v1.zip` → **Swipe to confirm Flash**.

В обоих случаях в конце должно быть:

```
CT07 Lineage 14.1 flashlight patch v1
Install: torch on GPIO21 instead of the absent I2C chip
boot: /dev/block/platform/mtk-msdc.0/by-name/boot
kernel md5: 5d4129d6dd939d2e094e98eee4def248
backup: /sdcard/boot-backup-ct07-flashlight-....img
writing kernel ...
verified: a8ea9c14274de7fa3c9519950b699b4d
Flashlight patch installed.
Reboot to system.
```

Если вместо этого `ERROR: unknown kernel`, значит у вас другая сборка ядра. Zip ничего не записал, патч к ней не подходит.

## Шаг 4. Перезагрузиться

```sh
adb reboot
```

(или **Reboot → System** в меню TWRP).

## Шаг 5. Проверить

Включите фонарик в любом приложении-фонарике (например, KeyTorch): задний светодиод должен загореться.

Проверка с компьютера (нужен root):

```sh
adb shell "su -c 'grep -E \"^ *21:\" /sys/devices/virtual/misc/mtgpio/pin'"
#  21:00111110  — фонарик горит
#  21:00001110  — выключен
```

## Как удалить патч

То же самое, но с uninstall-zip:

```sh
adb reboot recovery
adb push ct07-lineage-flashlight-uninstall-v1.zip /sdcard/
adb shell twrp install /sdcard/ct07-lineage-flashlight-uninstall-v1.zip
adb reboot
```

Он вернёт исходное ядро Lineage (тоже с проверкой md5 до и после записи). Можно вместо этого записать бэкап
из шага 3: в TWRP **Install → Install Image → boot-backup-…img → Boot**, или
`adb shell dd if=/sdcard/boot-backup-ct07-flashlight-<дата>.img of=/dev/block/platform/mtk-msdc.0/by-name/boot`.

## Когда патч надо ставить заново

Патч живёт в разделе boot. Он пропадает, если boot перезаписан:

- прошили zip Lineage заново или обновили его;
- обновили или переустановили Magisk (Magisk пересобирает boot);
- восстановили boot из бэкапа TWRP, сделанного до патча, или через «Восстановить образы» в Magisk.

Тогда просто повторите шаги 1–4. Если Magisk обновлялся, сначала обновите его, потом ставьте патч:
zip поставится поверх нового boot, если ядро в нём то же.

## Если что-то пошло не так

- **Ошибка при записи.** Zip сам проверяет результат и при несовпадении восстанавливает boot из бэкапа.
- **Телефон не загружается** (на проверенных сборках такого не было). Зайдите в TWRP и запишите бэкап
  `boot-backup-…img` в раздел Boot или прошейте uninstall-zip. Если TWRP не открывается, остаётся
  BROM/mtkclient: записать бэкап в раздел boot.
- **Фонарик не горит, а zip сказал «installed».** Проверьте пин (шаг 5). Если пин в 1, а света нет, проблема
  в железе. Если пин в 0, пришлите вывод `adb shell su -c dmesg` после попытки включения.
