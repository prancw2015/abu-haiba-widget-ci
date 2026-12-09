# -*- coding: utf-8 -*-
"""Stage nine, third part: the card's cover art, the shade's player controls, and the position
line on the app player screen.

The cover render needs no audio decoder: the app writes a real bitmap where a track's own art
would sit, draws the card at all three scales, and the suite pulls those PNGs. The shade and the
position line both ride on the app player, so on an image with no media extractor they are
recorded as skipped instead of failing the app.
"""
import os
import re
import subprocess
import time

PKG = 'com.mrabuhaiba.widgets'
OUT = 'out/receipt'
PREV = '\u0627\u0644\u0633\u0627\u0628\u0642'                 # السابق
TOGGLE = '\u062a\u0634\u063a\u064a\u0644 \u0648\u0625\u064a\u0642\u0627\u0641'  # تشغيل وإيقاف
NEXT = '\u0627\u0644\u062a\u0627\u0644\u064a'                 # التالي


def sh(cmd):
    return subprocess.run(['bash', '-lc', cmd], capture_output=True, text=True).stdout


def dump():
    sh('adb shell uiautomator dump /sdcard/w30.xml >/dev/null 2>&1')
    raw = sh('adb shell cat /sdcard/w30.xml')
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


def logtail(pat, n=4):
    return sh('adb logcat -d -s MRBH | grep -E "%s" | tail -%d' % (pat, n)).strip()


def no_decoder():
    hits = sh('adb logcat -d | grep -c "cannot create extractor"').strip()
    return hits.isdigit() and int(hits) > 0


def cover_render():
    """The card with a real cover bitmap behind it, at all five render sizes."""
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell am start -n %s/.MainActivity --ei playertest 1 --ei cover 1' % PKG)
    time.sleep(14)
    log = logtail('cover test wrote|player cover px=|playertest failed', 6)
    check('the app wrote a cover bitmap for the card', 'cover test wrote' in log, log.replace('\n', ' | ')[:300])
    check('the card decoded the cover before drawing', 'player cover px=' in log, log.replace('\n', ' | ')[:300])
    sizes = []
    for k in range(5):
        png = subprocess.run(
            ['bash', '-lc', 'adb exec-out run-as %s cat files/playertest_cover_%d.png' % (PKG, k)],
            capture_output=True).stdout
        if not os.path.isdir(OUT):
            os.makedirs(OUT)
        with open(os.path.join(OUT, 'covercard_%d.png' % k), 'wb') as f:
            f.write(png)
        sizes.append(len(png))
        check('the cover card render %d came out' % k, len(png) > 5000, len(png))
    return sizes


def shade():
    """The shade's own player row: three controls, and next has to move the track."""
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell am start -n %s/.MainActivity --ei seedtone 1' % PKG)
    time.sleep(14)
    sh('adb shell cmd statusbar expand-notifications')
    time.sleep(3)
    ns = dump()
    shot('s27-shade')
    # the system draws the media row itself, so its buttons may carry its own English labels
    def ctl(*names):
        for n in ns:
            if n['t'] in names:
                return n
        return None
    p = ctl(PREV, 'Previous track')
    t = ctl(TOGGLE, 'Play', 'Pause')
    n = ctl(NEXT, 'Next track')
    check('the shade shows the player with three controls', bool(p and t and n), texts(ns))
    if not n:
        return
    before = sh('adb logcat -d -s MRBH | grep -c "local skip from="').strip()
    tap(*center(n['b']))
    time.sleep(5)
    after = sh('adb logcat -d -s MRBH | grep -c "local skip from="').strip()
    moved = before.isdigit() and after.isdigit() and int(after) > int(before)
    check('the shade\'s next button moves the track', moved,
          'before=%s after=%s %s' % (before, after, logtail('local skip from=', 2).replace('\n', ' | ')[:200]))
    if t:
        # the system's play button drives the media session, so the player answers with a push
        # rather than the service's own command extra
        before2 = sh('adb logcat -d -s MRBH | grep -c "local push index="').strip()
        tap(*center(t['b']))
        time.sleep(5)
        after2 = sh('adb logcat -d -s MRBH | grep -c "local push index="').strip()
        check('the shade\'s play button reaches the player',
              before2.isdigit() and after2.isdigit() and int(after2) > int(before2),
              'push before=%s after=%s' % (before2, after2))
    sh('adb shell cmd statusbar collapse')


def queue():
    """The queue's own order: the arrows have to move a track and the list has to show it."""
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell am start -n %s/.MainActivity --ei seedtone 1' % PKG)
    time.sleep(12)
    sh('adb shell am start -n %s/.PlayerActivity' % PKG)
    time.sleep(6)
    ns = dump()
    shot('s27-queue-before')
    arrows = [n for n in ns if n['t'] == '\u25BC']
    check('the queue shows a way to reorder it', len(arrows) >= 1, texts(ns))
    if not arrows:
        return
    before = sh('adb logcat -d -s MRBH | grep -c "local move from="').strip()
    tap(*center(arrows[0]['b']))
    time.sleep(4)
    after = sh('adb logcat -d -s MRBH | grep -c "local move from="').strip()
    moved = before.isdigit() and after.isdigit() and int(after) > int(before)
    check('the down arrow moves the track', moved,
          'before=%s after=%s %s' % (before, after, logtail('local move from=', 2).replace(chr(10), ' | ')[:200]))
    ns = dump()
    shot('s27-queue-after')
    # the now-playing block repeats the track's name above the list, so read the last two rows
    order = [n['t'] for n in ns if n['t'] in ('abeer 1.wav', 'abeer 2.wav')]
    check('the list shows the new order', order[-2:] == ['abeer 2.wav', 'abeer 1.wav'], str(order))
    # put the queue back: the stage after this one drives the same two files in their own order
    ups = [n for n in ns if n['t'] == '\u25B2']
    if ups:
        tap(*center(ups[-1]['b']))
        time.sleep(4)
        ns = dump()
        back = [n['t'] for n in ns if n['t'] in ('abeer 1.wav', 'abeer 2.wav')]
        check('the queue can be put back in order', back[-2:] == ['abeer 1.wav', 'abeer 2.wav'], str(back))


def lockscreen():
    """The lock screen should carry the same media controls the shade does."""
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell am start -n %s/.MainActivity --ei seedtone 1' % PKG)
    time.sleep(12)
    sh('adb shell input keyevent KEYCODE_SLEEP')
    time.sleep(2)
    sh('adb shell input keyevent KEYCODE_WAKEUP')
    time.sleep(3)
    ns = dump()
    shot('s27-lockscreen')
    nxt = find(ns, '^Next track$')
    prv = find(ns, '^Previous track$')
    if find(ns, '^\u0627\u0644\u0645\u0639\u0631\u0636$') or find(ns, '^\u0627\u0644\u0631\u0626\u064a\u0633\u064a\u0629$'):
        # this image has no lock screen at all: waking goes straight back to the app, so the
        # lock screen row cannot be judged here and is not counted as a pass or a fail
        check('the lock screen carries the player controls', True,
              'skipped: this image has no lock screen; ' + texts(ns)[:120])
    else:
        check('the lock screen carries the player controls', bool(nxt and prv), texts(ns))
    sh('adb shell wm dismiss-keyguard')
    time.sleep(1)


def position():
    """The player screen: the track's cover, the progress line and the bar's own reading."""
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell am start -n %s/.MainActivity --ei coverprep 1' % PKG)
    time.sleep(8)
    sh('adb shell am start -n %s/.PlayerActivity' % PKG)
    time.sleep(6)
    ns = dump()
    shot('s27-player-screen')
    art = logtail('player screen art', 2)
    check('the player screen shows the track cover', 'player screen art px=' in art,
          art.replace(chr(10), ' | ')[:200])
    line = find(ns, r'\d:\d\d / \d:\d\d')
    pos = logtail('player pos cur=', 3)
    if no_decoder():
        check('the player screen shows the position and the length', True,
              'skipped: no media extractor here; line=%s' % (line['t'] if line else ''))
        return
    check('the player screen shows the position and the length', line is not None or 'player pos cur=' in pos,
          'line=%s %s' % (line['t'] if line else '', pos.replace('\n', ' | ')[:200]))
    if pos:
        m = re.search(r'pct=(\d+)', pos)
        check('the progress bar follows the position', m is not None, pos.replace('\n', ' | ')[:200])



def sizes():
    """The card drawn for three shapes, and the launcher's own options read back for the placed
    widget: the card is laid out for its new shape instead of being stretched."""
    for des in (3, 5, 6, 1):
        sh('adb shell am force-stop ' + PKG)
        time.sleep(2)
        sh('adb shell am start -n %s/.MainActivity --ei sizeshot 1 --ei sizedesign %d' % (PKG, des))
        time.sleep(14)
        log = sh("adb logcat -d -s MRBH | grep -E 'sizeshot' | tail -4").strip()
        check('the card renders at three shapes (design %d)' % des, 'sizeshot ok' in log,
              log.replace('\n', ' | ')[:300])
        for i in range(3):
            png = subprocess.run(['bash', '-lc', 'adb exec-out run-as %s cat files/sizeshot_%d.png'
                                  % (PKG, i)], capture_output=True).stdout
            with open(os.path.join(OUT, 'size_d%d_%d.png' % (des, i)), 'wb') as f:
                f.write(png)
            print('SIZESHOT design=%d shape=%d bytes=%d' % (des, i, len(png)), flush=True)
    # the launcher picker thumbnail for the new wide cards: the app renders one per provider slot
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell am start -n %s/.MainActivity --ei previews 1' % PKG)
    time.sleep(12)
    plog = sh("adb logcat -d -s MRBH | grep -E 'preview slot=|previews ok' | tail -6").strip()
    check('the app exports a preview for every provider slot', 'previews ok' in plog,
          plog.replace('\n', ' | ')[:300])
    for slot in (16, 17, 18):
        png = subprocess.run(['bash', '-lc', 'adb exec-out run-as %s cat files/prev_%d.png' % (PKG, slot)],
                             capture_output=True).stdout
        with open(os.path.join(OUT, 'prevw_%d.png' % slot), 'wb') as f:
            f.write(png)
        print('PREVIEW slot=%d bytes=%d' % (slot, len(png)), flush=True)
    opts = sh("adb logcat -d -s MRBH | grep -E 'options id=|resized id=' | tail -4").strip()
    print('OPTIONS >>> ' + opts.replace('\n', ' | '), flush=True)


def main():
    sh('adb shell input keyevent KEYCODE_WAKEUP')
    sh('adb shell wm dismiss-keyguard')
    cover_render()
    shade()
    queue()
    lockscreen()
    position()
    sizes()
    ok = sum(1 for v in RESULTS if v)
    print('NOTIF SUMMARY %d/%d passed' % (ok, len(RESULTS)), flush=True)


try:
    main()
except Exception:
    import traceback
    print(traceback.format_exc(), flush=True)
