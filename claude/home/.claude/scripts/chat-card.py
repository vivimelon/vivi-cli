#!/usr/bin/python3 -I
"""A small Slack-like card for one Claude chat, shown only while you are not looking at that chat.

Reads one JSON object on stdin: {"kind": "done", "session", "text"} or
{"kind": "question", "session", "questions": [...]}. Prints {"reply": text} or
{"answers": {question: answer}} if you answer from the card. `--register` marks this
Claude process as having cards, so notify.sh doesn't alert a second time.
"""
import base64
import fcntl
import glob
import json
import os
import re
import subprocess
import sys

RUN = os.environ.get('XDG_RUNTIME_DIR') or '/tmp'
DIR = f'{RUN}/claude-cards'
WIDTH, GAP, DONE_FOR = 400, 10, 12  # DONE_FOR: seconds a "finished" card stays


def parents():
    pid = os.getppid()
    while pid > 1:
        try:
            with open(f'/proc/{pid}/stat') as f:
                name, rest = re.match(r'\d+ \((.*)\) (.*)', f.read(), re.S).groups()
        except (OSError, AttributeError):
            return
        yield pid, name
        pid = int(rest.split()[1])


def started_by_claude():
    """A chat Claude opened itself (tests, helpers), or a one-off `claude -p`: not yours, so no card."""
    for pid, name in parents():
        if name == 'claude':
            try:
                with open(f'/proc/{pid}/environ', 'rb') as f:
                    env = f.read().split(b'\0')
                with open(f'/proc/{pid}/cmdline', 'rb') as f:
                    args = f.read().split(b'\0')
            except OSError:
                return False
            return b'CLAUDE_CODE_CHILD_SESSION=1' in env or b'-p' in args or b'--print' in args
    return False


def terminal():
    for pid, _ in parents():
        try:
            tty = os.readlink(f'/proc/{pid}/fd/0')
        except OSError:
            continue
        if tty.startswith('/dev/pts/'):
            return tty
    return None


def looking():
    """Is this chat's pane the one in front of you? kitty's tab_bar.py keeps the note."""
    try:
        with open(f'{RUN}/kitty-looking-at-{os.environ["KITTY_PID"]}') as f:
            return f.read().strip() == os.environ['KITTY_WINDOW_ID']
    except (OSError, KeyError):
        return False


def chat_title(session):
    title = ''
    for path in glob.glob(f'{os.path.expanduser("~")}/.claude/projects/*/{glob.escape(session or "-")}.jsonl'):
        with open(path, errors='replace') as f:
            for line in f:
                if '-title"' in line[:60]:
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    title = d.get('customTitle') or d.get('aiTitle') or title
    return title or 'New chat'


def plain(text, most=220):
    """The answer's opening, without markdown."""
    text = re.sub(r'```.*?(```|$)', ' ', text, flags=re.S)
    text = next((p for p in re.split(r'\n\s*\n', text) if p.strip()), '')
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = ' '.join(re.sub(r'(\*\*|__|`|^#+ |^[-*] )', '', text, flags=re.M).split())
    return text if len(text) <= most else text[:most].rsplit(' ', 1)[0] + '…'


def take_slot(height, top):
    """Stack cards from different chats instead of covering each other."""
    y = top
    for n in range(8):
        f = open(f'{DIR}/slot-{n}', 'a+')
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.seek(0)
            y += int(f.read() or 0) + GAP
            f.close()
            continue
        f.truncate(0)
        f.write(str(height))
        f.flush()
        return y, f
    return top, None


CSS = b"""
window { background: transparent; }
#card { background: #1A141C; border: 1px solid #5A2233; border-radius: 14px; padding: 14px 16px; }
#title { color: #F2E8DA; font-weight: bold; }
#state { color: #E0475E; font-size: 90%; }
#text { color: #CEC3B4; }
#small { color: #8A7E88; font-size: 85%; }
button { background: #2B2229; color: #F2E8DA; border: 1px solid #3A2E38; border-radius: 9px;
         box-shadow: none; text-shadow: none; padding: 7px 11px; }
button:hover { background: #4A1A28; border-color: #A3172F; }
button:checked, #send { background: #7A0F22; border-color: #A3172F; }
#x { background: transparent; border: none; color: #8A7E88; padding: 0 4px; }
#x:hover { color: #F2E8DA; }
entry { background: #0E0B10; color: #F2E8DA; border: 1px solid #3A2E38; border-radius: 9px;
        padding: 7px 10px; caret-color: #E0475E; box-shadow: none; }
entry:focus { border-color: #A3172F; }
"""


def show(job):
    os.environ['GDK_BACKEND'] = 'x11'  # Wayland windows may not choose where they appear
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('Gdk', '3.0')
    from gi.repository import Gdk, GLib, Gtk, Pango
    if not Gtk.init_check()[0]:
        raise RuntimeError('no display')

    css = Gtk.CssProvider()
    css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 900)
    win = Gtk.Window(title='Claude chat')
    win.set_decorated(False)
    win.set_resizable(False)
    win.set_type_hint(Gdk.WindowTypeHint.UTILITY)
    win.set_skip_taskbar_hint(True)
    win.set_skip_pager_hint(True)
    win.set_keep_above(True)
    win.set_focus_on_map(False)  # never steals what you are typing
    win.stick()
    visual = win.get_screen().get_rgba_visual()
    if visual:
        win.set_visual(visual)

    question = job['kind'] == 'question'
    st = {'answers': {}, 'at': 0, 'slot': None, 'inside': False, 'left': DONE_FOR, 'shown': False, 'away': 0}

    def label(text, name, lines=0):
        w = Gtk.Label(label=text, name=name, xalign=0)
        w.set_line_wrap(True)
        w.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        w.set_max_width_chars(44)
        if lines:
            w.set_lines(lines)
            w.set_ellipsize(Pango.EllipsizeMode.END)
        return w

    def finish(result=None):
        if result:
            print(json.dumps(result), flush=True)
        Gtk.main_quit()

    def open_chat(*_):
        tty = terminal()
        if tty:
            context = Gdk.Display.get_default().get_app_launch_context()
            context.set_timestamp(Gtk.get_current_event_time())
            token = context.get_startup_notify_id(None, []) or ''
            with open(tty, 'w') as f:  # kitty's tab_bar.py listens for this
                f.write('\033]1337;SetUserVar=claude_card_open=%s\007' % base64.b64encode(token.encode() or b'-').decode())
        if not question:
            finish()

    def entry(placeholder, send):
        row = Gtk.Box(spacing=6)
        box = Gtk.Entry(placeholder_text=placeholder)
        button = Gtk.Button(label='Send', name='send')

        def go(*_):
            if box.get_text().strip():
                send(box.get_text().strip())
        box.connect('activate', go)
        box.connect('button-press-event', lambda *_: win.present_with_time(Gtk.get_current_event_time()))
        button.connect('clicked', go)
        row.pack_start(box, True, True, 0)
        row.pack_start(button, False, False, 0)
        return row, box

    def fill():
        old = win.get_child()
        if old:
            win.remove(old)
        hover = Gtk.EventBox()
        hover.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        hover.connect('enter-notify-event', lambda *_: st.update(inside=True))
        hover.connect('leave-notify-event', lambda _w, e: st.update(inside=e.detail == Gdk.NotifyType.INFERIOR))
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9, name='card')
        card.set_size_request(WIDTH, -1)
        hover.add(card)
        win.add(hover)

        head = Gtk.Box(spacing=8)
        head.pack_start(label(job['title'], 'title', 1), True, True, 0)
        many = question and len(job['questions']) > 1
        state = f'question {st["at"] + 1} of {len(job["questions"])}' if many else 'has a question' if question else 'finished'
        head.pack_start(Gtk.Label(label=state, name='state'), False, False, 0)
        close = Gtk.Button(label='✕', name='x')
        close.connect('clicked', lambda *_: finish())
        head.pack_start(close, False, False, 0)
        card.pack_start(head, False, False, 0)

        if question:
            q = job['questions'][st['at']]
            card.pack_start(label(q['question'], 'text'), False, False, 0)

            def answer(text):
                st['answers'][q['question']] = text
                st['at'] += 1
                if st['at'] == len(job['questions']):
                    finish({'answers': st['answers']})
                else:
                    fill()
                    place()
            toggles = []
            for o in q.get('options') or []:
                b = Gtk.ToggleButton() if q.get('multiSelect') else Gtk.Button()
                inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                inner.pack_start(label(o['label'], 'title'), False, False, 0)
                if o.get('description'):
                    inner.pack_start(label(o['description'], 'small', 2), False, False, 0)
                b.add(inner)
                if q.get('multiSelect'):
                    toggles.append((b, o['label']))
                else:
                    b.connect('clicked', lambda _b, text=o['label']: answer(text))
                card.pack_start(b, False, False, 0)
            row, box = entry('Or type your own answer…', lambda text: answer(
                ', '.join([t for b, t in toggles if b.get_active()] + [text])))
            st['box'] = box
            card.pack_start(row, False, False, 0)
            if toggles:
                def picked(*_):
                    chosen = [t for b, t in toggles if b.get_active()]
                    if chosen:
                        answer(', '.join(chosen + ([box.get_text().strip()] if box.get_text().strip() else [])))
                done = Gtk.Button(label='Send picked', name='send')
                done.connect('clicked', picked)
                card.pack_start(done, False, False, 0)
        else:
            card.pack_start(label(plain(job.get('text') or '') or 'Finished.', 'text', 4), False, False, 0)
            row, st['box'] = entry('Reply…', lambda text: finish({'reply': text}))
            card.pack_start(row, False, False, 0)
        jump = Gtk.Button(label='Open chat')
        jump.connect('clicked', open_chat)
        card.pack_start(jump, False, False, 0)
        def mouse_only(w):  # so the space bar can only ever type, never press a button
            if isinstance(w, Gtk.Button):
                w.set_can_focus(False)
            elif isinstance(w, Gtk.Container):
                w.foreach(mouse_only)
        mouse_only(card)
        st['box'].grab_focus()
        hover.show_all()
        win.resize(1, 1)

    def place():
        area = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        area, height = area.get_workarea(), win.get_preferred_size()[1].height
        if st['slot']:
            st['slot'].close()
        y, st['slot'] = take_slot(height, area.y + GAP)
        win.move(area.x + area.width - WIDTH - 2 * GAP - 14, y)

    def muted():
        r = subprocess.run(['gsettings', 'get', 'org.gnome.desktop.notifications', 'show-banners'],
                           capture_output=True, text=True)
        return r.stdout.strip() == 'false'

    def tick():
        if looking():
            if not question:
                finish()
                return False
            if st['shown']:
                win.hide()
                st['shown'] = False
                if st['slot']:
                    st['slot'].close()
                    st['slot'] = None
            st['away'] = 0
        else:
            st['away'] += 1
            if not st['shown'] and st['away'] >= 2 and not muted():
                place()
                win.show()
                place()
                st['shown'] = True
            busy = st['inside'] or (st.get('box') and (st['box'].get_text() or st['box'].has_focus()))
            if not question and not busy:
                st['left'] -= 0.4
                if st['left'] <= 0:
                    finish()
                    return False
        return True

    fill()
    win.connect('delete-event', lambda *_: finish() or True)
    GLib.timeout_add(400, tick)
    Gtk.main()


def main():
    os.makedirs(DIR, mode=0o700, exist_ok=True)
    if sys.argv[1:] == ['--register']:
        for pid, name in parents():
            if name.startswith('claude') or name == 'node':
                open(f'{DIR}/claude-{pid}', 'w').close()
                return
        return
    job = json.loads(sys.stdin.readline())
    if started_by_claude() or (job['kind'] == 'done' and looking()):
        return
    job['title'] = chat_title(job.get('session'))
    show(job)


main()
