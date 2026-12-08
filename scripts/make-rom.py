#!/usr/bin/env python3
"""Собрать lineage-14.1-CT07-Key-flash.zip:
LineageOS + Key-приложения + boot с Magisk и патчем фонарика (+ своя бут-анимация и splash).

  python3 scripts/make-rom.py <lineage.zip> <apk-dir> <boot-flash.img> <out.zip> [--bootanim F] [--logo F]

--bootanim: bootanimation.zip в /system/media; --logo: образ раздела logo (splash LK), см. splash/.

<apk-dir> — каталог с KeyLauncher.apk, KeyPhone.apk, ..., KeyGames.apk, TT9.apk.
"""
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    pos, extra, rest = [], [], sys.argv[1:]
    while rest:
        a = rest.pop(0)
        if a in ("--bootanim", "--logo") and rest:
            extra += [a, rest.pop(0)]
        elif a.startswith("-"):
            sys.exit(__doc__)
        else:
            pos.append(a)
    if len(pos) != 4:
        sys.exit(__doc__)
    los_zip, apk_dir, boot_img, out_zip = pos
    for p in [los_zip, boot_img] + extra[1::2]:
        if not os.path.isfile(p):
            sys.exit("нет файла: " + p)
    if not os.path.isdir(apk_dir):
        sys.exit("нет каталога APK: " + apk_dir)

    keyed = out_zip + ".keyapps"
    part = out_zip + ".part"
    print("• Key-приложения в system")
    subprocess.run([sys.executable, os.path.join(HERE, "los-make-zip.py"),
                    "build", los_zip, apk_dir, keyed] + extra, check=True)

    print("• заменяю boot.img на патченный")
    boot_data = open(boot_img, "rb").read()
    with zipfile.ZipFile(keyed) as zin, zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zout:
        replaced = False
        for info in zin.infolist():
            if info.filename == "boot.img":
                zout.writestr(info, boot_data)
                replaced = True
            else:
                with zin.open(info) as rf, zout.open(info, "w") as wf:
                    shutil.copyfileobj(rf, wf, 1024 * 1024)
        if not replaced:
            sys.exit("в zip нет boot.img")
    os.replace(part, out_zip)
    os.remove(keyed)
    print("готово:", out_zip, os.path.getsize(out_zip), "байт")


if __name__ == "__main__":
    main()
