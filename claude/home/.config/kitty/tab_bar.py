# Chrome-like tabs: a topic icon instead of a number, plus a clickable close button.
# To change icons, edit TOPICS: (icon code, words). First match wins; a word also
# matches longer words that start with it ("notif" matches "notifications").
# Icon codes: nerdfonts.com/cheat-sheet, "md" set.
import re
from functools import lru_cache

CLOSE = '\U000f0156'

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
    (0xf0070, 'baton liquidity treasury bank payment collateral fx'),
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
    (0xf08c6, 'amazity app apps'),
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
SHELLS = {'bash', 'zsh', 'fish', 'sh'}
FOLDER, HOME, TERMINAL = 0xf024b, 0xf02dc, 0xf018d

_rules = [(code, re.compile(r'\b(?:' + '|'.join(
    # short words must match exactly, so "pr" doesn't match "price"
    re.escape(w) + (r'\b' if len(w) < 5 else '') for w in words.split()) + ')', re.I))
    for code, words in TOPICS]


@lru_cache(maxsize=512)
def topic_icon(title):
    return next((code for code, pat in _rules if pat.search(title)), None)


def clean(title):
    """Drop the status mark Claude puts in front; report whether it was the busy spinner."""
    m = re.match(r'\s*([\u2800-\u28ff\u2722-\u273f\u00b7*])\s+', title)
    if not m:
        return title.strip(), False
    return title[m.end():].strip(), '\u2800' <= m.group(1) <= '\u28ff'


def pick_icon(title, exe):
    exe = exe.rsplit('/', 1)[-1]
    if exe in SHELLS:
        if title in ('~', '/home') or title.endswith(': ~') or title.endswith(':~'):
            return HOME
        return FOLDER if '/' in title else topic_icon(title) or TERMINAL
    return topic_icon(title) or PROGRAMS.get(exe, TERMINAL)


def draw_title(data):
    from kitty.fast_data_types import truncate_point_for_length, wcswidth
    title, busy = clean(str(data['title']))
    try:
        exe = str(data['tab'].active_oldest_exe or '')
    except Exception:
        exe = ''
    icon = chr(pick_icon(title, exe))
    fmt = data['fmt']
    if busy:  # gold icon while Claude is working
        icon = f'{fmt.fg._D9B26A}{icon}{fmt.fg.tab}'
    # Shorten the title ourselves so the close button is never cut off
    room = min(28, data['max_title_length'] - 11)
    if room < 3:
        title = ''
    elif wcswidth(title) > room:
        title = title[:truncate_point_for_length(title, room - 1)].rstrip() + '…'
    return f'{icon}  {title}{" " if title else ""} {CLOSE} '


def _install_close_button():
    from kitty import fast_data_types as f
    from kitty.tabs import TabManager
    # On config reload, wrap kitty's own handler again rather than our old wrapper
    original = getattr(TabManager.handle_tab_bar_mouse, 'original', TabManager.handle_tab_bar_mouse)

    def tab_whose_close_is_at(tm, x, y):
        bar = tm.tab_bar
        tab_id = bar.tab_id_at(int(x), int(y))
        if tab_id <= 0:
            return 0
        col, row, _ = bar.cell_at(x, y)
        line = bar.screen.line(row)
        # the button plus one cell each side, so it's easy to hit
        near = range(max(0, col - 1), min(bar.screen.columns, col + 2))
        return tab_id if any(line[c] == CLOSE for c in near) else 0

    def handle_tab_bar_mouse(self, x, y, button, modifiers, action):
        try:
            if button == f.GLFW_MOUSE_BUTTON_LEFT:
                hit = tab_whose_close_is_at(self, x, y)
                if action == f.GLFW_PRESS:
                    self.close_pressed_on = hit
                    if hit:
                        return
                elif action == f.GLFW_RELEASE:
                    pressed, self.close_pressed_on = getattr(self, 'close_pressed_on', 0), 0
                    if pressed:
                        tab = self.tab_for_id(pressed) if pressed == hit else None
                        if tab is not None:
                            f.get_boss().close_tab(tab)
                        return
        except Exception as e:
            print('tab close button:', e)
        return original(self, x, y, button, modifiers, action)

    handle_tab_bar_mouse.original = original
    TabManager.handle_tab_bar_mouse = handle_tab_bar_mouse


try:
    _install_close_button()
except Exception as e:  # a future kitty may rename things; tabs still work without the button
    print('tab close button unavailable:', e)
