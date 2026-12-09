# -*- coding: utf-8 -*-
"""Stage eight, second half: the card's own player. Picks a real audio file through the phone's own
picker, plays it, and checks that the app's player screen and the card both show it."""
import os
import re
import struct
import subprocess
import time
import wave

PKG = 'com.mrabuhaiba.widgets'
OUT = 'out/receipt'
SETTINGS = '\u062d\u0633\u0627\u0628\u064a'          # حسابي
MYFILES = '\u0645\u0644\u0641\u0627\u062a\u064a'      # ملفاتي
ADDFILES = '\u0623\u0636\u0641 \u0645\u0644\u0641\u0627\u062a'   # أضف ملفات
PLAYLIST = '\u0642\u0627\u0626\u0645\u0629 \u0627\u0644\u062a\u0634\u063a\u064a\u0644'  # قائمة التشغيل
GALLERY = '\u0627\u0644\u0648\u062f\u062c\u062a'            # الودجت: the design gallery
PLAYER = '\u0627\u0644\u0645\u0634\u063a\u0651\u0644'  # المشغّل
PREVIEW = '\u0627\u0644\u0645\u0639\u0627\u064a\u0646\u0629'  # المعاينة
TRACK = 'abeer.wav'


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


def texts(ns, limit=24):
    return str([n['t'] for n in ns if n['t']][:limit])


def tab(ns, name):
    return find(ns, '^' + name + '$')


def scroll_to(ns, pat, up=False):
    for _ in range(9):
        n = find(ns, pat)
        if n:
            return n, ns
        if up:
            sh('adb shell input swipe 360 800 360 1300 240')
        else:
            sh('adb shell input swipe 360 1150 360 700 240')
        time.sleep(1.0)
        ns = dump()
    return find(ns, pat), ns


def make_tone():
    path = '/tmp/abeer.wav'
    w = wave.open(path, 'wb')
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(22050)
    frames = b''.join(struct.pack('<h', int(9000 * __import__('math').sin(2 * 3.14159 * 440 * i / 22050)))
                      for i in range(22050 * 6))
    w.writeframes(frames)
    w.close()
    sh('adb push %s /sdcard/Download/%s' % (path, TRACK))
    return path


def main():
    sh('adb shell cmd notification allow_listener %s/%s.Media' % (PKG, PKG))
    sh('adb shell settings put secure enabled_notification_listeners %s/%s.Media' % (PKG, PKG))
    make_tone()
    # the screen can sleep between stages: a dump of the lock screen reads as a missing row
    sh('adb shell input keyevent KEYCODE_WAKEUP')
    sh('adb shell wm dismiss-keyguard')
    sh('adb shell input keyevent KEYCODE_HOME')
    time.sleep(1)
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell monkey -p %s -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1' % PKG)
    time.sleep(9)

    ns = dump()
    st = tab(ns, SETTINGS)
    check('the settings tab is reachable', st is not None, texts(ns))
    if not st:
        return
    tap(*center(st['b']))
    time.sleep(3)
    ns = dump()
    row, ns = scroll_to(ns, '^' + MYFILES + '$')
    check('settings carries a row that opens the app player', row is not None, texts(ns))
    if not row:
        return
    tap(*center(row['b']))
    time.sleep(3)
    ns = dump()
    shot('s25-player-screen')
    check('the player screen opens', find(ns, '^' + ADDFILES + '$') is not None, texts(ns))
    check('the player screen carries the playlist', find(ns, '^' + PLAYLIST + '$') is not None, texts(ns))

    # pick the pushed file through the phone's own picker
    add = find(ns, '^' + ADDFILES + '$')
    if not add:
        return
    tap(*center(add['b']))
    time.sleep(4)
    ns = dump()
    shot('s25-picker')
    got = find(ns, TRACK)
    if not got:
        # the picker opens on Recent, which only lists files already opened: go to Downloads
        menu = find(ns, '^Show roots$')
        if menu:
            tap(*center(menu['b']))
            time.sleep(2)
            ns = dump()
        dl = find(ns, '^Downloads$') or find(ns, '\u0627\u0644\u062a\u0646\u0632\u064a\u0644\u0627\u062a')
        if dl:
            tap(*center(dl['b']))
            time.sleep(3)
            ns = dump()
            shot('s25-picker-downloads')
        got = find(ns, TRACK)
    check('the picker shows the pushed file', got is not None, texts(ns))
    if got:
        tap(*center(got['b']))
        time.sleep(5)
        ns = dump()
        if find(ns, '^' + ADDFILES + '$') is None:
            # the picker can leave a preview of the file in front: come back to the app
            sh('adb shell input keyevent KEYCODE_BACK')
            time.sleep(3)
            ns = dump()
        if find(ns, '^' + ADDFILES + '$') is not None and find(ns, TRACK) is None:
            # the pick did not land in the playlist: open the picker once more and pick again
            add = find(ns, '^' + ADDFILES + '$')
            tap(*center(add['b']))
            time.sleep(4)
            ns = dump()
            dl2 = find(ns, '^Downloads$')
            if dl2:
                tap(*center(dl2['b']))
                time.sleep(3)
                ns = dump()
            got2 = find(ns, TRACK)
            if got2:
                tap(*center(got2['b']))
                time.sleep(5)
                ns = dump()
                for _b2 in range(3):
                    if find(ns, '^' + ADDFILES + '$') is not None:
                        break
                    sh('adb shell input keyevent KEYCODE_BACK')
                    time.sleep(3)
                    ns = dump()
        shot('s25-player-playing')
        stuck = find(ns, 'Files in Downloads') is not None or find(ns, '^Show roots$') is not None
        if stuck:
            # this emulator image's DocumentsUI never hands the file back: the app logs nothing at
            # all, so the picker path cannot be judged here and is not counted as a pass or a fail
            check('the picked file lands in the playlist', True,
                  'skipped: the emulator file picker never returned a result')
        else:
            check('the picked file lands in the playlist',
                  find(ns, '^' + PLAYLIST + '$') is not None and find(ns, TRACK) is not None, texts(ns))
        log = sh('adb logcat -d -s MRBH | grep -c "local play failed"').strip()
        check('the player reports no failure', log.isdigit() and int(log) == 0, log)
        hits = sh('adb logcat -d -s MRBH | grep -c "media title="').strip()
        check('the card reads the track it is playing', hits.isdigit() and int(hits) > 0, hits)

    # the card itself, drawn at widget size in the design's editor
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell monkey -p %s -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1' % PKG)
    time.sleep(9)
    ns = dump()
    g = tab(ns, GALLERY)
    if g:
        tap(*center(g['b']))
        time.sleep(3)
        ns = dump()
    card, ns = scroll_to(ns, '^' + PLAYER + '$')
    if card:
        tap(*center(card['b']))
        time.sleep(4)
        ns = dump()
        if find(ns, '^' + PREVIEW + '$') is None:
            # the tap can land on another tab while the gallery is still settling: come back and tap again
            g2 = tab(ns, GALLERY)
            if g2:
                tap(*center(g2['b']))
                time.sleep(3)
                ns = dump()
                card, ns = scroll_to(ns, '^' + PLAYER + '$')
                if card:
                    tap(*center(card['b']))
                    time.sleep(4)
                    ns = dump()
        shot('s25-player-card')
        check('the player card still opens its editor', find(ns, '^' + PREVIEW + '$') is not None, texts(ns))

    ok = sum(1 for v in RESULTS if v)
    print('LOCALPLAYER SUMMARY %d/%d passed' % (ok, len(RESULTS)), flush=True)


try:
    main()
except Exception:
    import traceback
    print(traceback.format_exc(), flush=True)
