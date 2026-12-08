# Splash CT07 Key (раздел logo)

![splash](splash.png)

Splash — первая картинка после включения. Её показывает LK из раздела `logo` (`mmcblk0p9`, 8 МиБ), ещё до ядра.
Сток и Lineage показывали зелёное «ANDROID» на белом; теперь кадр в стиле бут-анимации: клавиатура 3×3,
горит «5», надпись «CT07 Key», внизу «LineageOS 14.1».

## Формат

`logo.bin` — стандартный MTK logo: заголовок 512 байт (магия `88 16 88 58`, размер данных, имя `logo`, расширенная
часть на 0x30), затем `count` (39), размер, таблица смещений и zlib-потоки. На CT07 все полноэкранные картинки —
сырые кадры 240×320 BGRA8888 с альфой 255. Картинка 0 — лого LK, 38 — лого ядра (держится до бут-анимации),
в стоке они одинаковые. 1–37 — экран зарядки (батарея, цифры, проценты), их не трогаем.

## Пересборка

```sh
swift ../bootanimation/make-bootanim.swift --splash splash.png [--accent RRGGBB]
python3 mtk-logo.py pack <stock-logo.bin> logo.bin 0=splash.png 38=splash.png
```

`<stock-logo.bin>` — дамп раздела `logo` (`firmware/stock-F1_S1_180716/partitions/logo.bin` в главном репозитории,
md5 `57350ef2…54db`; Lineage этот раздел не трогает). Упаковщик сохраняет заголовок и размер раздела; без замен он
собирает стоковый файл байт в байт. `mtk-logo.py info|unpack` показывают и распаковывают картинки.

В zip прошивки `logo.bin` попадает через `make-rom.py … --logo splash/logo.bin`, updater-script пишет его в `mmcblk0p9`.

## Откат

Записать стоковый дамп в раздел: в TWRP `dd if=logo-stock.bin of=/dev/block/mmcblk0p9`, либо из Android под root.
