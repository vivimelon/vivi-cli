"""Tests for the vivi command. Every test gets its own pretend home folder and a pretend GNOME.

    python3 -m unittest discover -s tests
"""
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vivi_cli import config, greeting, plan, theme, wizard  # noqa: E402

FAKE_DCONF = '''#!/usr/bin/env python3
import json, os, re, sys
path = os.environ["HOME"] + "/.dconf.json"
db = json.load(open(path)) if os.path.exists(path) else {}
verb, key, *rest = sys.argv[1:]
if verb == "read": print(db.get(key, ""))
elif verb == "write": db[key] = rest[0]
elif verb == "reset": db.pop(key, None)
elif verb == "load":
    at = ""
    for line in sys.stdin:
        if m := re.match(r"\\[(.*)\\]", line): at = m[1]
        elif "=" in line: k, v = line.rstrip().split("=", 1); db[key + at + "/" + k] = v
json.dump(db, open(path, "w"))
'''
HAND_MADE = {
    '.bashrc': '# mine\nexport EDITOR=nano\n',
    '.config/kitty/kitty.conf': 'font_size 9\n',
    '.claude/CLAUDE.md': '# Notes\n\nAlways use tabs.\n',
    '.claude/settings.json': json.dumps({'model': 'opus', 'hooks': {'Stop': [{'hooks': [{'type': 'command', 'command': 'my-own-hook'}]}]}}, indent=2) + '\n',
    '.codex/config.toml': 'model = "gpt"\n\n[mcp_servers.mine]\ncommand = "x"\n',
}


class Home(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix='vivi-test-'))
        self.addCleanup(shutil.rmtree, self.home, True)
        fake = self.home / 'fake-bin'
        fake.mkdir()
        for name, body in (('dconf', FAKE_DCONF), ('systemctl', f'#!/bin/sh\necho "$@" >> {self.home}/systemctl.log\n'), ('fc-cache', '#!/bin/sh\n')):
            (fake / name).write_text(body)
            (fake / name).chmod(0o755)
        keep = {k: v for k, v in os.environ.items() if not k.startswith(('XDG_', 'CLAUDE', 'KITTY', 'DBUS'))}
        self.env = keep | {'HOME': str(self.home), 'PATH': f'{fake}:{os.environ["PATH"]}', 'VIVI_DESKTOP': '1', 'VIVI_TEST': '1',
                           'VIVI_QUIET': '1', 'NO_COLOR': '1', 'SHELL': '/bin/bash', 'TERM': 'xterm-256color'}

    def vivi(self, *args, ok=True):
        done = subprocess.run([str(ROOT / 'vivi'), *args], env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=self.home)
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        self.assertNotIn('Traceback', done.stderr)
        return done.stdout + done.stderr

    def give(self, files=HAND_MADE):
        for name, text in files.items():
            (self.home / name).parent.mkdir(parents=True, exist_ok=True)
            (self.home / name).write_text(text)

    def files(self):
        skip = ('.local/state', 'fake-bin', '.config/vivi-cli', 'systemctl.log', '.dconf.json', '.claude.json')
        return {str(f.relative_to(self.home)): os.readlink(f) if f.is_symlink() else f.read_bytes()
                for f in self.home.rglob('*') if (f.is_file() or f.is_symlink()) and not str(f.relative_to(self.home)).startswith(skip)}

    def read(self, name):
        return (self.home / name).read_text()

    def drive(self, *presses, size=(34, 116), command=('vivi', 'setup'), path=False):
        if path:
            self.env['PATH'] = f'{self.home}/.local/bin:' + self.env['PATH']
        import fcntl
        import struct
        import termios
        pid, fd = pty.fork()
        if not pid:
            os.chdir(self.home)
            os.execvpe(command[0] if command[0] != 'vivi' else str(ROOT / 'vivi'), command, self.env)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', *size, 0, 0))
        out = b''

        def listen(quiet=0.25, most=2.5 if path else 20):
            nonlocal out
            end = time.time() + most
            while time.time() < end and select.select([fd], [], [], quiet if out else 5)[0]:
                try:
                    out += os.read(fd, 65536)
                except OSError:
                    return
        pause = 0.9 if path else 0.25  # the first picture stands still for half a second
        listen(pause)
        for p in presses:
            os.write(fd, p.encode())
            listen(pause)
        listen(1.5)
        os.close(fd)
        return os.waitpid(pid, 0)[1], out.decode(errors='ignore')

    def dconf(self):
        return {k: v for k, v in json.loads(self.read('.dconf.json')).items()}


class Applying(Home):
    def test_second_apply_changes_nothing(self):
        for preset in config.presets():
            with self.subTest(preset):
                self.vivi('setup', '--preset', preset, '--yes')
                before = self.files(), self.dconf()
                self.assertIn('Everything already matches', self.vivi('apply'))
                self.assertEqual(before, (self.files(), self.dconf()))

    def test_dry_run_touches_nothing(self):
        self.give()
        before = self.files()
        self.assertIn('This would change', self.vivi('apply', '--dry-run'))
        self.assertEqual(before, self.files())

    def test_uninstall_gives_everything_back(self):
        self.give()
        self.vivi('apply', '--dry-run')
        before = self.files()
        self.vivi('setup', '--preset', 'vivi', '--yes')
        self.assertGreater(len(self.files()), 300)
        self.vivi('uninstall', '--yes')
        after = self.files()
        self.assertEqual(set(before), set(after))
        for name in before:
            if name == '.claude/settings.json':
                mine = json.loads(after[name])
                self.assertEqual((mine['model'], mine['hooks']), ('opus', json.loads(before[name])['hooks']))
                self.assertNotIn('theme', mine)
            elif name == '.codex/config.toml':
                self.assertIn(b'[mcp_servers.mine]', after[name])
                self.assertNotIn(b'gothic', after[name])
            else:
                self.assertEqual(before[name], after[name], name)
        left = {k: v for k, v in self.dconf().items() if v not in ('', '@as []') and '/shell/extensions/' not in k}
        self.assertEqual(left, {})

    def test_undo_takes_back_the_last_change_only(self):
        self.give()
        self.vivi('setup', '--preset', 'everything', '--yes')
        before = self.files(), self.dconf(), self.read('.config/vivi-cli/config.toml')
        self.vivi('set', 'look.theme', 'nord')
        self.assertNotEqual(before[0], self.files())
        self.vivi('undo')
        self.assertEqual(before, (self.files(), self.dconf(), self.read('.config/vivi-cli/config.toml')))
        self.assertIn('Everything already matches', self.vivi('apply'))

    def test_own_files_survive(self):
        self.give()
        self.vivi('setup', '--preset', 'vivi', '--yes')
        self.assertIn('export EDITOR=nano', self.read('.bashrc'))
        self.assertIn('Always use tabs.', self.read('.claude/CLAUDE.md'))
        settings = json.loads(self.read('.claude/settings.json'))
        self.assertEqual(settings['model'], 'opus')
        self.assertIn('my-own-hook', json.dumps(settings))
        self.assertEqual(settings['theme'], 'custom:gothic')
        self.assertIn('[mcp_servers.mine]', self.read('.codex/config.toml'))

    def test_hand_edits_are_saved_before_overwriting(self):
        self.vivi('apply')
        conf = self.home / '.config/kitty/kitty.conf'
        conf.write_text(conf.read_text() + 'map f1 launch\n')
        self.assertIn('by hand', self.vivi('apply'))
        saved = list((self.home / '.local/state/vivi-cli/your-edits').iterdir())
        self.assertIn('map f1 launch', saved[0].read_text())

    def test_linked_dotfiles_stay_linked(self):
        (self.home / 'dots').mkdir()
        (self.home / 'dots/bashrc').write_text('# linked\n')
        (self.home / '.bashrc').symlink_to(self.home / 'dots/bashrc')
        self.vivi('apply')
        self.assertTrue((self.home / '.bashrc').is_symlink())
        self.assertIn('vivi-cli', self.read('dots/bashrc'))

    def test_broken_settings_stop_before_any_change(self):
        self.give({'.claude/settings.json': '{ broken', '.bashrc': '# mine\n'})
        before = self.files()
        self.assertIn('typo', self.vivi('apply', ok=False))
        self.assertEqual(before, self.files())

    def test_settings_reach_the_files(self):
        self.vivi('apply')
        for name, value, where, expect in (
                ('terminal.font_size', '17', '.config/kitty/kitty.conf', 'font_size        17.0'),
                ('terminal.cursor', 'block', '.config/kitty/kitty.conf', 'cursor_shape          block'),
                ('terminal.extra', 'scrollback_lines 9000', '.config/kitty/kitty.conf', 'scrollback_lines 9000'),
                ('tabs.close_button', 'false', '.config/kitty/tabs.conf', 'close_button    no'),
                ('tabs.title_length', '30', '.config/kitty/tabs.conf', 'title_length    30'),
                ('sounds.claude', 'jazz', '.claude/scripts/notify.sh', 'sound=jazz-done'),
                ('shell.claude_shortcut', 'ai', '.config/vivi-cli/shell.sh', "alias ai='claude'"),
                ('agents.answers', 'Answer like a pirate.', '.claude/CLAUDE.md', 'Answer like a pirate.')):
            self.vivi('set', name, value)
            self.assertIn(expect, self.read(where), name)
        self.assertTrue((self.home / '.local/share/sounds/claude/jazz-done.wav').exists())
        self.assertFalse((self.home / '.local/share/sounds/claude/bell-done.wav').exists())

    def test_shortcuts(self):
        root = plan.MEDIA_KEYS
        self.give({'.dconf.json': json.dumps({root: f"['{root}/custom0/']", f'{root}/custom0/command': "'my-thing'", f'{root}/custom0/binding': "'<Super>m'"})})
        self.vivi('set', 'shortcuts.dropdown_terminal', 'Super+Y')
        db = self.dconf()
        self.assertEqual(db[f'{root}/vivi-dropdown_terminal/binding'], "'<Super>y'")
        self.assertIn('custom0', db[root])
        self.vivi('set', 'shortcuts.dropdown_terminal', '')
        db = self.dconf()
        self.assertNotIn('dropdown', json.dumps(db))
        self.assertEqual(db[f'{root}/custom0/command'], "'my-thing'")

    def test_trust_question(self):
        self.vivi('set', 'claude.ask_to_trust_folders', 'false')
        self.assertTrue(json.loads(self.read('.claude.json'))['projects']['/']['hasTrustDialogAccepted'])
        self.assertIn('trust-folders', self.read('.config/vivi-cli/shell.sh'))
        self.vivi('set', 'claude.ask_to_trust_folders', 'true')
        self.assertNotIn('/', json.loads(self.read('.claude.json'))['projects'])
        self.assertNotIn('trust-folders', self.read('.config/vivi-cli/shell.sh'))

    def test_shell_file_runs(self):
        self.vivi('setup', '--preset', 'vivi', '--yes')
        for shell in filter(shutil.which, ('bash', 'zsh')):
            done = subprocess.run([shell, '-ic', f'. {self.home}/.config/vivi-cli/shell.sh; alias cc'], env=self.env, capture_output=True, text=True)
            self.assertIn('claude', done.stdout, done.stderr)

    def test_without_gnome(self):
        self.env['VIVI_DESKTOP'] = '0'
        self.assertIn('does not run GNOME', self.vivi('setup', '--preset', 'everything', '--yes'))
        self.assertFalse((self.home / '.dconf.json').exists())
        self.assertFalse((self.home / '.config/gtk-4.0').exists())

    def test_installed_files_are_valid(self):
        for name in theme.available():
            self.vivi('setup', '--preset', 'vivi', '--yes')
            self.vivi('set', 'look.theme', name)
            for path, data in self.files().items():
                if path.endswith('.json') and 'tsconfig' not in path and isinstance(data, bytes):
                    json.loads(data)
                elif path.endswith('.py'):
                    compile(data, path, 'exec')
            for script in (*(self.home / '.claude/scripts').glob('*.sh'), *(self.home / '.codex/scripts').glob('*.sh')):
                subprocess.run(['bash', '-n', str(script)], check=True)


class Settings(unittest.TestCase):
    def test_comments_survive_changes(self):
        text = config.DEFAULT.read_text() + '\n# my own note\n'
        cfg = config.parse(text)
        cfg['look']['accent'], cfg['terminal']['extra'], cfg['claude']['plugins'] = '#FF8800', 'a 1\nb "2" # x', ['one@x', 'two@y']
        new = config.updated_text(text, cfg)
        self.assertEqual(config.parse(new), cfg)
        self.assertIn('# my own note', new)
        self.assertEqual(new.count('#  '), text.count('#  '))
        self.assertEqual(len(new.splitlines()), len(text.splitlines()))

    def test_every_default_has_an_explanation(self):
        for line in config.DEFAULT.read_text().splitlines():
            if re.match(r'\w+ *= ', line) and not line.startswith(('claude = "', 'codex = "', *config.defaults()['shortcuts'])):
                self.assertIn('#', line, line)

    def test_mistakes_are_explained(self):
        for bad, hint in (('[look]\nthem = "x"', 'Did you mean "theme"'), ('[look]\ntheme = "nrod"', 'Did you mean "nord"'), ('[terminal]\nfont_size = 99', 'between'),
                          ('[look]\ntheme = nord', 'quotes'), ('[look]\naccent = "red"', '#FF8800'), ('[tabs]\nstatus = "yes"', 'true or false'),
                          ('[shortcuts]\nfix_typos = "F"', 'Super+T'), ('[sounds]\nclaude = "/nowhere"', 'done.wav'), ('[tabs.icons]\n"zz" = "a"', 'icons like')):
            with self.assertRaises(config.ConfigError, msg=bad) as caught:
                config.parse(bad)
            self.assertIn(hint, str(caught.exception))


class Themes(unittest.TestCase):
    def test_gothic_is_left_exactly_as_written(self):
        text = (ROOT / 'claude/home/.config/kitty/kitty.conf').read_text()
        self.assertEqual(theme.Recolour(theme.load('gothic')).text(text), text)

    def test_text_is_readable_in_every_theme(self):
        pairs = [('#D9CFC1', '#0E0B10', 7), ('#F2E8DA', '#A3172F', 4.5), ('#F2E8DA', '#4A1A28', 4.5), ('#8A7E88', '#0E0B10', 4), ('#E0475E', '#0E0B10', 4),
                 ('#E8D9C8', '#7A0F22', 4), ('#D9CFC1', '#1C1620', 6), ('#93B57F', '#0E0B10', 3.8), ('#C07FC8', '#0E0B10', 4)]
        for name in theme.available():
            paint = theme.Recolour(theme.load(name))
            for ink, back, least in pairs:
                got = theme.contrast(*(theme.rgb(paint.hex(c)) for c in (ink, back)))
                self.assertGreaterEqual(got, least, f'{name}: {ink} on {back}')

    def test_no_gothic_colours_left_behind(self):
        gothic = {c.upper() for c in theme.load('gothic').colours.values()}
        for name in ('nord', 'catppuccin-latte'):
            paint = theme.Recolour(theme.load(name))
            for f in ('claude/home/.config/kitty/kitty.conf', 'claude/home/.config/kitty/tab_bar.py', 'claude/home/.claude/themes/gothic.json',
                      'claude/home/.config/gtk-4.0/gtk.css', 'codex/home/.codex/scripts/gothic-statusline.py', 'claude/home/.config/kitty/pictures.py'):
                new = paint.text((ROOT / f).read_text(), f.endswith('.py'))
                self.assertFalse(gothic & {'#' + c.upper() for c in re.findall(r'[0-9a-fA-F]{6}', new)}, f'{name} {f}')

    def test_warnings_stay_red_when_the_accent_is_not(self):
        paint = theme.Recolour(theme.load('tokyo-night'))
        self.assertEqual(paint.text('color1  #E0475E'), 'color1  #F7768E')
        self.assertEqual(paint.text('cursor  #E0475E'), 'cursor  #7AA2F7')


class Widgets(Home):
    def draw(self, **what):
        r = subprocess.run([self.home / '.claude/scripts/widget-draw.py', json.dumps(what)], capture_output=True, text=True,
                           env={**os.environ, 'HOME': str(self.home), 'XDG_CACHE_HOME': str(self.home / 'c'), 'XDG_DATA_HOME': str(self.home / 'd')})
        return json.loads(r.stdout) if r.returncode == 0 else r.stderr

    def test_switch_and_theme(self):
        self.vivi('apply')
        self.assertIn('## Widgets', self.read('.claude/CLAUDE.md'))
        self.assertIn('my-mods/widgets', self.read('.claude/settings.json'))
        self.vivi('set', 'look.theme', 'dracula')
        self.assertEqual(json.loads(self.read('.claude/scripts/widget-theme.json'))['accent'], '#BD93F9')
        self.vivi('set', 'claude.widgets', 'false')
        self.assertNotIn('my-mods/widgets', self.read('.claude/settings.json'))
        self.assertFalse((self.home / '.claude/scripts/widget-draw.py').exists())
        self.assertFalse((self.home / '.claude/CLAUDE.md').exists() and '## Widgets' in self.read('.claude/CLAUDE.md'))

    def test_pictures(self):
        try:
            import cairo  # noqa: F401
            import gi
            gi.require_version('Rsvg', '2.0')
        except (ImportError, ValueError):
            self.skipTest('no librsvg for Python here')
        self.vivi('apply')
        for kind in ('bar', 'bars', 'line', 'area', 'pie', 'donut'):
            self.assertIn('file', self.draw(type='chart', kind=kind, labels=['a', 'b'], values=[3, 5]), kind)
            self.assertIn('file', self.draw(type='chart', kind=kind, labels=['a'], values=[7], unit='%'), kind)
        self.assertIn('file', self.draw(type='chart', kind='scatter', values=[[1, 2], [3, 4]]))
        self.assertIn('exactly that many', self.draw(type='chart', labels=['a'], values=[1, 2]))
        svg = '<svg viewBox="0 0 640 300"><path id="p" d="M10 10C20 90 90 20 200 200a9 9 0 0 1 20 20z" stroke="$accent"/></svg>'
        moving = self.draw(type='drawing', svg=svg, seconds=.5, move=[{'id': 'p', 'draw': [0, 1], 'turn': [0, 90]}], save='test')
        self.assertEqual(moving['frames'], 10)
        self.assertTrue(Path(moving['file'] % 9).exists())
        self.assertEqual(self.draw(type='saved', name='test'), moving)
        words = '<svg viewBox="0 0 640 300"><text x="%d" y="70" font-size="18">3. Short stroke in to the middle</text></svg>'
        self.assertEqual(self.draw(type='drawing', svg=words % 20)['height'], round(1100 * 300 / 640))
        self.assertLess(self.draw(type='drawing', svg=words % 480)['height'], round(1100 * 300 / 640))  # a wider page, so nothing is cut off
        self.assertIn('far outside', self.draw(type='drawing', svg=words % 1400))
        self.assertIn('no saved drawing', self.draw(type='saved', name='other'))
        self.assertIn('small letters', self.draw(type='saved', name='../x'))
        self.assertIn('unknown colour', self.draw(type='drawing', svg=svg.replace('$accent', '$pink')))
        self.assertIn('typo', self.draw(type='drawing', svg='<svg viewBox="0 0 640 300"><g></svg>'))


class Greeting(Home):
    def test_pictures_are_well_made(self):
        for name in config.arts():
            if art := greeting.load_art(name, theme.load('nord')):
                used = {ch for _, rows in art.frames for ch in ''.join(rows)} - {' '}
                self.assertEqual(used - set(art.colours), set(), f'{name}: letters without a colour')
                self.assertLessEqual(art.w, 40)
                self.assertEqual({len(rows) for _, rows in art.frames}, {art.h})
                self.assertTrue(art.about and len(art.about) <= 45)

    def test_shows_your_settings_and_your_picture(self):
        self.vivi('setup', '--preset', 'vivi', '--yes')
        hello = [str(self.home / '.local/bin/vivi-cli')]
        said = subprocess.run(hello, env=self.env, capture_output=True, text=True).stdout
        self.assertIn('Gothic', said)
        self.assertIn('%%=ooooo', said)
        self.assertIn('Change it', said)
        self.assertNotIn('\x1b', said)
        (self.home / 'cat.txt').write_text('  /\\_/\\\n ( o.o )\n')
        self.vivi('set', 'greeting.art', '~/cat.txt')
        self.assertIn('( o.o )', subprocess.run(hello, env=self.env, capture_output=True, text=True).stdout)
        self.vivi('set', 'greeting.art', 'none')
        self.assertNotIn('( o.o )', self.vivi('hello'))
        self.assertIn('no picture "watermelom"', self.vivi('set', 'greeting.art', 'watermelom', ok=False))
        config_file = self.home / '.config/vivi-cli/config.toml'
        config_file.write_text(config_file.read_text().replace('font_size = 15', 'font_size = 16'))
        self.assertIn('not used yet', self.vivi('hello'))

    def test_fits_any_width(self):
        for columns in (30, 50, 84, 90, 200):
            self.env['COLUMNS'] = str(columns)
            for line in self.vivi('hello').split('\n'):
                self.assertLessEqual(len(line), columns)

    def test_typing_stops_it_and_is_not_lost(self):
        del self.env['NO_COLOR']
        self.vivi('setup', '--preset', 'minimal', '--yes')
        began = time.time()
        _, out = self.drive('vivi-cli\r', 'echo got-$((40+2))\r', 'exit\r', command=('bash', '--norc', '-i'), path=True)
        self.assertLess(time.time() - began, 7)
        self.assertIn('got-42', out)
        self.assertGreater(out.count('\x1b[?2026h'), 1)
        self.assertGreater(out.rfind('\x1b[?25h'), out.rfind('\x1b[?25l'))


class Setup(Home):
    def test_every_screen_fits(self):
        os.environ['VIVI_DESKTOP'] = '1'
        self.addCleanup(os.environ.pop, 'VIVI_DESKTOP')
        for size in ((58, 18), (80, 24), (104, 30), (200, 60), (30, 8)):
            w = wizard.Wizard(config.defaults(), first=True)
            w.size = size
            for n in range(len(w.steps)):
                w.go(n)
                for i, (_, label, hint) in enumerate(w.items()):
                    self.assertLessEqual(len(hint), 45, hint)
                    w.choose(i)
                    w.screen = w.draw()
                    self.assertEqual({len(r) for r in w.screen.cells}, {size[0]})
                    if size[0] >= 58:
                        shown = '\n'.join(''.join(c[0] for c in row) for row in w.screen.cells)
                        self.assertIn(label[:20], shown, f'{size} {w.step.name}')
                        self.assertIn('Finish' if n == len(w.steps) - 1 else 'Next', shown)

    def test_click_through_with_keys(self):
        down, enter, right = '\x1b[B', '\r', '\x1b[C'
        # Start, Theme (one down), Colour: type my own, Terminal (bigger text), then straight to the end and "Only save"
        status, out = self.drive(enter, down, enter, '\x1b[A', enter, 'ff8800', enter, down, right, right, *[enter] * 7, down, enter)
        self.assertEqual(status, 0, out[-500:])
        cfg = config.parse(self.read('.config/vivi-cli/config.toml'))
        self.assertEqual((cfg['look'], cfg['terminal']['font_size']), ({'theme': theme.available()[1], 'accent': '#FF8800'}, 15))
        self.assertFalse((self.home / '.config/kitty').exists())
        self.assertTrue(out.rstrip().endswith('vivi apply') and '\x1b[?1049l' in out)

    def test_leaving_changes_nothing(self):
        for presses in (('q',), ('\r', '\r', '\x03')):
            status, out = self.drive(*presses)
            self.assertIn('Nothing was changed', out)
            self.assertFalse((self.home / '.config/vivi-cli').exists())

    def test_mouse(self):
        os.environ['VIVI_DESKTOP'] = '1'
        self.addCleanup(os.environ.pop, 'VIVI_DESKTOP')
        w = wizard.Wizard(config.defaults(), first=True)
        w.size = (116, 34)
        w.go(3)
        w.screen = w.draw()

        def spot(*action):
            x0, y0, *_ = next(s for s in w.screen.spots if s[4] == action)
            return x0, y0
        w.click(*spot('item', 4))
        self.assertFalse(w.cfg['tabs']['topic_icons'])
        w.click(*spot('nudge', 1, 1))
        self.assertEqual(w.cfg['terminal']['font_size'], 14)
        w.click(*spot('next'))
        self.assertEqual(w.step.name, 'Assistants')


if __name__ == '__main__':
    unittest.main()
