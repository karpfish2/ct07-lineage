# LineageOS 14.1 для Ctyon CT07 — Key-приложения и фонарик

Готовая сборка **LineageOS 14.1 (Android 7.1.2)** для кнопочного смартфона **Ctyon CT07**
(MT6737M, 512 МБ ОЗУ, экран 240×320, без сенсора).

В систему **вшиты Key-приложения**, а в boot — **патч ядра**, после которого фонарик работает
сразу, без отдельных модулей и без Magisk-модулей. Достаточно прошить zip через TWRP.

## Что в сборке

- **17 Key-приложений** в `/system/priv-app`:
  KeyLauncher, KeyPhone, KeySMS, KeyContacts, KeyClock, KeyCalendar, KeyCalc, KeyMusic,
  KeyGallery, KeyFiles, KeyRecorder, KeyBrowser, KeyTorch, KeyGames, KeyCamera, KeyMagisk, KeyLock.
- **KeyGames** — сборник игр в одном APK: 2048, Блоки (тетрис), Змейка, Дино и Flappy Bird,
  с общим экраном выбора и рекордами.
- **KeyLock** — экран блокировки под кнопки вместо системного: красная включает экран, удержание `*`
  разблокирует, остальные кнопки не действуют. На экране часы, дата, пропущенные, новые SMS, свободная ОЗУ и заряд.
  С v1.4 — карточка «Сейчас играет» из любого плеера с MediaSession, кнопки 4/5/6 управляют музыкой
  (пауза, треки, перемотка удержанием).
- **С v1.5** обновлены KeyTorch, KeyGallery, KeyLock и KeyRecorder: исправлены найденные аудитом Critical —
  гонка остановки камеры, зависание при внешнем открытии фото, обход блокировки красной кнопкой и удаление
  активной записи.
- **Traditional T9 v60.0 full** в `/system/app/TT9` — замена неофициальной сборки из Lineage.
- **Magisk 30.7** в boot: root есть сразу после прошивки.
- **Своя бут-анимация** (с v1.3): клавиатура 3×3, клавиши загораются по очереди, по кольцу бежит огонёк,
  внизу надпись «CT07 Key»; цвет — акцент Key-приложений «Янтарь». Генератор — в [`bootanimation/`](bootanimation/).
- **Свой splash** (с v1.3): вместо «ANDROID» на белом при включении — клавиатура и «CT07 Key» в том же стиле.
  Zip пишет раздел `logo` (`mmcblk0p9`); картинки зарядки остаются стоковыми. Подробности — [`splash/`](splash/).
- В TWRP перед записью system установщик рисует ASCII-баннер CT07 Key.
- **Патч ядра для фонарика** в boot: светодиод управляется через GPIO, а не через отсутствующую
  I2C-микросхему. Фонарик загорается в KeyTorch и в любом приложении через Camera API.
- Удалены дубли Lineage: `MonoLaunch`, `Contacts`, `DeskClock`, `Calendar`, `ExactCalculator`,
  `Eleven`, `Gallery2`, `Recorder`, `Jelly`, `Camera2`, `TraditionalT9`.
  Стоковые `Dialer` и `Messaging` оставлены: экстренные вызовы, запасной InCallUI, сотовое вещание.

## Фонарик

На Lineage-ядре драйвер вспышки `constant_flashlight` был собран под I2C-микросхему
(шина 2, адрес 0x63), которой на CT07 нет. Светодиод подключён к GPIO21 (torch) и GPIO59 (flash),
поэтому без патча камера получала `I2C_ACKERR`, а свет не загорался.

Патч заменяет `FL_Enable`, `FL_Disable` и `FL_Init` на GPIO-код. В релизе boot уже пропатчен,
поэтому фонарик работает сразу. Подробности, адреса функций, проверка пинов и откат —
в [`flashlight/README.md`](flashlight/README.md) и [`flashlight/docs/analysis.md`](flashlight/docs/analysis.md).

## Скачать

Релиз: [ct07-lineage v1.5](https://github.com/karpfish2/ct07-lineage/releases/tag/v1.5)

| Файл | Что это |
|---|---|
| `lineage-14.1-CT07-Key-flash.zip` | полная прошивка: LineageOS + Key-приложения + Magisk + патч фонарика |
| `ct07-lineage-flashlight-install-v1.zip` | только патч фонарика для уже установленной Lineage (TWRP) |
| `ct07-lineage-flashlight-uninstall-v1.zip` | откат патча фонарика |
| `SHA256SUMS` | контрольные суммы файлов |

## Установка

Нужен разблокированный CT07 с TWRP 3.7.0_9 (или совместимым).

```sh
adb reboot recovery
adb push lineage-14.1-CT07-Key-flash.zip /sdcard/
# в TWRP: Wipe → Data / Cache / Dalvik, затем Install → zip
adb reboot
```

Первый запуск занимает около 85 секунд. Прошивка ставится на `system` (`mmcblk0p20`), `boot` (`p7`) и `logo` (`p9`, splash),
данные пользователя не трогает, но перед установкой всё равно сделайте бэкап.

Обновить уже установленную сборку можно без вайпа: `twrp install` поверх, данные, root и обновления
Key-приложений остаются. Zip сам удаляет `/system/addon.d/99-magisk.sh`: иначе addon.d Magisk
запускается в фоне, не может перепатчить boot под ядром TWRP и отмонтирует `/system` посреди установки.

После первой загрузки один раз выполните настройку прав и ролей:

```sh
python3 scripts/los-firstboot.py 4
```

Скрипт выставляет акцентный цвет, `end_button_behavior=3`, runtime-права Key-приложений,
KeyPhone как звонилку по умолчанию, KeySMS как SMS-приложение, DeviceAdmin для KeyLauncher,
TT9 как клавиатуру. Он идемпотентен.

## Root и KeyMagisk

В boot уже лежит Magisk 30.7, а в системе — KeyMagisk. После первой загрузки откройте KeyMagisk
и выдайте root самому менеджеру (или добавьте политику через `magisk --sqlite`). Оригинальное
приложение Magisk можно не ставить.

## Важно

- В этой сборке `ro.adb.secure=0`, `ro.debuggable=1` и `selinux=permissive`, а `adb root` доступен
  без подтверждения. **Кто угодно с кабелем получает root.** Это плата за отладку и отсутствие сенсора.
- Патч ядра подходит только для этого ядра Lineage (`3.18.140+`). Для другой сборки адреса функций
  нужно брать из её `/proc/kallsyms`.
- Отдельного режима яркой фотовспышки нет: при любом duty горит фонарик (GPIO21). Таймаут вспышки
  из HAL работает как раньше.
- Обновление/переустановка Magisk или прошивки Lineage перезаписывает boot — патч фонарика нужно
  наложить заново (`ct07-lineage-flashlight-install-v1.zip` или `flashlight/phone/apply.sh`).
- Авторство Lineage-сборки и TWRP для CT07 — тема 4PDA 1122859; см. также
  [`docs/lineage-notes.md`](docs/lineage-notes.md).

## Сборка

Нужны Android NDK (для патча ядра) и Python 3.9+. Готовый zip собирается из
`lineage-14.1-CT07-MINIMAL-signed.zip` и набора APK:

```sh
# apk-dir: KeyLauncher.apk, KeyPhone.apk, ..., KeyGames.apk, TT9.apk
# Собрать каталог с подключённого телефона: python3 scripts/los-make-zip.py pull apk-dir
python3 scripts/make-rom.py \
  lineage-14.1-CT07-MINIMAL-signed.zip \
  apk-dir \
  boot-flash.img \
  lineage-14.1-CT07-Key-flash.zip \
  --bootanim bootanimation/bootanimation.zip \
  --logo splash/logo.bin            # оба флага необязательны
```

Бут-анимация пересобирается так (нужны macOS со `swift` и Python 3):

```sh
swift bootanimation/make-bootanim.swift /tmp/bootanim [--accent F9BC4B]
python3 bootanimation/pack-bootanim.py /tmp/bootanim bootanimation/bootanimation.zip
swift bootanimation/make-bootanim.swift --splash splash/splash.png
python3 splash/mtk-logo.py pack <stock-logo.bin> splash/logo.bin 0=splash/splash.png 38=splash/splash.png
```

Готовый `lineage-14.1-CT07-Key-flash.zip` в релизе уже содержит пропатченный boot.
Скрипт `scripts/ct07-xfer.py` помогает заливать большие zip на телефон кусками по 32 МиБ
(USB на CT07 отваливается каждые 20–60 секунд).

## Ссылки

- Главный репозиторий проекта: https://github.com/karpfish2/ct07
- Все приложения: https://github.com/karpfish2?tab=repositories
- Тема 4PDA: https://4pda.to/forum/index.php?showtopic=1122859
- Патч фонарика: [`flashlight/`](flashlight/)
