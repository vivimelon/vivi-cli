# Chrome-like tabs for kitty: topic icons, live agent status, close button; right-click + to split.
# On/off switches live in tabs.conf next to this file. After a change: Ctrl+Shift+F5.
#
# Your own icons: [tabs.icons] in ~/.config/vivi-cli/config.toml ("topic CODE words" lines in tabs.conf).
# The built-in ones are TOPICS: (icon code, words). First match wins; a word also
# matches longer words that start with it ("notif" matches "notifications").
# Icon codes: nerdfonts.com/cheat-sheet, "md" set.
#
# Status comes from kitty's program status protocol (OSC 7501), which Claude Code speaks itself.
import os
import re
import subprocess
from functools import lru_cache
from math import cos, pi
from time import monotonic

import kitty.fast_data_types as fdt
from kitty.constants import config_dir

CLOSE, SPLIT_RIGHT, SPLIT_DOWN = '\U000f0156', '\ueb56', '\ueb57'
BELL, BELL_RINGING = '\U000f009a', '\U000f009e'
CHECK, FAILED = '\U000f012c', '\U000f0026'
TICK = 0.12  # seconds per frame of the glow
DIM_GOLD, BRIGHT_GOLD = (bytes.fromhex(c) for c in ('8A6A34', 'F5D084'))
GLOW = [tuple(round(a + (b - a) * t) for a, b in zip(DIM_GOLD, BRIGHT_GOLD))  # dim gold to bright and back
        for t in ((1 - cos(2 * pi * i / 14)) / 2 for i in range(14))]

GOLD, BONE = 'D9B26A', 'F2E8DA'
RED = 'F2697D'
# Whole-tab colours per state: (background when active, background otherwise, icon, text)
LOOKS = {
    'blocked': (0xB01C36, 0x8F1529, BONE, BONE),
    'done': (0x2A3B26, 0x1D2A1B, '86A36B', 'A3B094'),  # dark moss
    'error': (None, None, RED, None),
    'working': (None, None, GOLD, None),
}
URGENCY = {'blocked': 4, 'error': 3, 'done': 2, 'working': 1}

TOPICS = [
    (0xf02cb, 'headphone skullcandy earbud airpod speaker'),
    (0xf00af, 'bluetooth'),
    (0xf05a9, 'wifi network vpn dns'),
    (0xf009a, 'notif alert reminder bell'),
    (0xf033e, 'password login auth encrypt security secret permission'),
    (0xf04e9, 'tab tabs'),
    (0xf0100, 'screenshot photo camera'),
    (0xf0379, 'tiling window desktop gnome wallpaper screen monitor'),
    (0xf024a, 'gothic rose theme'),
    (0xf03d8, 'design colour color palette figma css style logo icon font rice'),
    (0xf02a4, 'github pr repo repository pull'),
    (0xf02a2, 'git commit branch merge rebase'),
    (0xf00e4, 'bug fix debug error crash broken issue'),
    (0xf0668, 'test tests testing qa'),
    (0xf14de, 'deploy release launch ship'),
    (0xf05b4, 'wordpress wp'),
    (0xf0070, 'bank payment invoice budget finance'),
    (0xf00e6, 'marketing campaign messaging linkedin ads'),
    (0xf01ee, 'email mail inbox gmail'),
    (0xf00ed, 'calendar meeting schedule agenda'),
    (0xf0428, 'slide slides deck presentation'),
    (0xf04eb, 'spreadsheet excel csv sheet'),
    (0xf0226, 'pdf'),
    (0xf0dc8, 'write writing draft doc docs document blog report readme copy'),
    (0xf01bc, 'database sql postgres query'),
    (0xf012a, 'chart analytics dashboard metrics usage stats'),
    (0xf0868, 'docker container kubernetes'),
    (0xf048b, 'server ssh hosting'),
    (0xf015f, 'cloud aws gcp azure'),
    (0xf08c6, 'app apps'),
    (0xf059f, 'web website browser chrome firefox page html'),
    (0xf075a, 'music song audio sound spotify'),
    (0xf0567, 'video youtube film'),
    (0xf02e9, 'image picture'),
    (0xf0297, 'game steam'),
    (0xf0349, 'research search find compare investigate'),
    (0xf0474, 'learn explain tutorial study'),
    (0xf0110, 'buy shopping price'),
    (0xf018d, 'terminal kitty shell bash cli'),
    (0xf03d6, 'install update upgrade package dnf'),
    (0xf0493, 'config configuration setup settings'),
    (0xf0174, 'code refactor script function api'),
    (0xf0b79, 'greeting chat discussion conversation hello check-in opinion'),
]
PROGRAMS = {
    'claude': 0xf06a9, 'codex': 0xf06a9, 'grok': 0xf06a9, 'hermes': 0xf06a9,
    'nvim': 0xf0dc8, 'vim': 0xf0dc8, 'nano': 0xf0dc8,
    'btop': 0xf04c5, 'htop': 0xf04c5, 'top': 0xf04c5,
    'ssh': 0xf048b, 'git': 0xf02a2, 'gh': 0xf02a4, 'docker': 0xf0868,
    'dnf': 0xf03d6, 'pip': 0xf03d6, 'npm': 0xf0399, 'node': 0xf0399,
    'python': 0xf0320, 'python3': 0xf0320, 'psql': 0xf01bc,
}
AGENTS = {'claude', 'codex', 'grok', 'hermes'}
SHELLS = {'bash', 'zsh', 'fish', 'sh'}
FOLDER, HOME, TERMINAL = 0xf024b, 0xf02dc, 0xf018d


def rule(code, words):
    # short words must match exactly, so "pr" doesn't match "price"
    return code, re.compile(r'\b(?:' + '|'.join(
        re.escape(w) + (r'\b' if len(w) < 5 else '') for w in words.split()) + ')', re.I)


_rules = [rule(code, words) for code, words in TOPICS]


@lru_cache(maxsize=512)
def topic_icon(title):
    return next((code for code, pat in _rules if pat.search(title)), None)



TITLE_LENGTH = 18  # longest tab name; tabs.conf can change it


def read_settings():
    global TITLE_LENGTH
    ans = dict.fromkeys(('status', 'animation', 'topic_icons', 'close_button', 'split_buttons'), True)
    try:
        with open(os.path.join(config_dir, 'tabs.conf')) as f:
            for line in f:
                key, _, value = line.partition('#')[0].strip().partition(' ')
                if key == 'topic':
                    code, _, words = value.strip().partition(' ')
                    _rules.insert(0, rule(int(code, 16), words))
                if key == 'title_length' and value.strip().isdigit():
                    TITLE_LENGTH = max(4, int(value))
                if key in ans:
                    ans[key] = value.strip().lower() in ('yes', 'y', 'true', 'on')
    except FileNotFoundError:
        pass
    return ans


SETTINGS = read_settings()


def clean(title):
    """Drop the status mark some agents put in front of the title."""
    return re.sub(r'^\s*[\u2800-\u28ff\u2722-\u273f\u00b7*]\s+', '', title).strip()


_programs = {}


def program_in(window):
    """Name of the program running in a pane, looked up at most every 2 seconds."""
    now = monotonic()
    when, name = _programs.get(window.id, (0, ''))
    if now - when > 2:
        try:
            # Agents run helpers (git, gh...) in the same pane, so look for the agent first
            words = [os.path.basename(arg) for p in window.child.foreground_processes for arg in (p['cmdline'] or ())[:3]]
            name = next((w for w in words if w in AGENTS), '') or \
                os.path.basename((window.child.foreground_cmdline or [''])[0]).lstrip('-')
        except Exception:
            name = ''
        if len(_programs) > 200:
            _programs.clear()
        _programs[window.id] = now, name
    return name


def state_of(window):
    if not SETTINGS['status']:
        return ''
    r = window.program_status.most_urgent()
    state = r.state.name if r is not None and r.state.name in URGENCY else ''
    if state == 'working' and r.app == 'claude-code':
        main = window.program_status.records.get('')
        if main is None or main.state.name != 'working':
            return ''  # only something it left running is still "working"; the chat itself is finished
        if has_replied(window):
            return '' if getattr(window, 'claude_reply_seen', False) else 'done'
    return state


def has_replied(window):
    """Claude stays "working" after a reply that left something running, but says so in the message:
    "1 shell still running", "1 shell, 1 monitor still running"."""
    main = window.program_status.records.get('')
    return main is not None and bool(re.fullmatch(r'\d+ [\w ]+(, \d+ [\w ]+)* still running', main.msg or ''))


def is_agent(window):
    return window.program_status.most_urgent() is not None or program_in(window) in AGENTS


def main_window(tab):
    """The pane a tab is named after: an agent if there is one, whichever pane is focused."""
    active = tab.active_window
    if active is None or is_agent(active):
        return active
    agents = [w for w in tab if is_agent(w)]
    return max(agents, key=lambda w: (w.last_focused_at, -w.id)) if agents else active


def tab_state(tab):
    return max((state_of(w) for w in tab), key=lambda s: URGENCY.get(s, 0), default='')


def topic_or_program_icon(title, program):
    if not SETTINGS['topic_icons']:
        return PROGRAMS.get(program, TERMINAL)
    if program in SHELLS:
        if title in ('~', '/home') or title.endswith(': ~') or title.endswith(':~'):
            return HOME
        return FOLDER if '/' in title else topic_icon(title) or TERMINAL
    if title.lower() in ('claude code', *AGENTS):  # no topic yet
        return PROGRAMS['claude']
    return topic_icon(title) or PROGRAMS.get(program, TERMINAL)


def frame():
    return int(monotonic() / TICK) if SETTINGS['animation'] else 5


def badge_for(state):
    """The small mark after the title. Working has none: the topic icon glows instead."""
    if state == 'blocked':
        return BELL_RINGING if frame() // 5 % 2 else BELL
    return {'done': CHECK, 'error': FAILED}.get(state, ' ')


def glow():
    return '%02X%02X%02X' % GLOW[frame() % len(GLOW)]


def shorten(title, room):
    if room < 3:
        return ''
    if fdt.wcswidth(title) > room:
        cut = title[:fdt.truncate_point_for_length(title, room - 1)]
        word = cut.rpartition(' ')[0]  # end on a whole word when that keeps most of it
        if title[len(cut):len(cut) + 1] not in ('', ' ') and len(word) >= len(cut) * 0.6:
            cut = word
        return cut.rstrip(' ,.:;-&') + '…'
    return title


_info = {}  # tab id -> (state, program), filled in just before each redraw


def draw_title(data):  # called by kitty for {custom} in tab_title_template
    title, fmt = clean(str(data['title'])), data['fmt']
    state, program = _info.get(data['tab'].tab_id, ('', ''))
    look = LOOKS.get(state)
    icon = chr(topic_or_program_icon(title, program))
    end = f' {CLOSE} ' if SETTINGS['close_button'] else ''
    # agents always keep room for the mark, so tabs don't change width when work starts
    badge = badge_for(state) if state or program in AGENTS else ''
    # Shorten the title ourselves so the close button is never cut off
    title = shorten(title, min(TITLE_LENGTH, data['max_title_length'] - 8 - len(end) - 2 * len(badge)))
    text = getattr(fmt.fg, '_' + look[3]) if look and look[3] else fmt.fg.tab
    if badge:
        badge = f'{getattr(fmt.fg, "_" + look[2]) if look else ""}{badge}{text} '
    if state == 'working':
        icon = f'{getattr(fmt.fg, "_" + glow())}{icon}{text}'
    return f'{text}{icon}  {title}{" " if title else ""}{badge}{end}'


def draw_window_title(data):  # pane title bars, via window_title_bar.py
    window = fdt.get_boss().window_id_map.get(data.window_id)
    if window is None:
        return data.title
    title, state = clean(data.title), state_of(window)
    look = LOOKS.get(state)
    colour = lambda c: f'\x1b[38:2:{int(c[:2], 16)}:{int(c[2:4], 16)}:{int(c[4:], 16)}m'
    columns = window._title_bar_screen.screen.columns
    title = shorten(title, columns - 10)
    gap = ' ' * max(1, columns - 8 - fdt.wcswidth(title))
    icon, badge = chr(topic_or_program_icon(title, program_in(window))), badge_for(state)
    if look:
        badge = colour(look[2]) + badge + '\x1b[39m'
    if state == 'working':
        icon = colour(glow()) + icon + '\x1b[39m'
    return f' {icon}  {title} {badge}{gap}' + (CLOSE if SETTINGS['close_button'] else '')


# ---- Hooks into kitty itself. Kitty has no official way to add buttons or tab colours,
# so these wrap its own functions. Each fails on its own: if a kitty update breaks one,
# that feature goes away and everything else keeps working.

def wrap(cls, name, make):
    current = cls.__dict__[name]
    original = getattr(getattr(current, 'fget', current), 'kitty_tabs_original', current)
    new = make(original.fget if isinstance(original, property) else original)
    new.kitty_tabs_original = original  # so a config reload never wraps twice
    setattr(cls, name, property(new) if isinstance(original, property) else new)


def guarded(feature):
    def decorate(install):
        try:
            install()
        except Exception as e:
            fdt.log_error_string(f'tabs: {feature} unavailable: {e!r}')
    return decorate


def char_near(screen, row, col, chars):
    """Which of chars is at this cell or right beside it, so buttons are easy to hit."""
    line = screen.line(row)
    for c in (col, col - 1, col + 1):
        if 0 <= c < screen.columns and line[c] in chars:
            return line[c]
    return ''


def split(down=False):
    """Open a second kitty window with its own tabs beside this one, which keeps all of its tabs.
    The Quick Terminal GNOME add-on puts the two next to each other; without it, split in place
    rather than leave a loose window."""
    try:
        placed = subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.gnome.Shell',
                        '--object-path', '/local/vivi/QuickTerminal',
                        '--method', 'local.vivi.QuickTerminal.SplitNext', 'true' if down else 'false'],
                       capture_output=True, timeout=0.6).stdout.strip() == b'()'  # kitty hides exit codes
    except (OSError, subprocess.TimeoutExpired):
        placed = False
    where = '--type=os-window' if placed else f'--location={"hsplit" if down else "vsplit"}'
    fdt.get_boss().launch(where, '--cwd=current')


@guarded('tab names, colours and split buttons')
def _():
    from kitty.tabs import Tab, TabManager

    def make_data(original):
        def data_for_tab_bar(self, *a, **kw):
            data = original(self, *a, **kw)
            try:
                w, state = main_window(self), tab_state(self)
                _info[self.id] = state, program_in(w) if w else ''
                changes = {}
                if w is not None and not self.name:
                    changes['title'] = w.title or data.title
                look = LOOKS.get(state)
                if look and look[0] is not None:
                    changes.update(active_bg=look[0], inactive_bg=look[1])
                return data._replace(**changes)
            except Exception as e:
                fdt.log_error_string(f'tabs: {e!r}')
                return data
        return data_for_tab_bar
    wrap(Tab, 'data_for_tab_bar', make_data)

    def make_bar(original):
        def tab_bar_data(self):
            tabs = original(self)
            if SETTINGS['split_buttons'] and tabs and tabs[-1].tab_id < 0:
                if monotonic() < getattr(self, 'split_menu_until', 0):
                    room = self.tab_bar.screen.columns // len(tabs) - 4
                    title = f'+  {SPLIT_RIGHT} right  {SPLIT_DOWN} down '
                    if room < len(title):
                        title = f'+ {SPLIT_RIGHT} {SPLIT_DOWN}'
                    plus = tabs[-1]._replace(title=title)
                    tabs = (*tabs[:-1], plus)
            return tabs
        return tab_bar_data
    wrap(TabManager, 'tab_bar_data', make_bar)
    TabManager.kitty_tabs_split = staticmethod(split)  # for split.py


@guarded('tab bar buttons')
def _():
    from kitty.tabs import TabManager

    def unfold(tm, show):
        """Show the split choices beside the +, or tuck them away."""
        tm.split_menu_until = monotonic() + 6 if show else 0
        tm.mark_tab_bar_dirty()
        if show:
            fdt.add_timer(lambda *a: tm.mark_tab_bar_dirty(), 6.1, False)

    def button_at(tm, x, y):
        bar = tm.tab_bar
        tab_id = bar.tab_id_at(int(x), int(y))
        if tab_id == 0:
            return None
        col, row, _ = bar.cell_at(x, y)
        if tab_id < 0:  # the + and, once unfolded, the words beside the split icons count too
            line = bar.screen.line(row)
            for c in range(col, -1, -1):
                if line[c] == '+':
                    return ('+', tab_id)
                if line[c] in (SPLIT_RIGHT, SPLIT_DOWN):
                    return (line[c], tab_id)
            return None
        ch = char_near(bar.screen, row, col, CLOSE)
        return (ch, tab_id) if ch else None

    def make(original):
        def handle_tab_bar_mouse(self, x, y, button, modifiers, action):
            try:
                if button == fdt.GLFW_MOUSE_BUTTON_RIGHT and SETTINGS['split_buttons']:
                    hit = button_at(self, x, y)
                    if hit and hit[1] < 0:
                        if action == fdt.GLFW_PRESS:
                            unfold(self, monotonic() >= getattr(self, 'split_menu_until', 0))
                        return
                if button == fdt.GLFW_MOUSE_BUTTON_LEFT:
                    hit = button_at(self, x, y)
                    if hit and hit[0] == '+':
                        unfold(self, False)
                        hit = None  # kitty opens the new tab
                    if action == fdt.GLFW_PRESS:
                        self.pressed_button = hit
                        if hit:
                            return
                    elif action == fdt.GLFW_RELEASE:
                        pressed, self.pressed_button = getattr(self, 'pressed_button', None), None
                        if pressed:
                            if pressed == hit:
                                ch, tab_id = hit
                                tab = self.tab_for_id(tab_id) if ch == CLOSE else None
                                if ch != CLOSE:
                                    unfold(self, False)
                                    split(down=ch == SPLIT_DOWN)
                                elif tab is not None:
                                    fdt.get_boss().close_tab(tab)
                            return
            except Exception as e:
                fdt.log_error_string(f'tabs: {e!r}')
            return original(self, x, y, button, modifiers, action)
        return handle_tab_bar_mouse
    wrap(TabManager, 'handle_tab_bar_mouse', make)


@guarded('pane close button')
def _():
    from kitty.tabs import TabManager

    def on_close(window_id, x):
        window = fdt.get_boss().window_id_map.get(window_id)
        bar = window._title_bar_screen if window else None
        if bar is None or not SETTINGS['close_button']:
            return False
        g = bar.geometry
        columns = bar.screen.columns
        return (x - g.left) >= (g.right - g.left) * (columns - 3) / columns

    def make(original):
        def handle_window_title_bar_mouse(self, window_id, x, y, button, modifiers, action):
            try:
                if button == fdt.GLFW_MOUSE_BUTTON_LEFT:
                    hit = window_id if on_close(window_id, x) else 0
                    if action == fdt.GLFW_PRESS:
                        self.pressed_pane = hit
                        if hit:
                            return
                    elif action == fdt.GLFW_RELEASE:
                        pressed, self.pressed_pane = getattr(self, 'pressed_pane', 0), 0
                        if pressed:
                            if pressed == hit:
                                boss = fdt.get_boss()
                                boss.mark_window_for_close(boss.window_id_map[hit])
                            return
            except Exception as e:
                fdt.log_error_string(f'tabs: {e!r}')
            return original(self, window_id, x, y, button, modifiers, action)
        return handle_window_title_bar_mouse
    wrap(TabManager, 'handle_window_title_bar_mouse', make)


@guarded('live status')
def _():
    from kitty.tabs import TabManager
    from kitty.window import Window

    old = getattr(TabManager, 'kitty_tabs_timer', None)
    if old:
        fdt.remove_timer(old)
    TabManager.kitty_tabs_timer = None

    def tick(timer_id=None):
        """Redraw while something is pulsing; stop the clock when nothing is."""
        moving = False
        for tm in fdt.get_boss().all_tab_managers:
            if any(tab_state(tab) in ('working', 'blocked') for tab in tm):
                moving = True
                tm.mark_tab_bar_dirty()
                if tm.active_tab is not None and len(tm.active_tab) > 1:
                    tm.active_tab.update_window_title_bars()
        if not moving and TabManager.kitty_tabs_timer:
            fdt.remove_timer(TabManager.kitty_tabs_timer)
            TabManager.kitty_tabs_timer = None

    def start_clock():
        if SETTINGS['animation'] and SETTINGS['status'] and not TabManager.kitty_tabs_timer:
            TabManager.kitty_tabs_timer = fdt.add_timer(tick, TICK, True)

    def seen(tab):
        for w in tab:
            if getattr(w, 'is_visible_in_layout', True):
                w.program_status_seen_by_user()
                w.claude_reply_seen = True

    def make_status(original):
        def program_status_changed(self):
            original(self)
            tab = self.tabref()
            if tab is None:
                return
            if not has_replied(self):
                self.claude_reply_seen = False
            if state_of(self) in ('done', 'error') and any(w.is_focused for w in tab):
                seen(tab)  # finished while you were looking at it
                tab.mark_tab_bar_dirty()
                return
            if len(tab) > 1:
                tab.update_window_title_bars()
            if state_of(self) in ('working', 'blocked'):
                start_clock()
        return program_status_changed
    wrap(Window, 'program_status_changed', make_status)

    def make_focus(original):
        def focus_changed(self, focused):
            original(self, focused)
            tab = self.tabref()
            if focused and tab is not None:
                seen(tab)
        return focus_changed
    wrap(Window, 'focus_changed', make_focus)

    fdt.add_timer(lambda *a: start_clock(), 0.5, False)  # pick up work already running


@guarded('notifications')
def _():
    """Tell the notification scripts which pane you are looking at, and let a click on a
    notification bring its pane forward (it sets the user variable claude_card_open)."""
    from kitty.window import Window
    looking_at = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/tmp', f'kitty-looking-at-{os.getpid()}')

    def note(window_id):
        with open(looking_at + '.new', 'w') as f:
            f.write(str(window_id))
        os.replace(looking_at + '.new', looking_at)

    def make_focus(original):
        def focus_changed(self, focused):
            original(self, focused)
            try:
                if focused:
                    note(self.id)
                    Window.kitty_tabs_looking = self.id
                elif getattr(Window, 'kitty_tabs_looking', 0) == self.id:
                    note(0)
                    Window.kitty_tabs_looking = 0
            except OSError:
                pass
        # keep the wrapper for 'live status' beneath this one
        focus_changed.kitty_tabs_original = getattr(original, 'kitty_tabs_original', original)
        return focus_changed
    Window.focus_changed = make_focus(Window.__dict__['focus_changed'])

    def make_var(original):
        def set_user_var(self, key, val):
            if key == 'claude_card_open':
                token = val.decode('utf-8', 'replace') if isinstance(val, bytes) else (val or '')
                fdt.get_boss().set_active_window(self, switch_os_window_if_needed=True, activation_token=token)
                return
            return original(self, key, val)
        return set_user_var
    wrap(Window, 'set_user_var', make_var)

    window = fdt.get_boss().active_window
    focused = fdt.current_focused_os_window_id()
    note(window.id if window is not None and focused else 0)
    Window.kitty_tabs_looking = window.id if window is not None and focused else 0


PICTURES = '\U000f02e9'  # drawn in Claude's prompt box by the picture-button mod
# Drawn above it by the prompt-list mod, three cells apart: list, up, down, and the keys they stand for
PROMPT_BUTTONS = {'\U000f035c': 'alt+up', '\U000f0143': 'ctrl+up', '\U000f0140': 'ctrl+down'}


def open_picture_tray(window):
    """Slide up pictures.py over this window, with the chat still showing behind it."""
    import json
    import os
    import tempfile
    from hashlib import sha256
    from time import monotonic
    from kitty.fast_data_types import cell_size_for_window, get_boss
    from kitty.window import Window
    boss = get_boss()
    now = monotonic()
    if now - getattr(Window, 'picture_tray_opened', -9) < 1:
        return  # a double click: one tray is enough
    Window.picture_tray_opened = now
    try:  # keep the text or picture that is on the clipboard right now
        mimes = boss.clipboard.get_available_mime_types_for_paste()
        types = {'text/plain': '.txt', 'image/png': '.png', 'image/jpeg': '.jpg', 'image/webp': '.webp'}
        mime = next((m for m in types if m in mimes), None)
        if mime and 'x-kde-passwordManagerHint' not in mimes:  # never a password
            chunks = []
            boss.clipboard.get_mime(mime, chunks.append)
            data = b''.join(chunks)
            folder = os.path.expanduser('~/.cache/picture-tray/copied')
            os.makedirs(folder, mode=0o700, exist_ok=True)
            name = f'{folder}/{sha256(data).hexdigest()[:24]}'
            ext = types[mime]
            fits = ext != '.txt' or (data.strip() and len(data) <= 200000)
            if data and fits and not os.path.exists(name + ext) and not os.path.exists(name + '.dup'):
                with open(os.open(name + ext, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'wb') as f:
                    f.write(data)
    except Exception as e:
        print('picture tray clipboard:', e)
    screen = window.screen
    given = {'lines': [screen.line(y).as_ansi() for y in range(screen.lines)],
             'cell': cell_size_for_window(window.os_window_id)}
    fd, path = tempfile.mkstemp(prefix='picture-tray-', dir=os.environ.get('XDG_RUNTIME_DIR'))
    with os.fdopen(fd, 'w') as f:
        json.dump(given, f)
    boss.combine(f'kitten pictures.py {path}', window)


def _install_picture_button():
    """Claude captures the mouse, so catch clicks on its picture icon before they reach it."""
    from kitty.fast_data_types import GLFW_MOUSE_BUTTON_LEFT
    from kitty.window import Window
    original = getattr(Window.on_mouse_event, 'original', Window.on_mouse_event)

    def on_icon(window):
        pos = window.current_mouse_position()
        if not pos:
            return False
        x, y, screen = pos['cell_x'], pos['cell_y'], window.screen
        # only the prompt box's own icon, which sits near the bottom right corner
        if y < screen.lines - 12 or x < screen.columns - 14:
            return False
        line = screen.line(y)
        return any(line[c] == PICTURES for c in range(max(0, x - 7), min(screen.columns, x + 2)))

    def prompt_key_at(window):
        """The key a button of the prompt-list mod stands for, if the pointer is on one."""
        pos = window.current_mouse_position()
        if not pos or pos['cell_y'] < window.screen.lines // 2:
            return None
        x, line, columns = pos['cell_x'], window.screen.line(pos['cell_y']), window.screen.columns
        for c in range(max(0, x - 1), min(columns, x + 2)):
            if line[c] in PROMPT_BUTTONS:
                first = c - 3 * list(PROMPT_BUTTONS).index(line[c])
                if first >= 0 and first + 6 < columns and [line[first + i] for i in (0, 3, 6)] == list(PROMPT_BUTTONS):
                    return PROMPT_BUTTONS[line[c]]
        return None

    def on_mouse_event(self, event):
        try:
            if event['button'] == GLFW_MOUSE_BUTTON_LEFT and not event['mods'] and (key := prompt_key_at(self)):
                if event['repeat_count'] == -1:  # button released
                    self.send_key(key)
                return True
            if event['button'] == GLFW_MOUSE_BUTTON_LEFT and not event['mods'] and on_icon(self):
                if event['repeat_count'] == -1:  # button released
                    open_picture_tray(self)
                return True
        except Exception as e:
            print('picture button:', e)
        return original(self, event)

    on_mouse_event.original = original
    Window.on_mouse_event = on_mouse_event


try:
    _install_picture_button()
except Exception as e:
    print('picture button unavailable:', e)
