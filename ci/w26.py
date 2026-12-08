# -*- coding: utf-8 -*-
"""Stage seven: the interface language. an Add button that opens an element library (text layer first), and full
per-element control once the layer is on the card. Reads the screen through uiautomator, taps by
node bounds, and keeps a screenshot of every stage in out/receipt."""
import os
import re
import subprocess
import sys
import time

PKG = 'com.mrabuhaiba.widgets'
OUT = 'out/receipt'


def sh(cmd):
    return subprocess.run(['bash', '-lc', cmd], capture_output=True, text=True).stdout


def dump():
    sh('adb shell uiautomator dump /sdcard/w21.xml >/dev/null 2>&1')
    raw = sh('adb shell cat /sdcard/w21.xml')
    nodes = []
    for tag in re.findall(r'<node[^>]*>', raw):
        tm = re.search(r'text="([^"]*)"', tag)
        bm = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
        if not bm:
            continue
        nodes.append({'t': (tm.group(1) if tm else ''), 'b': tuple(int(x) for x in bm.groups())})
    return nodes


def shot(name):
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    png = subprocess.run(['bash', '-lc', 'adb exec-out screencap -p'], capture_output=True).stdout
    with open(os.path.join(OUT, name + '.png'), 'wb') as f:
        f.write(png)


def tap(x, y):
    sh('adb shell input tap %d %d' % (x, y))


def center(b):
    return ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)


def find(ns, pat):
    rx = re.compile(pat)
    for n in ns:
        if n['t'] and rx.search(n['t']):
            return n
    return None


RESULTS = []


def check(name, cond, extra=''):
    RESULTS.append(cond)
    print('CHECK %s: %s %s' % (name, 'PASS' if cond else 'FAIL', extra), flush=True)


def texts(ns, limit=16):
    return str([n['t'] for n in ns if n['t']][:limit])


SETTINGS = '\u062d\u0633\u0627\u0628\u064a'
LANGROW = '\u0644\u063a\u0629 \u0627\u0644\u0648\u0627\u062c\u0647\u0629'


def tab(ns, name):
    return find(ns, '^' + name + '$')


def main():
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell monkey -p %s -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1' % PKG)
    time.sleep(10)

    ns = dump()
    shot('s23-arabic-home')
    check('the app opens on its Arabic tabs', tab(ns, '\u0627\u0644\u0631\u0626\u064a\u0633\u064a\u0629') is not None,
          texts(ns))

    st = tab(ns, SETTINGS)
    check('the settings tab is reachable', st is not None)
    if not st:
        return
    tap(*center(st['b']))
    time.sleep(3)
    ns = dump()
    shot('s23-settings-arabic')
    row = find(ns, '^' + LANGROW + '$')
    check('settings carries an interface-language row', row is not None, texts(ns, 26))
    check('the row shows Arabic while the app is Arabic', find(ns, '^\u0627\u0644\u0639\u0631\u0628\u064a\u0629$') is not None,
          texts(ns, 26))
    if not row:
        return
    tap(*center(row['b']))
    time.sleep(6)
    ns = dump()
    shot('s23-settings-english')
    check('tapping it rebuilds the app in English', tab(ns, 'Home') is not None
          or find(ns, '^Account$') is not None, texts(ns, 26))
    # the switch restarts the app on its first tab, so walk back to the settings screen
    if find(ns, '^Interface language$') is None:
        st = tab(ns, 'Account')
        if st:
            tap(*center(st['b']))
            time.sleep(3)
            ns = dump()
            shot('s23-settings-english')
    check('the settings rows are English', find(ns, '^Interface language$') is not None
          or find(ns, '^Language$') is not None, texts(ns, 26))
    # the row shows the language the app is running in, not the one it would switch to
    check('the language row reads English while the app is English', find(ns, '^English$') is not None,
          texts(ns, 26))
    check('Arabic-Indic digits turned into Latin ones',
          any('0.1' in n['t'] or '4x2' in n['t'] for n in ns),
          str([n['t'] for n in ns if any(ch.isdigit() for ch in n['t'])][:6]))

    st = tab(ns, 'Account')
    if st:
        tap(*center(st['b']))
        time.sleep(3)
        ns = dump()
        shot('s23-settings-english-2')
        check('every settings group heading is English',
              find(ns, '^Appearance$') is not None and find(ns, '^Widget$') is not None, texts(ns, 30))
        for grp in ('^About$', '^Data sources$', '^Permissions$'):
            if find(ns, grp):
                break

    studio = tab(ns, 'Studio')
    check('the studio tab reads English too', studio is not None, texts(ns, 26))
    if studio:
        tap(*center(studio['b']))
        time.sleep(4)
        ns = dump()
        shot('s23-studio-english')
        add = find(ns, '^Add$')
        check('the studio controls are English', add is not None, texts(ns, 24))
        if add:
            tap(*center(add['b']))
            time.sleep(2)
            ns = dump()
            shot('s23-library-english')
            check('the element library is English',
                  find(ns, '^Element library$') is not None, texts(ns, 26))
            check('the library still offers the sound element in English',
                  find(ns, '^Sound$') is not None and find(ns, '^Add sound$') is not None, texts(ns, 26))
            close = find(ns, '^\u2715$')
            if close:
                tap(*center(close['b']))
                time.sleep(1.5)

    # back to Arabic from the settings tab
    ns = dump()
    st = tab(ns, 'Account')
    if st:
        tap(*center(st['b']))
        time.sleep(3)
        ns = dump()
        row = find(ns, '^Interface language$')
        if row:
            tap(*center(row['b']))
            time.sleep(6)
            ns = dump()
            shot('s23-back-to-arabic')
            check('switching back restores the Arabic screens',
                  tab(ns, '\u0627\u0644\u0631\u0626\u064a\u0633\u064a\u0629') is not None, texts(ns, 26))
        else:
            check('switching back restores the Arabic screens', False, 'no language row in English settings')

    ok = sum(1 for v in RESULTS if v)
    print('LANGUAGE SUMMARY %d/%d passed' % (ok, len(RESULTS)), flush=True)


try:
    main()
except Exception:
    import traceback
    print(traceback.format_exc(), flush=True)
