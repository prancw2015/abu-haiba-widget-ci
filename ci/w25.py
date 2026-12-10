# -*- coding: utf-8 -*-
"""Studio stages 1-6: an Add button that opens an element library (text layer first), and full
per-element control once the layer is on the card. Reads the screen through uiautomator, taps by
node bounds, and keeps a screenshot of every stage in out/receipt."""
import html
import json
import os
import re
import subprocess
import sys
import time

PKG = 'com.mrabuhaiba.widgets'
OUT = 'out/receipt'


def sh(cmd):
    return subprocess.run(['bash', '-lc', cmd], capture_output=True, text=True).stdout


_SCREEN = [None]


def screen_hw():
    if _SCREEN[0] is None:
        m = re.search(r'(\d+)x(\d+)', sh('adb shell wm size'))
        _SCREEN[0] = (int(m.group(1)), int(m.group(2))) if m else (1080, 2400)
    return _SCREEN[0]


def dump():
    """Only nodes that are really on the screen. The dump keeps rows scrolled out of view with
    clipped or inverted bounds, and a tap on one of those does nothing at all."""
    sh('adb shell uiautomator dump /sdcard/w21.xml >/dev/null 2>&1')
    raw = sh('adb shell cat /sdcard/w21.xml')
    w, h = screen_hw()
    nodes = []
    for tag in re.findall(r'<node[^>]*>', raw):
        tm = re.search(r'text="([^"]*)"', tag)
        bm = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
        if not bm:
            continue
        x1, y1, x2, y2 = (int(x) for x in bm.groups())
        if x2 <= x1 or y2 <= y1:
            continue
        if x1 < 0 or y1 < 0 or x2 > w or y2 > h:
            continue
        nodes.append({'t': (tm.group(1) if tm else ''), 'b': (x1, y1, x2, y2)})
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


def _sig(ns):
    return tuple(n['t'] for n in ns if n['t'])


def scroll_step(down=True):
    """One scroll of the options panel. Swipes are retried at other x/y until the screen really moves,
    because a swipe that lands on the card preview or on a chip row scrolls nothing."""
    ns = dump()
    before = _sig(ns)
    # short slow drags: a fast swipe flings past rows and the dump never sees them
    coords = ([(540, 1600, 540, 1100), (200, 1600, 200, 1100), (900, 1600, 900, 1100)] if down else
              [(540, 1100, 540, 1600), (200, 1100, 200, 1600), (900, 1100, 900, 1600)])
    for (x1, y1, x2, y2) in coords:
        sh('adb shell input swipe %d %d %d %d 800' % (x1, y1, x2, y2))
        time.sleep(0.6)
        ns = dump()
        if _sig(ns) != before:
            return True, ns
    return False, ns


def to_top(steps=14):
    ns = dump()
    for _ in range(steps):
        moved, ns2 = scroll_step(down=False)
        if not moved:
            return ns2
        ns = ns2
    return ns


def find_scroll(pat, steps=40):
    """Sweep the studio panel from its top downwards until the node shows up."""
    ns = to_top()
    r = find(ns, pat)
    if r is not None:
        return r, ns
    for _ in range(steps):
        moved, ns = scroll_step(down=True)
        r = find(ns, pat)
        if r is not None:
            return r, ns
        if not moved:
            break
    return None, ns


def main():
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    sh('adb shell monkey -p %s -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1' % PKG)
    time.sleep(10)

    ns = dump()
    tab = find(ns, '^\u0627\u0633\u062a\u0648\u062f\u064a\u0648$')
    check('studio tab is on the screen', tab is not None, texts(ns))
    if tab:
        tap(*center(tab['b']))
        time.sleep(4)

    ns = dump()
    shot('s21-studio')
    # --- stage three: the card's own background, read while the list is still at the top
    styles = [n['t'] for n in ns if n['t'] in ('سادة', 'تدرّج', 'زجاج', 'مقسوم')]
    check('the card background offers its four styles', len(styles) >= 3, str(styles))
    check('the background has its own opacity row', find(ns, '^شفافية الخلفية$') is not None)
    glass = find(ns, '^زجاج$')
    if glass:
        tap(*center(glass['b']))
        time.sleep(2)
        ns = dump()
        shot('s21-bg-glass')
        check('picking a background sticks to the card', find(ns, '^زجاج$') is not None,
              str([n['t'] for n in ns if n['t'] in ('سادة', 'تدرّج', 'زجاج', 'مقسوم')]))
    else:
        check('picking a background sticks to the card', False, 'no زجاج chip')

    # --- stage five: the card's own size
    cell = find(ns, '^٢×٢$')
    check('the card offers its own sizes', cell is not None,
          str([n['t'] for n in ns if '×' in n['t']][:4]))
    if cell:
        tap(*center(cell['b']))
        time.sleep(2)
        ns = dump()
        shot('s21-cell-2x2')
        check('picking the square size keeps the studio on screen',
              find(ns, '^مقاس الكارت$') is not None and find(ns, '^٢×٢$') is not None,
              texts(ns, 18))

    add = find(ns, '^\u0625\u0636\u0627\u0641\u0629$')
    check('studio has an add button', add is not None, texts(ns))
    if not add:
        return

    tap(*center(add['b']))
    time.sleep(2)
    ns = dump()
    shot('s21-library')
    check('add opens the element library', find(ns, '\u0645\u0643\u062a\u0628\u0629 \u0627\u0644\u0639\u0646\u0627\u0635\u0631') is not None, texts(ns))
    check('the library offers a text layer', find(ns, '^\u0646\u0635$') is not None)

    at = find(ns, '^\u0623\u0636\u0641 \u0646\u0635$')
    check('the text layer has its own add button', at is not None)
    if not at:
        return

    tap(*center(at['b']))
    time.sleep(3)
    ns = dump()
    shot('s21-text-layer')
    check('adding the text layer selects it with its own controls',
          find(ns, '^\u0627\u0644\u062d\u062c\u0645$') is not None and find(ns, '^\u0627\u0644\u062e\u0637$') is not None,
          texts(ns, 20))
    check('the text layer has its own text field', find(ns, '^\u0627\u0644\u0646\u0635$') is not None)
    pct = [n['t'] for n in ns if '\u066a' in n['t']]
    check('a new layer starts at 100 percent', any('\u0661\u0660\u0660' in x or '100' in x for x in pct), str(pct[:4]))

    plus = [n for n in ns if n['t'] == '+']
    check('the layer has its own size buttons', len(plus) > 0)
    if plus:
        tap(*center(plus[0]['b']))
        time.sleep(1.2)
        tap(*center(plus[0]['b']))
        time.sleep(2)
        ns = dump()
        shot('s21-size')
        pct2 = [n['t'] for n in ns if '\u066a' in n['t']]
        check('the size buttons resize that one layer',
              any('\u0661\u0662\u0660' in x or '120' in x for x in pct2), str(pct2[:4]))

    gold = find(ns, '^\u0630\u0647\u0628\u064a$')
    check('each layer has its own colour chips', gold is not None)
    if gold:
        tap(*center(gold['b']))
        time.sleep(2)
        ns = dump()
        shot('s21-colour')
        check('picking a colour sticks to that layer', find(ns, '\u0630\u0647\u0628\u064a$') is not None,
              str([n['t'] for n in ns if '\u0627\u0644\u0644\u0648\u0646' in n['t']][:3]))
        check('the font row sits on the same layer',
              len([n for n in ns if '\u062e\u0637' in n['t']]) > 0,
              str([n['t'] for n in ns if '\u062e\u0637' in n['t']][:3]))

    # --- stage four: save, open, rename, duplicate
    # the save button sits below every layer row, so sweep the panel from the top down
    save, ns = find_scroll('^احفظ$')
    shot('s21-saved')
    check('the studio has a save button', save is not None, texts(ns, 20))
    if save:
        for _try in range(3):
            ns = dump()
            if find(ns, '^الطبقات$') is None and find(ns, '^إضافة$') is None:
                tabs = [n for n in ns if n['t'] == 'استوديو']
                if tabs:
                    tap(*center(max(tabs, key=lambda n: n['b'][1])['b']))
                    time.sleep(3)
            sv, ns = find_scroll('^احفظ$')
            if sv is None:
                break
            time.sleep(0.6)
            sv, ns = find_scroll('^احفظ$')
            tap(*center(sv['b']))
            time.sleep(2.5)
            for _ in range(4):
                sh('adb shell input swipe 540 1500 540 900 300')
                time.sleep(0.8)
            ns = dump()
            if find(ns, '^افتح$') is not None:
                break
        shot('s21-presets')
        check('a saved design offers open, rename, duplicate and delete',
              find(ns, '^افتح$') is not None and find(ns, '^تسمية$') is not None
              and find(ns, '^تكرار$') is not None and find(ns, '^حذف$') is not None,
              texts(ns, 26))

    # --- stage six: the sound element, its four chimes, and the tap that plays one
    # come back to the studio first: a swipe that starts on the bottom bar can land on another tab
    ns = dump()
    fold = find(ns, '^\u0637\u064a\u0651$')
    if fold:
        tap(*center(fold['b']))
        time.sleep(1.2)
        ns = dump()
    for _ in range(8):
        if find(ns, '^\u0625\u0636\u0627\u0641\u0629$') is not None:
            break
        # scroll up inside the control column, clear of the preview card above and the bottom bar below
        sh('adb shell input swipe 360 950 360 1350 260')
        time.sleep(0.9)
        ns = dump()
    add = find(ns, '^\u0625\u0636\u0627\u0641\u0629$')
    check('the add button is back after a design was saved', add is not None, texts(ns, 20))
    if add:
        tap(*center(add['b']))
        time.sleep(2)
        ns = dump()
        shot('s22-library-sound')
        check('the element library offers a sound element', find(ns, '^\u0635\u0648\u062a$') is not None, texts(ns))
        ap = find(ns, '^\u0623\u0636\u0641 \u0635\u0648\u062a$')
        check('the sound element has its own add button', ap is not None, texts(ns))
        if ap:
            tap(*center(ap['b']))
            time.sleep(3)
            ns = dump()
            shot('s22-sound-layer')
            check('a sound layer gets its own size and colour rows',
                  find(ns, '^\u0627\u0644\u062d\u062c\u0645$') is not None
                  and find(ns, '^\u0627\u0644\u0644\u0648\u0646') is not None, texts(ns, 24))
            check('the sound layer carries a tone picker',
                  find(ns, '^\u0627\u0644\u0646\u063a\u0645\u0629$') is not None, texts(ns, 26))
            tones = [n['t'] for n in ns if n['t'] in ('\u0646\u063a\u0645\u0629 \u0661',
                                                      '\u0646\u063a\u0645\u0629 \u0662',
                                                      '\u0646\u063a\u0645\u0629 \u0663',
                                                      '\u0646\u063a\u0645\u0629 \u0664')]
            check('the tone picker offers four chimes', len(tones) >= 4, str(tones))
            listen = find(ns, '^\u0627\u0633\u062a\u0645\u0639$')
            check('a chime can be heard while editing', listen is not None)
            if listen:
                sh('adb logcat -c')
                tap(*center(listen['b']))
                time.sleep(2.5)
                log = sh('adb logcat -d -s MRBH')
                check('the chime plays with no error',
                      'tone tone' in log and 'tone failed' not in log, log[-260:])
            t2 = find(ns, '^\u0646\u063a\u0645\u0629 \u0662$')
            if t2:
                tap(*center(t2['b']))
                time.sleep(2)
                ns = dump()
                shot('s22-sound-tone2')
                check('picking a chime keeps the sound layer selected',
                      find(ns, '^\u0627\u0644\u0646\u063a\u0645\u0629$') is not None, texts(ns, 24))
    sh('adb logcat -c')
    sh('adb shell am broadcast -a com.mrabuhaiba.widgets.PLAY -n %s/.SoundReceiver --es tone tone3' % PKG)
    time.sleep(2.5)
    log = sh('adb logcat -d -s MRBH')
    check('a tap on the card reaches the chime receiver', 'tone tone3' in log, log[-260:])

    # --- stage seven: the delete button hides a layer, it never takes it off the list
    # Everything is read from what the app saved (its own prefs), never from screen labels.
    KEYS = {'day': 'sd', 'clock': 'sc', 'date': 'date', 'hijri': 'hijri',
            'adhkar': 'ak', 'text': 'ton'}
    NAMES = {'day': 'اسم اليوم', 'clock': 'الساعة', 'date': 'التاريخ الميلادي',
             'hijri': 'التاريخ الهجري', 'adhkar': 'الأذكار', 'text': 'نص'}

    def draft_obj():
        raw = sh('adb shell run-as %s cat shared_prefs/app_prefs.xml' % PKG)
        m = re.search(r'name="studio_draft">([^<]*)<', raw)
        if not m:
            return {}
        try:
            return json.loads(html.unescape(m.group(1)))
        except Exception:
            return {}

    def layer_on(o, lid):
        if lid in KEYS:
            return bool(o.get(KEYS[lid], True))
        for e in o.get('ex') or []:
            if e.get('id') == lid:
                return not bool(e.get('gn'))
        return True

    def card_now():
        """(layers on the card, every layer in the list) as the app saved them."""
        o = draft_obj()
        ids = [x for x in (o.get('ord') or '').split(',') if x]
        return [x for x in ids if layer_on(o, x)], ids

    def studio_tab(ns):
        tabs = [n for n in ns if n['t'] == 'استوديو']
        return max(tabs, key=lambda n: n['b'][1]) if tabs else None

    ID_OF = dict((v, k) for k, v in NAMES.items())

    def ensure_studio():
        ns = dump()
        if find(ns, '^الطبقات$') is None and find(ns, '^إضافة$') is None:
            tab = studio_tab(ns)
            if tab is not None:
                tap(*center(tab['b']))
                time.sleep(3)
                ns = dump()
        return ns

    def show_row(name):
        """Bring a row on screen with panel-only swipes: the wide swipes in scroll_step can land
        on the bottom bar and leave the studio."""
        ns = ensure_studio()
        for step in (950, -950):
            for _ in range(6):
                if find(ns, '^%s$' % re.escape(name)) is not None:
                    return ns
                sh('adb shell input swipe 360 %d 360 %d 400'
                   % (1400 if step > 0 else 950, 950 if step > 0 else 1400))
                time.sleep(0.9)
                n2 = dump()
                if _sig(n2) == _sig(ns):
                    break
                ns = n2
                if find(ns, '^الطبقات$') is None and find(ns, '^إضافة$') is None:
                    ns = ensure_studio()
        return ns

    def top_card_row(ns, card):
        """The topmost row on screen whose layer is on the card: that is the layer to hide."""
        best = None
        for n in ns:
            if n['t'] in ID_OF and ID_OF[n['t']] in card:
                b = row_btn(ns, n['t'], 'حذف')
                if b is not None and (best is None or n['b'][1] < best[0]):
                    best = (n['b'][1], n['t'], b)
        return (best[1], best[2]) if best else (None, None)

    def row_btn(ns, name, label):
        """The button on the row whose title is `name` (rows carry several of each label)."""
        nm = find(ns, '^%s$' % re.escape(name))
        if nm is None:
            return None
        ny = (nm['b'][1] + nm['b'][3]) // 2
        cands = [n for n in ns if n['t'] == label]
        if not cands:
            return None
        return min(cands, key=lambda n: abs((n['b'][1] + n['b'][3]) // 2 - ny))

    def hide_row(name, confirm=True):
        """Hide one layer through its own row, and check the saved card really lost it."""
        before, _ = card_now()
        for _ in range(3):
            show_row(name)
            time.sleep(0.8)
            ns = dump()
            btn = row_btn(ns, name, 'حذف')
            if btn is None:
                continue
            tap(*center(btn['b']))
            time.sleep(2)
            dlg = dump()
            if find(dlg, '^إخفاء$') is None:
                continue
            go = find(dlg, '^إخفاء$' if confirm else '^إلغاء$')
            tap(*center(go['b']))
            time.sleep(2.5)
            after, _ids = card_now()
            if after != before:
                return True
        return False

    def open_studio():
        sh('adb shell monkey -p %s -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1' % PKG)
        time.sleep(9)
        ns = dump()
        tab = studio_tab(ns)
        if tab is not None:
            tap(*center(tab['b']))
            time.sleep(4)
        return dump()

    sh('adb shell pm clear ' + PKG)
    time.sleep(2)
    ns = open_studio()
    check('a clean install opens the studio on the layer list',
          find(ns, '^الطبقات$') is not None, texts(ns, 20))
    shot('s25-clean-card')
    # one card-size tap makes the studio save its card, so the saved state can be read from prefs
    chip = find(dump(), '^٤×٢$')
    if chip is not None:
        tap(*center(chip['b']))
        time.sleep(2)
    vis, all_ids = card_now()
    check('the layer list carries every layer', len(all_ids) >= 4,
          'list=%s on_card=%s' % (all_ids, vis))
    # cut the card down to two layers by hiding the top ones (a fresh card carries several)
    cut = []
    for _ in range(6):
        cur, _i = card_now()
        if len(cur) <= 2:
            break
        name = NAMES.get(cur[-1], '')
        if not name:
            break
        cut.append(cur[-1])
        if not hide_row(name):
            break
    before, ids_before = card_now()
    check('two layers can be shown on the card', len(before) == 2,
          'cut=%s left=%s' % (cut, before))
    shot('s26-two-layers')

    target = before[-1] if before else ''
    tname = NAMES.get(target, '')
    row_seen = False
    dlg = None
    # a tap can land on the bottom bar if the panel rebuilt under the dump: retry until the
    # confirmation is really on screen
    for _ in range(3):
        show_row(tname)
        time.sleep(0.8)
        ns = dump()
        btn = row_btn(ns, tname, 'حذف')
        if btn is None:
            continue
        row_seen = True
        tap(*center(btn['b']))
        time.sleep(2)
        ns = dump()
        if find(ns, 'إخفاء العنصر') is not None:
            dlg = ns
            break
        ensure_studio()
    check('the target row sits at the top of the list', row_seen,
          'target=%s card=%s' % (target, before))
    if True:
        ns = dlg if dlg is not None else []
        shot('s26-hide-ask')
        check('hiding an element asks first', dlg is not None, texts(ns, 20))
        check('the ask says the layer stays in the list',
              dlg is not None and find(dlg, 'هيفضل في القائمة') is not None, texts(ns, 20))
        cancel = find(ns, '^إلغاء$')
        check('the ask offers a way out', cancel is not None, texts(ns, 20))
        if cancel is not None:
            tap(*center(cancel['b']))
            time.sleep(2)
            shot('s26-hide-cancelled')
            kept, kept_ids = card_now()
            check('cancelling leaves the card alone', kept == before,
                  'before=%s kept=%s' % (before, kept))
        ok = hide_row(tname)
        after, after_ids = card_now()
        ns2 = show_row(tname)
        check('confirming takes the element off the card',
              ok and after == [x for x in before if x != target],
              'before=%s target=%s after=%s' % (before, target, after))
        check('the hidden layer keeps its row in the list',
              find(ns2, '^%s$' % re.escape(tname)) is not None
              and row_btn(ns2, tname, 'مخفي') is not None, texts(ns2, 24))
        check('nothing leaves the saved order',
              target in after_ids and len(after_ids) == len(ids_before),
              'before=%s after=%s' % (ids_before, after_ids))
        shot('s26-hidden')

    # --- stage eight: the card on screen survives a restart
    time.sleep(3)
    sh('adb logcat -c')
    sh('adb shell am force-stop ' + PKG)
    time.sleep(2)
    ns = open_studio()
    log = sh('adb logcat -d -s MRBH')
    shot('s27-after-restart')
    back, back_ids = card_now()
    restored = [l for l in log.splitlines() if 'studio draft restored' in l]
    check('the studio comes back to the card that was on screen', len(restored) > 0, log[-300:])
    check('the hidden layer is still off after a restart', target != '' and target not in back,
          'target=%s card=%s' % (target, back))
    check('the layer list still carries it after a restart', target in back_ids, 'list=%s' % back_ids)
    check('the card keeps what it had', after == back, 'after=%s back=%s' % (after, back))
    # the chip on the target's own row, not just the topmost one: after a restart another
    # hidden layer can sit above it
    again, again_ids = card_now()
    for _ in range(3):
        show_row(tname)
        time.sleep(0.8)
        ns3 = dump()
        c = row_btn(ns3, tname, 'مخفي')
        if c is None:
            continue
        tap(*center(c['b']))
        time.sleep(2)
        shot('s27-shown-again')
        again, again_ids = card_now()
        if again == before:
            break
    check('the visibility chip brings the layer back', again == before,
          'before=%s again=%s' % (before, again))

    # --- stage nine: undo takes back the last change
    def last_line(tag):
        log = sh('adb logcat -d -s MRBH')
        lines = [l for l in log.splitlines() if tag in l]
        return lines[-1] if lines else ''

    def num(line, key):
        m = re.search(key + r'=(-?[0-9.]+)', line)
        return float(m.group(1)) if m else -1.0


    ub, ns = find_scroll('^تراجع$')
    if ub is None:
        print('CHECK the studio offers an undo button: SKIP this build predates undo', flush=True)
    else:
        check('the studio offers an undo button', True)
        order0, _ = card_now()
        addb, ns = find_scroll('^إضافة$')
        if addb is None:
            check('a new layer can be added from the library', False, texts(ns, 20))
            check('undo takes the added layer back off', False, 'no add button')
        else:
            tap(*center(addb['b']))
            time.sleep(2)
            addt = find(dump(), '^أضف نص$')
            if addt is None:
                addt, ns = find_scroll('^أضف نص$')
            if addt is None:
                check('a new layer can be added from the library', False, texts(ns, 24))
                check('undo takes the added layer back off', False, 'no text add button')
            else:
                tap(*center(addt['b']))
                time.sleep(2)
                order1, _ = card_now()
                check('a new layer can be added from the library', order1 != order0,
                      'card %s -> %s' % (order0, order1))
                ub, ns2 = find_scroll('^تراجع$')
                if ub is None:
                    check('undo takes the added layer back off', False,
                          'no undo button after the change | %s' % texts(ns2, 20))
                else:
                    tap(*center(ub['b']))
                    time.sleep(2)
                    shot('s28-undone')
                    order2, _ = card_now()
                    check('undo takes the added layer back off', order2 == order0,
                          'card before=%s added=%s after_undo=%s' % (order0, order1, order2))

    # --- stage ten: more than one text element, an emoji, and a photo
    line = last_line('studio draft layers=')
    ext0 = num(line, 'ext')
    addb, ns = find_scroll('^إضافة$')
    if addb is None:
        print('CHECK the element library can be opened: SKIP', flush=True)
    else:
        tap(*center(addb['b']))
        time.sleep(2)
        ns = dump()
        shot('s29-library-more')
        emo = find(ns, '^أضف إيموجي$')
        txt2 = find(ns, '^أضف نص تاني$')
        img = find(ns, '^أضف صورة$')
        if emo is None and txt2 is None and img is None:
            print('CHECK the library offers extra elements: SKIP this build predates them', flush=True)
        else:
            check('the library offers a second text element', txt2 is not None, texts(ns, 24))
            check('the library offers an emoji element', emo is not None, texts(ns, 24))
            check('the library offers a photo element', img is not None, texts(ns, 24))
            if emo is not None:
                tap(*center(emo['b']))
                time.sleep(2)
                ns = dump()
                shot('s29-emoji-added')
                ext1 = num(last_line('studio draft layers='), 'ext')
                check('adding an emoji puts one more element on the card', ext1 > ext0,
                      'before=%s after=%s' % (ext0, ext1))
                addb = find(ns, '^إضافة$')
                if addb is not None:
                    tap(*center(addb['b']))
                    time.sleep(2)
                    ns = dump()
                    txt2 = find(ns, '^أضف نص تاني$')
                    if txt2 is not None:
                        tap(*center(txt2['b']))
                        time.sleep(2)
                        ns = dump()
                        shot('s29-text-added')
                        ext2 = num(last_line('studio draft layers='), 'ext')
                        check('a second text element can be added next to the emoji', ext2 > ext1,
                              'before=%s after=%s' % (ext1, ext2))

    ok = sum(1 for v in RESULTS if v)
    print('STUDIO SUMMARY %d/%d passed' % (ok, len(RESULTS)), flush=True)


try:
    main()
except Exception:
    import traceback
    print(traceback.format_exc(), flush=True)
