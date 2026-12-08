# Бут-анимация CT07 Key

![превью](preview.gif)

240×320, 30 к/с, 111 кадров PNG в zip без сжатия (`bootanimation.zip`, 1,4 МБ):

| Часть | desc.txt | Что происходит |
|---|---|---|
| `part0` | `c 1 0` | 1,6 с: клавиши 1→9 появляются по очереди со вспышкой, выплывает «CT07 Key» |
| `part1` | `p 0 0` | 1,6 с, по кругу до конца загрузки: огонёк бежит по 1-2-3-6-9-8-7-4, клавиша 5 пульсирует |
| `part2` | `c 1 0` | 0,5 с: загораются все клавиши, всё гаснет |

Части `c` доигрываются до конца, даже когда система уже загрузилась. В памяти кешируются только кадры цикла (~14 МБ текстур).

## Пересборка

```sh
swift make-bootanim.swift /tmp/bootanim [--accent RRGGBB]   # по умолчанию F9BC4B — «Янтарь», тон 80
python3 pack-bootanim.py /tmp/bootanim bootanimation.zip
```

`--splash out.png` вместо каталога рисует один статичный кадр для splash LK (см. [`../splash/`](../splash/)).

Шрифт — системный SF Rounded из macOS, кадры рисует CoreGraphics. Упаковка детерминированная: те же кадры дают тот же zip.

## Поставить без перепрошивки (root, не проверялось)

```sh
adb push bootanimation.zip /sdcard/
adb shell "su -c 'mount -o remount,rw /system && cp /sdcard/bootanimation.zip /system/media/ && chmod 644 /system/media/bootanimation.zip && mount -o remount,ro /system'"
```

Посмотреть анимацию без перезагрузки: `adb shell "su -c 'setprop service.bootanim.exit 0; start bootanim'"`,
остановить: `adb shell "su -c 'setprop service.bootanim.exit 1'"`.
