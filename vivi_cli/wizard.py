"""The guided setup ("vivi setup"): pick things, see them change, save. Only Python's own library, so it runs anywhere.

To add a question: add a Step to steps(). Everything it sets goes into the settings file, nothing else.
"""
import copy
import os
import select
import shutil
import signal
import subprocess
import sys
import termios
import time
import tty
import unicodedata

from . import config, plan, theme

G = {'bg': '#0E0B10', 'panel': '#1C1620', 'line': '#2B2229', 'muted': '#8A7E88', 'text': '#D9CFC1', 'bright': '#F2E8DA',
     'accent': '#E0475E', 'soft': '#F2697D', 'deep': '#A3172F', 'sel': '#4A1A28', 'gold': '#D9B26A', 'green': '#93B57F',
     'blue': '#9A96DA', 'magenta': '#C07FC8', 'cyan': '#82B6B2', 'moss': '#1D2A1B', 'dim': '#4A3F48'}


def width(ch):
    return 0 if unicodedata.combining(ch) else 2 if unicodedata.east_asian_width(ch) in 'WF' else 1


class Screen:
    """A grid of coloured letters. Everything is drawn here first, then shown in one go."""

    def __init__(self, w, h, ink, back):
        self.w, self.h, self.ink, self.back = w, h, ink, back
        self.cells = [[(' ', ink, back, False)] * w for _ in range(h)]
        self.spots = []  # (x0, y0, x1, y1, action) for the mouse

    def put(self, x, y, text, ink=None, back=None, bold=False, limit=None):
        end = min(self.w, x + limit if limit is not None else self.w)
        for ch in text:
            n = width(ch)
            if x + n > end:
                break
            if 0 <= y < self.h and x >= 0 and n:
                under = self.cells[y][x]
                self.cells[y][x] = (ch, ink or self.ink, back or under[2], bold)
                if n == 2:
                    self.cells[y][x + 1] = ('', ink or self.ink, back or under[2], bold)
            x += n
        return x

    def fill(self, x, y, w, h, back):
        for row in range(max(0, y), min(self.h, y + h)):
            for col in range(max(0, x), min(self.w, x + w)):
                self.cells[row][col] = (' ', self.ink, back, False)

    def box(self, x, y, w, h, line, back=None):
        if back:
            self.fill(x, y, w, h, back)
        self.put(x, y, '╭' + '─' * (w - 2) + '╮', line)
        for row in range(y + 1, y + h - 1):
            self.put(x, row, '│', line)
            self.put(x + w - 1, row, '│', line)
        self.put(x, y + h - 1, '╰' + '─' * (w - 2) + '╯', line)

    def ansi(self):
        def code(c):
            return ';'.join(map(str, theme.rgb(c)))
        out, last = ['\033[?2026h\033[H'], None
        for y, row in enumerate(self.cells):
            out.append(f'\033[{y + 1};1H')
            for ch, ink, back, bold in row:
                if (ink, back, bold) != last:
                    out.append(f'\033[0;{"1;" if bold else ""}38;2;{code(ink)};48;2;{code(back)}m')
                    last = ink, back, bold
                out.append(ch)
        return ''.join(out) + '\033[0m\033[?2026l'

    def svg(self, size=16):
        """The same picture as a file, for the README."""
        cw, ch_ = size * 0.6, size * 1.3
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w * cw:.0f}" height="{self.h * ch_:.0f}" '
               f'font-family="JetBrainsMono Nerd Font Mono,JetBrains Mono,DejaVu Sans Mono,monospace" font-size="{size}">'
               f'<rect width="100%" height="100%" fill="{self.back}"/>']
        for y, row in enumerate(self.cells):
            x = 0
            while x < self.w:
                start, back = x, row[x][2]
                while x < self.w and row[x][2] == back:
                    x += 1
                if back != self.back:
                    out.append(f'<rect x="{start * cw:.1f}" y="{y * ch_:.1f}" width="{(x - start) * cw + .4:.1f}" height="{ch_ + .4:.1f}" fill="{back}"/>')
            for x, (ch, ink, _, bold) in enumerate(row):
                if ch.strip():
                    safe = ch.replace('&', '&amp;').replace('<', '&lt;')
                    out.append(f'<text x="{x * cw:.1f}" y="{y * ch_ + size:.1f}" fill="{ink}"{" font-weight=\"bold\"" if bold else ""}>{safe}</text>')
        return ''.join(out) + '</svg>'


class Row:
    """One line you can change: a switch, a number, or a choice."""

    def __init__(self, section, key, label, hint='', step=None, options=None, show=str):
        self.section, self.key, self.label, self.hint = section, key, label, hint
        self.step, self.options, self.show = step, options, show


class Step:
    def __init__(self, name, title, intro, rows=None, options=None, get=None, set=None, typing=None, hear=False):
        self.name, self.title, self.intro = name, title, intro
        self.rows, self.options, self.get, self.set = rows, options, get, set
        self.typing, self.hear = typing, hear  # typing: (value that opens a text box, question, check)
        self.at = 0


class Wizard:
    def __init__(self, cfg, first=False):
        self.cfg, self.first = copy.deepcopy(cfg), first
        self.start = copy.deepcopy(cfg)
        self.size = shutil.get_terminal_size((100, 30))
        self.n, self.text, self.error, self.scroll = 0, None, '', 0
        self.start_choice = 'keep'
        self.born, self.pause = time.monotonic(), None  # pause: seconds until the picture moves again
        self.steps = self.make_steps()

    # ── the questions ──

    def make_steps(self):
        def one(section, key):
            return (lambda: self.cfg[section][key]), (lambda v: self.cfg[section].__setitem__(key, v))

        def start(value):
            self.start_choice = value
            self.cfg = copy.deepcopy(self.start) if value == 'keep' else config.load_preset(value) if value != 'essentials' else config.defaults()
        keep = ('keep', 'The suggested setup' if self.first and self.start == config.defaults() else 'Start from what I have',
                'Terminal, tabs, sounds and Claude')
        if not (self.first and self.start == config.defaults()):
            keep = (*keep[:2], 'Your settings today. Change only what you want')
        starts = [keep, ('minimal', 'Just the looks', 'Colours, tabs and status line'),
                  ('everything', 'Everything', 'The desktop, Firefox and typing help too'),
                  ('vivi', "Vivi's own setup", 'The setup this project started from')]
        if keep[1] != 'The suggested setup':
            starts.insert(1, ('essentials', 'The suggested setup', 'Back to how vivi-cli comes'))

        themes = [(s, theme.load(s).name, theme.load(s).about) for s in theme.available()]

        def set_theme(value):  # a colour picked for one theme rarely suits the next
            look = self.cfg['look']
            if value != look['theme']:
                look['accent'] = self.start['look']['accent'] if value == self.start['look']['theme'] else ''
            look['theme'] = value

        def accents():
            th = theme.load(self.cfg['look']['theme'])
            mine = self.cfg['look']['accent']
            out = [('', "The theme's own", '')] + [(th[c], c.capitalize(), '') for c in theme.COLOURS if c != 'accent' and th[c] != th['accent']]
            if mine and mine not in [v for v, *_ in out]:
                out.append((mine, mine, 'yours'))
            return out + [('type', 'Type my own…', 'like #FF8800')]

        def own_colour(text):
            value = text if text.startswith('#') else '#' + text
            return config.check('look', 'accent', value.upper(), '', 'setup')

        def answers():
            mine = self.cfg['agents']['answers']
            out = [('default', 'As they come', 'No extra instructions'),
                   ('short', 'Short and to the point', 'The answer first, details only if you ask'),
                   ('teach', 'Teach me', 'Plain words, explains as it goes')]
            if mine not in plan.ANSWERS:
                out.append((mine, mine, 'yours'))
            return out + [('type', 'In my own words…', 'Write one sentence')]

        sound_words = {'bell': 'A cathedral bell', 'organ': 'A church organ', 'jazz': 'A bit of jazz', 'violin': 'A violin phrase', 'none': 'Silence'}

        def sounds():
            mine = self.cfg['sounds']['claude']
            out = [(s, s.capitalize() if s != 'none' else 'No sound', sound_words.get(s, '')) for s in config.sound_packs()]
            return out if mine in config.sound_packs() else out[:-1] + [(mine, 'My own', mine), out[-1]]

        def pictures():
            from .greeting import load_art
            mine, out = self.cfg['greeting']['art'], []
            for name in config.arts():
                try:
                    art = load_art(name, theme.load('gothic'))
                except config.ConfigError:
                    continue  # one broken file shouldn't stop the setup
                out.append((name, name.replace('-', ' ').capitalize() if art else 'No picture', art.about[:45] if art else 'Only the settings'))
            if mine not in config.arts():
                out.append((mine, 'My own', mine[-45:]))
            return out + [('type', 'Use a file of mine…', 'Any drawing made of letters')]

        percent = lambda v: f'{round(v * 100)}%'  # noqa: E731
        R = Row
        steps = [
            Step('Start', 'Welcome', 'Make your terminal and AI assistants yours. Nothing changes until the last step.',
                 options=lambda: starts, get=lambda: self.start_choice, set=start),
            Step('Theme', 'Pick a theme', 'Move up and down: the preview changes with you.', options=lambda: themes, get=one('look', 'theme')[0], set=set_theme),
            Step('Colour', 'Your main colour', 'Used for the active tab, buttons and your own messages.', options=accents,
                 get=one('look', 'accent')[0], set=one('look', 'accent')[1], typing=('type', 'Your colour, like #FF8800', own_colour)),
            Step('Terminal', 'The terminal', 'The window everything happens in (kitty).', rows=[
                R('terminal', 'enabled', 'Set up the terminal', 'Off = keep your own terminal as it is'),
                R('terminal', 'font_size', 'Text size', 'Bigger number, bigger letters', step=1),
                R('terminal', 'opacity', 'See-through', '100% is solid', step=0.05, show=percent),
                R('terminal', 'cursor', 'Cursor', 'The blinking mark where you type', options=['beam', 'block', 'underline']),
                R('tabs', 'topic_icons', 'Topic icons on tabs', 'An icon for what each chat is about'),
                R('tabs', 'animation', 'Glow while working', 'The tab pulses while Claude works'),
                R('tabs', 'close_button', 'X on every tab', 'Close tabs with one click'),
                R('shell', 'prompt', 'Coloured prompt', 'Folder, git branch and time'),
                R('shell', 'better_commands', 'Nicer ls and cat', 'Colours, icons, search with Ctrl+R'),
                R('terminal', 'dropdown', 'Drop-down terminal', f'{self.cfg["shortcuts"]["dropdown_terminal"] or "A shortcut"} slides one down from the top'),
                R('terminal', 'default_terminal', 'Use it everywhere', 'Other apps open this terminal too')]),
            Step('Assistants', 'Your assistants', 'Which ones should match your theme?', rows=[
                R('agents', 'claude', 'Claude Code', 'Theme, status line, alerts and extras'),
                R('agents', 'codex', 'OpenAI Codex', 'Theme, footer and alerts'),
                R('agents', 'grok', 'Grok', 'Status line only')]),
            Step('Answers', 'How should they talk to you?', 'Added to the notes your assistants read before every chat.', options=answers,
                 get=one('agents', 'answers')[0], set=one('agents', 'answers')[1],
                 typing=('type', 'Finish the sentence: "When you answer me, …"', lambda t: t)),
            Step('Sounds', 'When a chat finishes', 'One sound for "finished", another for "I need you". Press space to hear them.',
                 options=sounds, get=one('sounds', 'claude')[0], set=one('sounds', 'claude')[1], hear=True),
            Step('Picture', 'Your picture', 'Type vivi-cli any time to see your setup next to it.', options=pictures,
                 get=one('greeting', 'art')[0], set=one('greeting', 'art')[1],
                 typing=('type', 'Your text file, like ~/my-art.txt', lambda t: config.check('greeting', 'art', t, '', 'setup'))),
            Step('Extras', 'Extras for Claude', 'Small things that save time. Switch off what you don\'t want.', rows=[
                R('claude', 'status_line', 'Status line', 'Model, memory used and limits'),
                R('claude', 'coloured_messages', 'Your messages in colour', 'Easy to spot when you scroll back'),
                R('claude', 'chat_cards', 'Reply cards', 'Answer a finished chat from a small card'),
                R('claude', 'prompt_list', 'Jump to earlier questions', 'Ctrl+Shift+Up, or Alt+Up for a list'),
                R('claude', 'file_cards', 'Files in replies', 'Play sounds, see pictures, one-click links'),
                R('claude', 'widgets', 'Widgets', 'Charts, cards and drawings when they help'),
                R('terminal', 'picture_tray', 'Picture tray', 'Recent screenshots, one click away'),
                R('claude', 'latest_command', '/latest command', 'Attaches your newest screenshot or download'),
                R('claude', 'desktop_app_look', 'Claude desktop app too', 'The theme there, with a rose backdrop'),
                R('claude', 'voice', 'Talk instead of type', 'Hold space and speak'),
                R('claude', 'ask_to_trust_folders', 'Ask before trusting folders', 'Safer on: a download can carry its own code')]),
        ]
        if plan.has_gnome():
            steps.append(Step('Desktop', 'Your desktop', 'Optional. Your wallpaper is never touched.', rows=[
                R('desktop', 'colours', 'Theme colours', 'Top bar, menus and apps'),
                R('desktop', 'folder_icons', 'Coloured folders', 'Papirus icons that match the theme'),
                R('desktop', 'cursor', 'Mouse pointer', 'Bibata, rounded and black'),
                R('desktop', 'alert_sounds', 'Soft alert sounds', 'A small bell for system alerts'),
                R('desktop', 'tiling', 'Window layouts', 'Drag a window to snap it in place'),
                R('desktop', 'blur', 'Blurred overview', 'Behind the app overview'),
                R('desktop', 'firefox', 'Firefox colours', 'Tabs and toolbar'),
                R('desktop', 'system_info', 'btop and fastfetch', 'Theme for the system monitors'),
                R('desktop', 'screens', 'Screen shortcuts', 'Super+Ctrl+arrows place it by a monitor'),
                R('typing', 'fix_it_key', 'Fix-typos key', f'{self.cfg["shortcuts"]["fix_typos"] or "A shortcut"} fixes your typing (uses some Claude)')]))
        steps.append(Step('Finish', 'Ready?', 'This is what you chose.', options=lambda: [
            ('apply', 'Save and use it', 'Old files are kept: "vivi undo" takes it back'),
            ('save', 'Only save', 'Use it later with "vivi apply"')], get=lambda: self.choice, set=lambda v: setattr(self, 'choice', v)))
        self.choice = 'apply'
        return steps

    # ── drawing ──

    @property
    def step(self):
        return self.steps[self.n]

    def draw(self):
        W, H = self.size
        try:
            th = theme.load(self.cfg['look']['theme'], self.cfg['look']['accent'])
        except theme.ThemeError:
            th = theme.load('gothic')
        paint = theme.Recolour(th)
        c = {k: paint.hex(v) for k, v in G.items()}
        s = Screen(W, H, c['text'], c['bg'])
        if W < 58 or H < 18:
            s.put(1, 1, 'Make this window a little bigger', c['bright'], bold=True)
            s.put(1, 2, f'{W}x{H} now, 58x18 or more needed', c['muted'])
            return s
        beside = W >= 104
        left = 50 if beside else W - 6

        s.put(3, 1, '✦', c['accent'], bold=True)
        s.put(5, 1, 'vivi-cli', c['bright'], bold=True)
        x = W - 3 - 3 * len(self.steps) + 2
        for i, step in enumerate(self.steps):
            s.put(x + 3 * i, 1, '●' if i <= self.n else '○', c['accent'] if i == self.n else c['muted'], bold=i == self.n)
            s.spots.append((x + 3 * i - 1, 1, x + 3 * i + 1, 1, ('step', i)))
        s.put(3, 3, self.step.title, c['bright'], bold=True)
        y = 4
        for line in wrap(self.step.intro, left):
            s.put(3, y, line, c['muted'])
            y += 1
        y += 1
        bottom = H - 4
        self.draw_list(s, c, 3, y, left, bottom - y, paint)
        if beside and self.step.name == 'Picture':
            self.picture(s, c, th, left + 6, 3, W - left - 9, min(H - 7, 22))
        elif beside:
            self.preview(s, c, left + 6, 3, W - left - 9, min(H - 7, 22))
        self.footer(s, c, H - 2)
        return s

    def items(self):
        st = self.step
        if st.rows:
            return [(r, r.label, r.hint) for r in st.rows]
        return st.options()

    def draw_list(self, s, c, x, y, w, h, paint):
        st, items = self.step, self.items()
        if self.text is not None:
            s.put(x, y, st.typing[1], c['text'])
            s.box(x, y + 1, w, 3, c['accent'])
            shown = self.text[-(w - 5):]
            end = s.put(x + 2, y + 2, shown, c['bright'])
            s.put(end, y + 2, '▏', c['accent'])
            s.put(x, y + 5, self.error or 'Enter to keep it, Esc to go back', c['soft'] if self.error else c['muted'], limit=w)
            return
        if st.name == 'Finish':
            y = self.summary(s, c, x, y, w, h - 5)
            h = 4
        tall = 3 if len(items) * 3 <= h and len(items) < 9 else 2 if len(items) * 2 <= h else 1
        room = max(1, h // tall - (1 if tall == 1 else 0))
        below = min(y + h - 1, y + min(room, len(items)) + 1)  # where the explanation goes when lines are single
        if st.at < self.scroll:
            self.scroll = st.at
        self.scroll = max(self.scroll, st.at - room + 1)
        self.scroll = min(self.scroll, max(0, len(items) - room))
        chosen = st.get() if st.get else None
        for i, (item, label, hint) in list(enumerate(items))[self.scroll:self.scroll + room]:
            on = i == st.at
            back = c['sel'] if on else None
            if on:
                s.fill(x - 1, y, w + 2, min(2, tall), back)
                for k in range(min(2, tall)):
                    s.put(x - 1, y + k, '▌', c['accent'])
            s.spots.append((x - 1, y, x + w, y + tall - 1, ('item', i)))
            ink = c['bright'] if on else c['text']
            if isinstance(item, Row):
                value = self.cfg[item.section][item.key]
                if isinstance(value, bool):
                    s.put(x + 1, y, '━●' if value else '●━', c['green'] if value else c['dim'] if not on else c['muted'], bold=True)
                    s.put(x + 5, y, label, ink, bold=on, limit=w - 5)
                else:
                    s.put(x + 5, y, label, ink, bold=on)
                    shown = f'‹ {item.show(value)} ›'
                    at = x + w - len(shown) - 1
                    s.put(at, y, shown, c['accent'] if on else c['soft'], bold=True)
                    s.spots += [(at - 1, y, at + 1, y, ('nudge', i, -1)), (x + w - 3, y, x + w, y, ('nudge', i, 1))]
            else:
                picked = item == chosen
                mark = c['accent'] if picked else c['muted']
                s.put(x + 1, y, '◆' if picked else '◇', mark, bold=picked)
                at = s.put(x + 5, y, label, ink, bold=on or picked, limit=w - 6)
                if st.name == 'Theme':
                    th = theme.load(item)
                    for k, role in enumerate(('accent', 'green', 'yellow', 'blue', 'magenta', 'cyan')):
                        s.put(x + w - 13 + 2 * k, y, '●', th[role])
                elif st.name == 'Colour' and item.startswith('#'):
                    s.put(x + w - 6, y, '████', item)
                elif tall == 1 and hint:
                    s.put(at + 2, y, hint, c['muted'], limit=x + w - at - 3)
            if tall >= 2:
                s.put(x + 5, y + 1, hint, c['muted'] if not on else paint.hex('#A39AA1'), limit=w - 5)
            y += tall
        if tall == 1:
            row = items[st.at]
            if isinstance(row[0], Row):
                s.put(x, below, row[2], c['muted'], limit=w - 9)
            if len(items) > room:
                s.put(x + w - 8, below, f'{st.at + 1} of {len(items)}', c['muted'])

    def summary(self, s, c, x, y, w, h):
        from .greeting import facts
        for name, value in facts(self.cfg)[:max(0, h)]:
            s.put(x + 1, y, name, c['muted'])
            s.put(x + 13, y, value, c['bright'], limit=w - 13)
            y += 1
        return y + 1

    def footer(self, s, c, y):
        last = self.n == len(self.steps) - 1
        x = 3
        if self.n:
            x = s.put(x, y, '  ← Back  ', c['text'], c['panel'])
            s.spots.append((3, y, x - 1, y, ('back',)))
            x += 2
        start = x
        x = s.put(x, y, '  Finish ✓  ' if last else '  Next →  ', c['bright'], c['deep'], bold=True)
        s.spots.append((start, y, x - 1, y, ('next',)))
        keys = '↑↓ move   space hear   enter next' if self.step.hear else '↑↓ move   space switch   ←→ change   enter next' if self.step.rows else '↑↓ move   enter next'
        keys += '   esc back' if self.n else '   q quit'
        if s.w - x - 6 < len(keys):
            keys = '↑↓ move   space switch   enter next' if self.step.rows else '↑↓ move   enter next'
        if s.w - x - 6 >= len(keys):
            s.put(s.w - 3 - len(keys), y, keys, c['muted'])

    def picture(self, s, c, th, x, y, w, h):
        """The picture as "vivi-cli" shows it, moving."""
        from .greeting import load_art
        s.put(x, y, 'Preview', c['muted'])
        s.box(x, y + 1, w, h - 1, c['accent'])
        try:
            art = load_art(self.cfg['greeting']['art'], th)
        except config.ConfigError as e:
            for i, line in enumerate(wrap(str(e), w - 6)):
                s.put(x + 3, y + 3 + i, line, c['soft'])
            return
        if art:
            seconds = time.monotonic() - self.born if self.cfg['greeting']['seconds'] else 0
            left, top = x + 1 + max(0, (w - 2 - art.w) // 2), y + 2 + max(0, (h - 3 - art.h) // 2)
            for i, row in enumerate(art.at(seconds)[:h - 3]):
                for k, ch in enumerate(row[:w - 2]):
                    if ch != ' ':
                        s.put(left + k, top + i, ch, *art.paint(ch), bold=True)
            self.pause = 1 / art.speed if len(art.ticks) > 1 else None

    def preview(self, s, c, x, y, w, h):
        """A small pretend terminal in the colours you chose."""
        cfg, tabs = self.cfg, self.cfg['tabs']
        term = cfg['terminal']['enabled']
        desk = plan.has_gnome() and cfg['desktop']['colours']
        s.put(x, y, 'Preview', c['muted'])
        if desk:
            s.fill(x, y + 1, w, 1, c['panel'])
            s.put(x + 2, y + 1, '● ─ ─', c['accent'])
            s.put(x + w // 2 - 4, y + 1, 'Fri 11:12', c['text'])
            y, h = y + 1, h - 1
        s.box(x, y + 1, w, h - 1, c['accent'] if term else c['line'])
        x, y, w, h = x + 1, y + 2, w - 2, h - 3
        end = y + h

        # tabs
        s.fill(x, y, w, 1, c['panel'])
        at = x
        for name, icon, state in (('Fix login bug', '◈', 'active'), ('Trip ideas', '✿', 'working'), ('Report', '✎', 'done')):
            back = {'active': c['sel'], 'done': c['moss'] if tabs['status'] else c['panel']}.get(state, c['panel'])
            ink = c['bright'] if state == 'active' else c['muted']
            at = s.put(at, y, ' ', ink, back)
            if tabs['topic_icons']:
                at = s.put(at, y, icon + ' ', c['gold'] if state == 'working' and tabs['status'] else ink, back)
            at = s.put(at, y, name, ink, back, bold=state == 'active')
            if state == 'done' and tabs['status']:
                at = s.put(at, y, ' ✓', c['green'], back)
            at = s.put(at, y, ' ✕ ' if tabs['close_button'] else ' ', c['muted'], back)
            if at > x + w - 14:
                break
        y += 2

        # prompt
        if cfg['shell']['prompt']:
            at = s.put(x + 1, y, ' you ', c['bright'], c['deep'], bold=True)
            at = s.put(at, y, ' ~/projects/shop ', c['bright'], c['sel'])
            s.put(at, y, ' main ', c['text'], c['line'])
            y += 1
            s.put(s.put(x + 1, y, '❯ ', c['green'], bold=True), y, 'ls', c['text'])
        else:
            s.put(x + 1, y, 'you@home:~/projects/shop$ ls', c['text'])
        y += 1
        at = x + 1
        for name, ink in (('src', 'blue'), ('tests', 'blue'), ('deploy.sh', 'green'), ('notes.md', 'text'), ('logo.png', 'magenta')):
            if at + len(name) > x + w - 2:
                break
            at = s.put(at, y, name, c[ink], bold=ink == 'blue') + 2
        y += 2

        # a chat
        coloured = cfg['claude']['coloured_messages'] and cfg['agents']['claude']
        s.fill(x + 1, y, w - 2, 1, c['panel'])
        s.put(s.put(x + 1, y, '❯ ', c['accent'] if coloured else c['muted'], bold=True), y, 'the login button does nothing, can you fix it?',
              c['soft'] if coloured else c['text'], limit=w - 5)
        y += 2
        talk = {'short': ['Fixed: the button had no click handler.'],
                'teach': ['Fixed. The button had no "click handler":', 'the bit of code that runs when you press it.']}
        for i, line in enumerate(talk.get(cfg['agents']['answers'], ['I found it. The button was missing its click', 'handler, so I added one and ran the tests.'])):
            s.put(x + 1, y, '●' if not i else ' ', c['accent'])
            s.put(x + 3, y, line, c['text'], limit=w - 4)
            y += 1
        s.put(x + 3, y, '+ button.onclick = login', c['green'], c['moss'], limit=w - 4)
        y += 2

        # the typing box and status line sit at the bottom
        if end - y >= 4:
            y = end - (5 if cfg['claude']['status_line'] else 3)
        if y + 3 <= end:
            s.put(x + 1, y, '─' * (w - 2), c['dim'])
            s.put(x + 1, y + 1, '❯ ', c['accent'])
            s.put(x + 3, y + 1, {'beam': '▏', 'block': '█', 'underline': '▁'}[cfg['terminal']['cursor']], c['accent'])
            s.put(x + 1, y + 2, '─' * (w - 2), c['dim'])
            y += 3
        if cfg['claude']['status_line'] and y + 2 <= end:
            at = s.put(x + 1, y, 'Opus', c['accent'])
            for label, used, ink in (('chat', 3, 'text'), ('week', 6, 'gold')):
                if at + 18 > x + w:
                    break
                at = s.put(at + 3, y, label + ' ', c['muted'])
                at = s.put(at, y, '━' * used, c[ink])
                at = s.put(at, y, '━' * (8 - used), c['dim'])
            s.put(x + 1, y + 1, 'shop on main', c['muted'])

    # ── keys and mouse ──

    def choose(self, i):
        """Point at a line. In a pick-one list that also picks it, so the preview follows."""
        items = self.items()
        self.step.at = i % len(items)  # past the end goes round to the start
        if not self.step.rows and items[self.step.at][0] != 'type':
            self.step.set(items[self.step.at][0])

    def change(self, i, by=None):
        row = self.step.rows[i]
        section, key = self.cfg[row.section], row.key
        if isinstance(section[key], bool):
            section[key] = not section[key] if by is None else by > 0
        elif row.options:
            n = len(row.options)
            section[key] = row.options[(row.options.index(section[key]) + (by or 1)) % n]
        else:
            low, high = config.LIMITS[row.section, key]
            value = min(high, max(low, section[key] + row.step * (by or 1)))
            section[key] = round(value, 2) if isinstance(row.step, float) else value

    def go(self, n):
        self.n = max(0, min(len(self.steps) - 1, n))
        self.text, self.error, self.scroll = None, '', 0
        if not self.step.rows:  # start on what's chosen now
            values = [v for v, *_ in self.step.options()]
            self.step.at = values.index(self.step.get()) if self.step.get() in values else 0

    def hear(self):
        files = config.sound_files(self.cfg['sounds']['claude'])
        player = shutil.which('paplay') or shutil.which('pw-play') or shutil.which('aplay')
        if files and player and not os.environ.get('VIVI_QUIET'):
            self.silence()
            self.playing = subprocess.Popen(['sh', '-c', '"$1" "$2"; sleep 0.3; exec "$1" "$3"', 'sh', player, files['done'], files['waiting']],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    playing = None

    def silence(self):
        if self.playing and self.playing.poll() is None:
            try:
                os.killpg(self.playing.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

    def next(self):
        """Enter. Returns True when the setup is finished."""
        st = self.step
        if st.typing and self.items()[st.at][0] == st.typing[0]:
            self.text, self.error = '', ''
            return False
        if self.n == len(self.steps) - 1:
            return True
        self.silence()
        self.go(self.n + 1)
        return False

    def key(self, k):
        """One key press. Returns 'done', 'quit' or None."""
        st = self.step
        if self.text is not None:
            if k == 'esc':
                self.text, self.error = None, ''
            elif k == 'backspace':
                self.text, self.error = self.text[:-1], ''
            elif k == 'enter':
                try:
                    if self.text.strip():
                        self.step.set(self.step.typing[2](self.text.strip()))
                        self.go(self.n + 1)
                    else:
                        self.text = None
                except config.ConfigError:
                    self.error = {'Colour': 'That is not a colour. Write it like #FF8800', 'Picture': 'There is no such file'}[st.name]
            elif k == 'space':
                self.text += ' '
            elif len(k) == 1 and k.isprintable():
                self.text, self.error = self.text + k, ''
            return None
        if k in ('up', 'k'):
            self.choose(st.at - 1)
        elif k in ('down', 'j', 'tab'):
            self.choose(st.at + 1)
        elif k == 'space':
            if st.hear:
                self.hear()
            elif st.rows:
                self.change(st.at)
        elif k in ('left', 'right'):
            by = 1 if k == 'right' else -1
            if st.rows:
                self.change(st.at, by)
            elif by > 0 and self.n < len(self.steps) - 1:
                self.next()
            elif by < 0:
                self.go(self.n - 1)
        elif k == 'enter':
            if self.next():
                return 'done'
        elif k in ('esc', 'backspace'):
            self.silence()
            self.go(self.n - 1)
        elif k == 'q':
            return 'quit'
        return None

    def click(self, x, y):
        for x0, y0, x1, y1, action in reversed(self.screen.spots):
            if x0 <= x <= x1 and y0 <= y <= y1:
                if action[0] == 'next':
                    return self.key('enter')
                if action[0] == 'back':
                    self.go(self.n - 1)
                elif action[0] == 'step':
                    self.go(action[1])
                elif self.text is None and action[0] == 'nudge':
                    self.step.at = action[1]
                    self.change(action[1], action[2])
                elif self.text is None:
                    self.choose(action[1])
                    if self.step.rows:
                        if isinstance(self.cfg[self.step.rows[action[1]].section][self.step.rows[action[1]].key], bool):
                            self.change(action[1])
                    elif self.step.hear:
                        self.hear()
                    elif self.step.typing and self.items()[action[1]][0] == 'type':
                        self.next()
                return None
        return None

    # ── the loop ──

    def run(self):
        """Returns (settings, 'apply' or 'save'), or (None, None) if they left."""
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        wake, poke = os.pipe()
        os.set_blocking(poke, False)
        before = signal.signal(signal.SIGWINCH, lambda *_: os.write(poke, b'x'))
        out = sys.stdout
        try:
            tty.setraw(fd)
            out.write('\033[?1049h\033[?25l\033[?1000h\033[?1006h\033[?2004h')
            self.go(0)
            while True:
                self.size = tuple(shutil.get_terminal_size((100, 30)))
                self.pause = None
                self.screen = self.draw()
                out.write(self.screen.ansi())
                out.flush()
                ready, _, _ = select.select([fd, wake], [], [], self.pause)
                if wake in ready:
                    os.read(wake, 1024)
                if fd not in ready:
                    continue
                data = os.read(fd, 4096)
                if not data:
                    return None, None
                for event in keys(data.decode(errors='ignore')):
                    result = self.click(*event) if isinstance(event, tuple) else 'quit' if event == 'ctrl-c' else self.key(event)
                    if result == 'quit':
                        return None, None
                    if result == 'done':
                        return self.cfg, self.choice
                    self.screen = self.draw()
        finally:
            self.silence()
            out.write('\033[?2004l\033[?1006l\033[?1000l\033[?25h\033[?1049l\033[0m')
            out.flush()
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
            signal.signal(signal.SIGWINCH, before)
            os.close(wake)
            os.close(poke)




NAMES = {'\r': 'enter', '\n': 'enter', '\x7f': 'backspace', '\b': 'backspace', ' ': 'space', '\t': 'tab', '\x03': 'ctrl-c', '\x04': 'ctrl-c',
         '\x1b[A': 'up', '\x1b[B': 'down', '\x1b[C': 'right', '\x1b[D': 'left', '\x1bOA': 'up', '\x1bOB': 'down', '\x1bOC': 'right', '\x1bOD': 'left'}


def keys(text):
    """Turn what the terminal sends into names ('up', 'a') and clicks ((x, y))."""
    import re
    for m in re.finditer(r'\x1b\[<(\d+);(\d+);(\d+)([Mm])|\x1b(?:\[[0-9;?]*[ -/]*[@-~]|O[A-Z])|\x1b|.', text, re.S):
        if m[1] is not None:
            button = int(m[1])
            if m[4] == 'M' and button == 0:
                yield int(m[2]) - 1, int(m[3]) - 1
            elif button in (64, 65):
                yield 'up' if button == 64 else 'down'
        elif m[0] == '\x1b':
            yield 'esc'
        elif m[0] in NAMES:
            yield NAMES[m[0]]
        elif len(m[0]) == 1 and m[0].isprintable():
            yield m[0]


def wrap(text, w):
    lines = ['']
    for word in text.split():
        if len(lines[-1]) + len(word) + 1 > w and lines[-1]:
            lines.append('')
        lines[-1] += (' ' if lines[-1] else '') + word
    return lines
