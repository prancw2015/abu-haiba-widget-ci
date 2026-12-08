# -*- coding: utf-8 -*-
"""Stage eight: the player card. With the permission off the design must not open its editor; the
permission screen writes its four steps in Arabic and English side by side. With it on, the design
opens its editor and the notification listener reads the phone's player. Reads the screen through
uiautomator (text and content description), taps by node bounds, screenshots every stage."""
import os
import re
import subprocess
import time

PKG = 'com.mrabuhaiba.widgets'
OUT = 'out/receipt'
GALLERY = '\u0627\u0644\u0648\u062f\u062c\u062a'                  # الودجت: the design gallery
SETTINGS = '\u062d\u0633\u0627\u0628\u064a'                       # حسابي
PLAYER = '\u0627\u0644\u0645\u0634\u063a\u0651\u0644'             # المشغّل
PERM = '\u0625\u0630\u0646 \u0627\u0644\u0625\u0634\u0639\u0627\u0631\u0627\u062a'   # إذن الإشعارات
OPEN = '\u0627\u0641\u062a\u062d \u0625\u0639\u062f\u0627\u062f\u0627\u062a \u0627\u0644\u0625\u0634\u0639\u0627\u0631\u0627\u062a'
PREVIEW = '^(\u0627\u0644\u0645\u0639\u0627\u064a\u0646\u0629|\u0645\u0639\u0627\u064a\u0646\u0629)$'   # المعاينة أو معاينة: the editor's own label
SIDE_AR = '\u0628\u0627\u0644\u0639\u0631\u0628\u064a'           # بالعربي
OFF = '\u0645\u0642\u0641\u0648\u0644'                            # مقفول
TAB_BAR_Y = 1450


def sh(cmd):
    return subprocess.run(['bash', '-lc', cmd], capture_output=True, text=True).stdout


def dump():
    sh('adb shell uiautomator dump /sdcard/w21.xml >/dev/null 2>&1')
    raw = sh('adb shell cat /sdcard/w21.xml')
    nodes = []
    for tag in re.findall(r'<node[^>]*>', raw):
        tm = re.search(r'text="([^"]*)"', tag)
        dm = re.search(r'content-desc="([^"]*)"', tag)
        bm = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
        if not bm:
            continue
        t = (tm.group(1) if tm else '')
        if not t and dm:
            t = dm.group(1)
        nodes.append({'t': t, 'b': tuple(int(x) for x in bm.groups())})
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


def texts(ns, limit=26):
    return str([n['t'] for n in ns if n['t']][:limit])


def tab(ns, name):
    return find(ns, '^' + name + '$')


def scroll_to(ns, pat, up=False):
    for _ in range(10):
        n = find(ns, pat)
        if n and (up or (n['b'][1] + n['b'][3]) // 2 < TAB_BAR_Y):
            return n, ns
        sh('adb shell input swipe 360 800 360 1300 240' if up else 'adb shell input swipe 360 1150 360 700 240')
        time.sleep(1.0)
        ns = dump()
    n = find(ns, pat)
    return (n if n and (up or (n['b'][1] + n['b'][3]) // 2 < TAB_BAR_Y) else None), ns


def launch():
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell monkey -p %s -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1' % PKG)
    time.sleep(9)


def main():
    # the permission off, the way the phone's own settings leave it
    sh('adb shell settings put secure enabled_notification_listeners ""')
    time.sleep(1)
    print('listeners now: %s' % sh('adb shell settings get secure enabled_notification_listeners').strip(), flush=True)
    launch()

    ns = dump()
    st = tab(ns, SETTINGS)
    check('the settings tab is reachable', st is not None, texts(ns))
    if not st:
        return
    tap(*center(st['b']))
    time.sleep(3)
    ns = dump()
    row, ns = scroll_to(ns, '^' + PERM + '$')
    check('settings carries a row for the notification permission', row is not None, texts(ns))
    check('the row says the permission is off', find(ns, '^' + OFF + '$') is not None, texts(ns))
    if row:
        tap(*center(row['b']))
        time.sleep(3)
        ns = dump()
        shot('s24-permission')
        check('the permission screen opens', find(ns, '^' + PERM + '$') is not None, texts(ns))
        check('the steps are written in Arabic and English side by side',
              find(ns, '^' + SIDE_AR + '$') is not None and find(ns, '^English$') is not None, texts(ns))
        steps = [n['t'] for n in ns if n['t'] and n['t'][0] in ('\u0661', '\u0662', '\u0663', '\u0664', '1', '2', '3', '4')]
        check('all four steps are on the screen', len([x for x in steps if x[0] in '\u0661\u0662\u0663\u0664']) == 4 and any('Come back' in n['t'] for n in ns), str(steps))
        check('the screen carries the button that opens the phone settings', find(ns, '^' + OPEN + '$') is not None,
              texts(ns))

    # with the permission off, the design must not jump straight into its editor
    launch()
    ns = dump()
    g = tab(ns, GALLERY)
    if g:
        tap(*center(g['b']))
        time.sleep(3)
        ns = dump()
    card, ns = scroll_to(ns, '^' + PLAYER + '$')
    check('the gallery carries a player card', card is not None, texts(ns))
    shot('s24-gallery-player')
    if card:
        tap(*center(card['b']))
        time.sleep(3)
        ns = dump()
        check('without the permission the card asks for it instead of opening the editor',
              find(ns, '^' + PERM + '$') is not None and find(ns, PREVIEW) is None, texts(ns))

    # grant it the way the phone's own screen would, then open the design again
    sh('adb shell settings put secure enabled_notification_listeners %s/%s.Media' % (PKG, PKG))
    sh('adb shell cmd notification allow_listener %s/%s.Media' % (PKG, PKG))
    time.sleep(2)
    launch()
    ns = dump()
    g = tab(ns, GALLERY)
    if g:
        tap(*center(g['b']))
        time.sleep(3)
        ns = dump()
    card, ns = scroll_to(ns, '^' + PLAYER + '$')
    check('the player card is still in the gallery once the permission is on', card is not None, texts(ns))
    if card:
        tap(*center(card['b']))
        time.sleep(4)
        ns = dump()
        shot('s24-player-editor')
        check('with the permission on the design opens its editor', find(ns, PREVIEW) is not None,
              texts(ns))

    hits = sh('adb logcat -d -s MRBH | grep -c "media title="').strip()
    check('the notification listener reads the phone player', hits.isdigit() and int(hits) > 0, hits)

    ok = sum(1 for v in RESULTS if v)
    print('PLAYER SUMMARY %d/%d passed' % (ok, len(RESULTS)), flush=True)


try:
    main()
except Exception:
    import traceback
    print(traceback.format_exc(), flush=True)
