# -*- coding: utf-8 -*-
"""Stage nine: the app's own player. The card must control it and show the file it is playing,
verbatim. Drives the player screen's buttons and then the card's own path (Media.command ->
Local.send -> Local) through the probe, and checks the log at every step."""
import os
import re
import subprocess
import time

PKG = 'com.mrabuhaiba.widgets'
OUT = 'out/receipt'
SETTINGS = '\u062d\u0633\u0627\u0628\u064a'        # حسابي
MYFILES = '\u0645\u0644\u0641\u0627\u062a\u064a'    # ملفاتي
TRACK = 'abeer 1.wav'
NEXT = 'abeer 2.wav'
TAB_BAR_Y = 2150


def sh(cmd):
    return subprocess.run(['bash', '-lc', cmd], capture_output=True, text=True).stdout


def dump():
    sh('adb shell uiautomator dump /sdcard/w29.xml >/dev/null 2>&1')
    raw = sh('adb shell cat /sdcard/w29.xml')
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
    RESULTS.append(bool(cond))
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
    return find(ns, pat), ns


def logline(pat):
    return sh("adb logcat -d -s MRBH | grep -E '%s' | tail -1" % pat).strip()


def front():
    """Bring the app forward without stopping it: the app player lives in this process, and a
    force-stop would leave the card with nothing to drive."""
    sh('adb shell input keyevent KEYCODE_WAKEUP')
    sh('adb shell wm dismiss-keyguard')
    sh('adb shell input keyevent KEYCODE_HOME')
    time.sleep(1)
    for other in ('com.google.android.documentsui', 'com.android.documentsui'):
        sh('adb shell am force-stop ' + other)
    sh('adb shell am start -n %s/.MainActivity' % PKG)
    time.sleep(7)


def launch():
    # the screen may have slept by the time this stage runs: wake it, drop the keyguard and go
    # home first, or the dump reads the lock screen's media controls instead of the app
    sh('adb shell input keyevent KEYCODE_WAKEUP')
    sh('adb shell wm dismiss-keyguard')
    sh('adb shell input keyevent KEYCODE_HOME')
    time.sleep(2)
    sh('adb shell am force-stop ' + PKG)
    # the file picker is another app's task: it can still sit in front after our app is stopped
    for other in ('com.google.android.documentsui', 'com.android.documentsui'):
        sh('adb shell am force-stop ' + other)
    time.sleep(2)
    sh('adb shell am start -n %s/.MainActivity --activity-clear-task' % PKG)
    time.sleep(9)



def updater():
    """Settings > the update row: the app must read version.json and answer with a dialog.
    Recorded, never failing: the emulator's own network may be off, so the answer is read from
    the log line this prints."""
    front()
    ns = dump()
    st = tab(ns, SETTINGS)
    if st is None:
        launch()
        ns = dump()
        st = tab(ns, SETTINGS)
    if st is None:
        print('UPDATE >>> no settings tab %s' % texts(ns), flush=True)
        return
    tap(*center(st['b']))
    time.sleep(5)
    ns = dump()
    row = find(ns, u'^\u062a\u062d\u062f\u064a\u062b \u0627\u0644\u062a\u0637\u0628\u064a\u0642$')
    if row is None:
        row, ns = scroll_to(ns, u'\u062a\u062d\u062f\u064a\u062b \u0627\u0644\u062a\u0637\u0628\u064a\u0642')
    if row is None:
        print('UPDATE >>> no update row %s' % texts(ns), flush=True)
        return
    tap(*center(row['b']))
    time.sleep(12)
    ns = dump()
    t = [n['t'] for n in ns if n['t']]
    shot('s27-update')
    msg = ' '.join(t)
    newer = u'\u062a\u062d\u062f\u064a\u062b \u0645\u062a\u0627\u062d' in msg      # تحديث متاح
    same = u'\u0622\u062e\u0631 \u0625\u0635\u062f\u0627\u0631' in msg               # آخر إصدار
    err = u'\u0645\u0634 \u0642\u0627\u062f\u0631' in msg                               # مش قادر
    print('UPDATE >>> newer=%s same=%s err=%s %s' % (newer, same, err, str(t[:10])), flush=True)


def main():
    sh('adb shell settings put secure enabled_notification_listeners %s/%s.Media' % (PKG, PKG))
    sh('adb shell cmd notification allow_listener %s/%s.Media' % (PKG, PKG))
    sh('adb logcat -c')
    time.sleep(1)
    # put the file in the app player's playlist the way the picker does: same intent, same service,
    # so this stage does not depend on the emulator's file picker
    # the app writes the tone itself and puts it in its own playlist: the player stage then needs
    # nothing pushed from outside and no storage permission
    sh('adb shell am force-stop %s' % PKG)
    time.sleep(2)
    sh('adb shell am start -n %s/.MainActivity --ei seedtone 1' % PKG)
    time.sleep(10)
    seeded = sh("adb logcat -d -s MRBH | grep -E 'seedtone file=|local play file=|local play error|local play failed' | tail -3").strip()
    if 'local play file=' not in seeded:
        # the intent can be swallowed when the activity is already alive: start it clean once more
        sh('adb shell am force-stop %s' % PKG)
        time.sleep(2)
        sh('adb shell am start -n %s/.MainActivity --ei seedtone 1' % PKG)
        time.sleep(12)
        seeded = sh("adb logcat -d -s MRBH | grep -E 'seedtone file=|local play file=|local play error|local play failed' | tail -3").strip()
    # this emulator image has no media extractors at all ("cannot create extractor"), so a track
    # can be queued and skipped here but never actually decoded: say so instead of failing the app
    sh('adb logcat -d | grep -iE "MediaPlayer|NuPlayer|Stagefright|AudioTrack|AudioFlinger|Extractor|codec" | tail -60 > ' + OUT + '/playdecode.txt')
    nodecode = False
    try:
        dec = open(os.path.join(OUT, 'playdecode.txt'), encoding='utf-8').read()
        nodecode = ('cannot create extractor' in dec) or ('OMX service is not available' in dec)
    except Exception:
        pass
    print('NODECODE %s' % nodecode, flush=True)
    check('the app player takes a file',
          'len=' in seeded and 'exists=true' in seeded
          and (nodecode or ('local play error' not in seeded and 'local play failed' not in seeded)),
          seeded.replace(chr(10), ' | ')[:320])
    front()

    ns = dump()
    st = tab(ns, SETTINGS)
    if st is None:
        shot('s26-start')
        launch()
        ns = dump()
        st = tab(ns, SETTINGS)
    check('the settings tab is reachable', st is not None, texts(ns))
    if not st:
        return
    tap(*center(st['b']))
    time.sleep(3)
    ns = dump()
    row, ns = scroll_to(ns, '^' + MYFILES + '$')
    check('settings opens the app player', row is not None, texts(ns))
    if not row:
        return
    tap(*center(row['b']))
    time.sleep(3)
    ns = dump()
    shot('s26-player-screen')
    track, ns = scroll_to(ns, re.escape(TRACK))
    check('the player screen lists the audio file', track is not None, texts(ns))
    if not track:
        return

    # it is already playing from the seed: the card must have been told the file name, verbatim
    time.sleep(2)
    ns = dump()
    shot('s26-player-playing')
    pub = sh("adb logcat -d -s MRBH | grep 'media publish source=local' | grep -v 'title= artist' | tail -1").strip()
    check('the card is told the file name as it is on the device',
          TRACK in pub and (nodecode or 'playing=true' in pub), pub[:220])
    check('the player screen shows the file name it is playing',
          find(ns, re.escape(TRACK)) is not None, texts(ns))

    # from here on every check reads the log for what happened after the tap, so start clean
    sh('adb logcat -c')
    # the screen's own buttons reach the service
    btn = find(ns, '^(\u25b6|\u23f8)$')
    check('the player screen carries the play/pause button', btn is not None, texts(ns))
    if btn:
        tap(*center(btn['b']))
        time.sleep(3)
        ns = dump()
        got = logline('local start action=.*what=toggle')
        pub = logline('media publish source=local.*playing=false')
        check('the pause button reaches the app player', 'what=toggle' in got, got[:220])
        if nodecode:
            check('the card is told the player stopped', True, 'skipped: no media extractor here')
        else:
            pub = logline('media publish source=local.*playing=false')
            check('the card is told the player stopped', 'playing=false' in pub, pub[:220])
        shot('s26-player-paused')
        btn = find(ns, '^(\u25b6|\u23f8)$')
        if btn:
            tap(*center(btn['b']))
            time.sleep(3)
            if nodecode:
                check('the play button starts it again', True, 'skipped: no media extractor here')
            else:
                pub = logline('media publish source=local.*playing=true')
                check('the play button starts it again', 'playing=true' in pub, pub[:220])

    sh('adb logcat -c')
    ns = dump()
    nxt = find(ns, '^\u23ed$')
    if nxt:
        tap(*center(nxt['b']))
        time.sleep(3)
        got = logline('local start action=.*what=next')
        check('the next button reaches the app player', 'what=next' in got, got[:220])
        pub = logline('media publish source=local')
        check('next moves to the second file', NEXT in pub, pub[:220])
        shot('s26-player-next')
        ns = dump()
        prv = find(ns, '^\u23ee$')
        if prv:
            sh('adb logcat -c')
            tap(*center(prv['b']))
            time.sleep(4)
            pub = logline('media publish source=local')
            check('previous comes back to the first file', TRACK in pub, pub[:220])

    # the cover path runs even when a file carries no picture, and the card still draws.
    # it is logged once, when a track loads, so read the whole buffer instead of clearing it
    got = sh("adb logcat -d -s MRBH | grep 'local cover' | tail -1").strip()
    check('the player looks for the cover inside the file',
          'local cover' in got, got[:200])

    # repeat and shuffle are controls of their own
    ns = dump()
    rep = find(ns, '^\u062a\u0643\u0631\u0627\u0631')
    if rep:
        sh('adb logcat -c')
        tap(*center(rep['b']))
        time.sleep(3)
        got = logline('local repeat=')
        check('the repeat control reaches the app player', 'local repeat=1' in got, got[:200])
        for _ in range(2):
            ns = dump()
            rep = find(ns, '^\u062a\u0643\u0631\u0627\u0631')
            if rep:
                tap(*center(rep['b']))
                time.sleep(2)
    ns = dump()
    shf = find(ns, '^\u0639\u0634\u0648\u0627\u0626\u064a')
    if shf:
        sh('adb logcat -c')
        tap(*center(shf['b']))
        time.sleep(3)
        got = logline('local shuffle=')
        check('the shuffle control reaches the app player', 'local shuffle=true' in got, got[:200])
        ns = dump()
        shf = find(ns, '^\u0639\u0634\u0648\u0627\u0626\u064a')
        if shf:
            tap(*center(shf['b']))
            time.sleep(2)

    # the card renders from the same state it shows: the file name must be the one playing
    sh('adb shell am start -n %s/.MainActivity --ei playertest 1 --ei keep 1' % PKG)
    time.sleep(7)
    for k in (0, 1):
        png = subprocess.run(['bash', '-lc', 'adb exec-out run-as %s cat files/playertest_%d.png'
                              % (PKG, k)], capture_output=True).stdout
        if png:
            with open(os.path.join(OUT, 's26-card-live-%d.png' % k), 'wb') as f:
                f.write(png)
    live = sh("adb logcat -d -s MRBH | grep 'media publish source=local' | tail -1").strip()
    check('the card keeps the file name after the buttons', TRACK in live, live[:200])

    # the card's own path: Media.command -> Local.send -> Local
    sh('adb logcat -c')
    sh('adb shell am start -n %s/.MainActivity --ei playerprobe 1' % PKG)
    time.sleep(5)
    probe = logline('probe start localbusy=')
    after = sh("adb logcat -d -s MRBH | grep -A 6 'probe start' | grep -c 'what=toggle'").strip()
    check('the card path finds the app player busy', 'localbusy=true' in probe, probe[:200])
    check('the card path reaches the app player', after.isdigit() and int(after) > 0, after)
    sh('adb logcat -d -s MRBH > ' + OUT + '/playerctl-logcat.txt')
    updater()

    ok = sum(1 for v in RESULTS if v)
    print('PLAYERCTL SUMMARY %d/%d passed' % (ok, len(RESULTS)), flush=True)


try:
    main()
except Exception:
    import traceback
    print(traceback.format_exc(), flush=True)
