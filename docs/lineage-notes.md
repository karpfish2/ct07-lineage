# LineageOS 14.1 на CT07: заметки о сборке

Источник: тема 4PDA 1122859, пункт «Lineage 14.1» — `lineage-14.1-CT07-MINIMAL-signed.zip`
(`cm_ct07-userdebug 7.1.2 NJH47F`, собрана из исходников, device/bird/ct07, ядро `3.18.140+`).
Авторство спорное: в теме писали, что выложивший сборку присвоил чужую работу
(судя по всему, автор TWRP и Lineage — progressnoize).

## Что делает `scripts/los-make-zip.py`

- Кладёт 17 Key-приложений в `/system/priv-app/<Name>/`, TT9 — в `/system/app/TT9`.
- Если в APK есть нативные `.so`, распаковывает их в `<App>/lib/arm/`: на Android 7 PackageManager
  не извлекает нативные библиотеки для системных приложений. В текущем наборе таких APK нет.
- Удаляет дубли Lineage: `MonoLaunch`, `Contacts`, `DeskClock`, `Calendar`, `ExactCalculator`,
  `Eleven`, `Gallery2`, `Recorder`, `Jelly`, `Camera2`, `TraditionalT9`.
- `Dialer` и `Messaging` оставлены: экстренные вызовы, запасной InCallUI, сотовое вещание.
- Подписи zip удалены: TWRP не проверяет подпись по умолчанию.
- Флаги (с v1.3): `--bootanim` кладёт свою анимацию в `/system/media/`, `--logo` пишет splash в раздел `logo` (`mmcblk0p9`).
- Перед «Patching system image» печатает ASCII-баннер CT07 Key (консоль TWRP на CT07 — DroidSansMono 10 px, ~35 колонок;
  в edify-строках `\\` работает).
- Удаляет `/system/addon.d/99-magisk.sh` до backuptool: иначе при установке поверх системы с Magisk его addon.d
  запускается в фоне, не может пропатчить boot под ядром TWRP и отмонтирует `/system` посреди распаковки
  Key-приложений. Ошибка `package_extract_dir` теперь прерывает установку (раньше скрипт молча «успевал»).
- Патчит `system` (`mmcblk0p20`), `boot` (`p7`) и с `--logo` — `logo` (`p9`); `nvram`, `lk`, модем не трогает.
  `assert` принимает `ct07` и `bd6737t_35g_a_m0`.

## Что проверено

- Скан образа system на закладки стока (`libhero*`, adups, coooie, FOTA, IP из темы): чисто.
  Единственное совпадение — `hshh.org` в вендорной `libdrmmtkwhitelist.so` MTK DRM,
  побайтно та же, что на стоке.
- Свои приложения Lineage: `MonoLaunch`, `CT07KeyMouse` (priv-app, «режим мыши» по
  `mouse_support_list`, без сети), `CTSwap`, `Recents`. Сети и `exec` в них нет.
- Встроенная `TraditionalT9` — неофициальная сборка (versionCode 1) — заменена официальной
  TT9 v60.0 full.
- **Ramdisk:** `ro.adb.secure=0`, `ro.debuggable=1`, `androidboot.selinux=permissive`.
  adb без подтверждения ключа, `adb root` доступен после `setprop persist.sys.root_access 2` —
  кто угодно с кабелем получает root. Это осознанная плата за отладку.
- Раскладка `mtk-kpd.kl` совпадает со стоком: левая софт = MENU, правая = BACK,
  красная = ENDCALL+WAKE (`end_button_behavior=3`).

## Установка

1. TWRP 3.7.0_9 на CT07, `adb reboot recovery`.
2. `adb push lineage-14.1-CT07-Key-flash.zip /sdcard/`.
3. В TWRP: Wipe → Data / Cache / Dalvik; Install → zip; reboot.
4. После первой загрузки: `python3 scripts/los-firstboot.py 4`.

Первый запуск около 85 секунд. Magisk уже в boot, KeyMagisk — в системе.
Root для KeyMagisk выдаётся в самом KeyMagisk или через `magisk --sqlite`.
Экран блокировки — KeyLock: системный keyguard отключается, при выключении экрана
появляются часы, пропущенные, SMS, ОЗУ и заряд; разблокировка — удержанием `*`.
С v1.4 на блокировке есть карточка «Сейчас играет» и управление музыкой кнопками 4/5/6.

## Откат

- Патч фонарика: `ct07-lineage-flashlight-uninstall-v1.zip` в TWRP.
- Полный откат на сток: TWRP + записать стоковые `system.bin` и boot из дампа
  (`firmware/stock-F1_S1_180716/` в главном репозитории), затем `userdata`.
- Если не стартует TWRP — mtkclient в режиме BROM, см. `firmware/stock-F1_S1_180716/README.md`
  главного репозитория.
