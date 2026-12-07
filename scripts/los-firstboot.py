#!/usr/bin/env python3
"""First-boot setup of Key apps on CT07 with Lineage 14.1 (lineage-14.1-CT07-Key.zip).

  python3 -I scripts/los-firstboot.py [accent 0-7]

Bundled apps in /system/priv-app get privileged permissions automatically, but runtime
(dangerous) permissions, roles and appops still have to be set once. Everything here is
idempotent; old values are printed before they change.
"""
import re, subprocess, sys

KEY = ['io.github.keylauncher', 'io.github.keyphone', 'io.github.keysms', 'io.github.keycontacts',
       'io.github.keyclock', 'io.github.keycal', 'io.github.keycalc', 'io.github.keymusic',
       'io.github.keygallery', 'io.github.keyfiles', 'io.github.keyrec', 'io.github.keybrowser',
       'io.github.keygram', 'io.github.keyvpn', 'io.github.keytorch', 'io.github.keysnake',
       'io.github.keyblocks', 'io.github.keycamera', 'io.github.keymagisk', 'io.github.keylock',
       'io.github.sspanak.tt9']


def sh(cmd):
    r = subprocess.run(['adb', 'shell', cmd], capture_output=True, text=True)
    return r.stdout.strip()


def put(table, key, value):
    old = sh('settings get %s %s' % (table, key))
    if old != value:
        sh('settings put %s %s %s' % (table, key, value))
    print('%s/%s: %s -> %s' % (table, key, old, value))


def main():
    accent = sys.argv[1] if len(sys.argv) > 1 else '4'
    put('global', 'keyapps_accent', accent)
    # Red key = ENDCALL: go home, and sleep when already home (MonoLaunch used to set this).
    put('system', 'end_button_behavior', '3')

    # Runtime permissions: grant every requested permission that pm accepts (dangerous ones).
    for pkg in KEY:
        dump = sh('dumpsys package %s' % pkg)
        m = re.search(r'requested permissions:\n((?:\s+\S+\n?)+)', dump)
        perms = re.findall(r'android\.permission\.[A-Z_]+', m.group(1)) if m else []
        granted = []
        for p in perms:
            out = sh('pm grant %s %s 2>&1' % (pkg, p))
            if not out:
                granted.append(p.rsplit('.', 1)[1])
        print(pkg, 'granted:', ' '.join(granted) or '-')

    print('dialer:', sh('telecom get-default-dialer'), '->', 'io.github.keyphone')
    sh('telecom set-default-dialer io.github.keyphone')
    put('secure', 'sms_default_application', 'io.github.keysms')
    sh('appops set io.github.keysms WRITE_SMS allow')
    sh('appops set io.github.keylock WRITE_SETTINGS allow')
    sh('appops set io.github.keymusic WRITE_SETTINGS allow')
    sh('appops set io.github.keyvpn ACTIVATE_VPN allow')
    sh('appops set io.github.keygram ACTIVATE_VPN allow')
    print(sh('dpm set-active-admin io.github.keylauncher/.LockAdmin 2>&1'))

    ime = [l for l in sh('ime list -a -s').split() if l.startswith('io.github.sspanak.tt9/')]
    if ime:
        sh('ime enable %s' % ime[0])
        sh('ime set %s' % ime[0])
        print('ime:', ime[0])
    else:
        print('TT9 IME not found')

    home = sh('cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME')
    print('home resolves to:', home.splitlines()[-1] if home else '?')
    print('mouse_support_list:', sh('settings get global mouse_support_list'))


if __name__ == '__main__':
    main()
