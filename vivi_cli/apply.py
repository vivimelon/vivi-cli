"""Makes the computer match the settings file, and can put things back.

Every run is written down in ~/.local/state/vivi-cli:
  state.json    what vivi-cli looks after, and what was there before it came
  originals/    copies of files as they were before vivi-cli
  runs/<date>/  what the last runs changed, for "vivi undo"
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from . import config, plan as planning
from .config import ROOT

KEEP_RUNS = 20


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(*cmd, feed=None):
    try:
        return subprocess.run(cmd, input=feed, capture_output=True, text=True)
    except FileNotFoundError:  # a small system without that program
        return subprocess.CompletedProcess(cmd, 127, '', f'{cmd[0]} is not installed')


def listing(value):
    return re.findall(r"'([^']*)'", value)


def gvariant(items):
    return '[' + ', '.join(f"'{i}'" for i in items) + ']' if items else '@as []'


class Applier:
    def __init__(self, home=None, dry=False):
        self.home, self.dry = home or Path.home(), dry
        base = Path(os.environ.get('XDG_STATE_HOME') or self.home / '.local/state')
        self.root = base / 'vivi-cli'
        self.state_file = self.root / 'state.json'
        empty = {'files': {}, 'dconf': {}, 'extensions': [], 'services': [], 'trust': False, 'config': None}
        self.state = empty | (json.loads(self.state_file.read_text()) if self.state_file.exists() else {})
        self.before_state = json.loads(json.dumps(self.state))
        self.journal = {'files': [], 'dconf': [], 'state': self.before_state}
        self.changed, self.removed, self.kept, self.desktop_changes, self.failed = [], [], [], [], []

    # ── small steps, each written down first ──

    def note_down(self, path):
        """Remember what a file looked like before this run."""
        if path.is_symlink():
            self.journal['files'].append([str(path), 'link', os.readlink(path)])
        elif path.exists():
            self.journal['files'].append([str(path), 'file', self.stash(path), path.stat().st_mode & 0o777])
        else:
            self.journal['files'].append([str(path), 'none', None])

    def stash(self, path):
        data = path.read_bytes()
        copy = self.root / 'originals' / sha(data)
        if not copy.exists() and not self.dry:
            copy.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            copy.write_bytes(data)
            copy.chmod(0o600)
        return copy.name

    def write(self, path, data, mode):
        if path.is_symlink() and path.exists():
            path = path.resolve()  # people who link their dotfiles from elsewhere keep the link
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f'.{path.name}.vivi-new')
        tmp.write_bytes(data)
        tmp.chmod(mode)
        os.replace(tmp, path)

    def link(self, path, target):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f'.{path.name}.vivi-new')
        tmp.unlink(missing_ok=True)
        tmp.symlink_to(target)
        os.replace(tmp, path)

    def dconf(self, key, value):
        """Change one GNOME setting. value None = back to GNOME's own default."""
        now = run('dconf', 'read', key).stdout.strip()
        if now == (value or ''):
            return
        self.journal['dconf'].append([key, now])
        self.desktop_changes.append(key)
        if not self.dry:
            done = run('dconf', 'write', key, value) if value else run('dconf', 'reset', key)
            if done.returncode:
                self.failed.append(f'GNOME did not accept {key}: {done.stderr.strip()}')

    # ── the run itself ──

    def apply(self, cfg):
        """cfg None = take everything out again (vivi uninstall)."""
        p = planning.build(cfg, self.home) if cfg else self.nothing()
        edits = [(path, edit, path.read_text() if path.exists() else '') for path, edit in p.edits.items()]
        edits = [(path, old, edit(old)) for path, edit, old in edits]  # first, so a typo in one stops us before anything changes
        self.stop_services(p)
        self.files(p)
        for path, old, new in edits:
            if new != old:
                self.note_down(path)
                self.changed.append(path)
                if not self.dry:
                    if new:
                        self.write(path, new.encode(), path.stat().st_mode & 0o777 if path.exists() else 0o644)
                    else:
                        path.unlink()  # it only held our part
        if p.desktop or self.state['dconf'] and planning.has_gnome():
            self.desktop(p)
        if not self.dry:
            self.trust(p)
            self.start_services(p)
            self.state['config'] = config.PATH.read_text() if cfg and config.PATH.exists() else None
            self.save()
            self.refresh()
        return p

    def nothing(self):
        cfg = config.defaults()
        for section in cfg.values():
            for key, value in section.items():
                if isinstance(value, bool):
                    section[key] = False
        cfg['shell']['claude_shortcut'] = ''
        cfg['claude']['ask_to_trust_folders'] = True
        p = planning.build(cfg, self.home)
        p.files.clear()
        return p

    def files(self, p):
        known = self.state['files']
        theirs = [d for d in p.theirs if d.exists() and not any(Path(f).is_relative_to(d) for f in known)]
        for path, (data, extra) in p.files.items():
            if any(path.is_relative_to(d) for d in theirs):
                continue  # they installed this themselves, maybe a newer version
            is_link = data == 'link'
            mark = f'link:{extra}' if is_link else sha(data)
            entry = known.get(str(path))
            if is_link:
                same = path.is_symlink() and os.readlink(path) == extra
            else:
                same = path.exists() and path.read_bytes() == data and bool(path.stat().st_mode & 0o100) == bool(extra & 0o100)
            if entry is None:
                original = None
                if not same and (path.exists() or path.is_symlink()):
                    original = ['link', os.readlink(path)] if path.is_symlink() and is_link else ['file', self.stash(path), path.stat().st_mode & 0o777]
                elif same:
                    original = ['same']
                known[str(path)] = entry = {'original': original}
            elif not same and path.is_file() and not path.is_symlink() and sha(path.read_bytes()) != entry['mark']:
                self.keep_edits(path)
            entry['mark'] = mark
            if same:
                continue
            self.note_down(path)
            self.changed.append(path)
            if not self.dry:
                if is_link:
                    self.link(path, extra)
                else:  # keep a file private if it was
                    self.write(path, data, extra & (path.stat().st_mode | 0o111) if path.is_file() else extra)
        for name in [n for n in known if Path(n) not in p.files]:
            self.drop(Path(name), known.pop(name))

    def keep_edits(self, path):
        """Changed by hand since last time: keep that version where it's easy to find."""
        copy = self.root / 'your-edits' / f'{time.strftime("%Y-%m-%d_%H-%M-%S")}_{path.name}'
        self.kept.append((path, copy))
        if not self.dry and path.is_file():
            copy.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            shutil.copy2(path, copy)

    def drop(self, path, entry):
        """A file we no longer need: put back what was there before, or remove it."""
        if not path.exists() and not path.is_symlink():
            return
        mark = f'link:{os.readlink(path)}' if path.is_symlink() else sha(path.read_bytes())
        if mark != entry['mark']:
            self.keep_edits(path)
        self.note_down(path)
        self.removed.append(path)
        if self.dry:
            return
        original = entry['original']
        if original and original[0] == 'file':
            self.write(path, (self.root / 'originals' / original[1]).read_bytes(), original[2])
        elif original and original[0] == 'link':
            self.link(path, original[1])
        else:
            path.unlink()
            for folder in path.parents:  # tidy folders that are now empty
                if folder == self.home or folder.parent == self.home or any(folder.iterdir()):
                    break
                folder.rmdir()

    def desktop(self, p):
        first = self.state['dconf']
        wanted = dict(p.dconf)

        # Shortcuts live in numbered slots: reuse the slot that already runs the same command
        root = planning.MEDIA_KEYS
        list_key = root  # the list of slots has the same name as the folder that holds them
        slots = listing(run('dconf', 'read', list_key).stdout)
        running = {listing(run('dconf', 'read', s + 'command').stdout)[0]: s for s in slots
                   if listing(run('dconf', 'read', s + 'command').stdout)}
        used = []
        for name, title, command, keys in p.shortcuts:
            slot = running.get(command) or f'{root}/vivi-{name}/'
            used.append(slot)
            wanted |= {slot + 'name': f"'{title}'", slot + 'command': f"'{command}'", slot + 'binding': f"'{keys}'"}
        managed = {k.rsplit('/', 1)[0] + '/' for k in first if k.startswith(root + '/')}
        gone = [s for s in managed if s not in used]
        slots = [s for s in slots if s not in gone or first.get(s + 'command')] + [s for s in used if s not in slots]

        for key, value in wanted.items():
            if key not in first:
                first[key] = run('dconf', 'read', key).stdout.strip()
            self.dconf(key, value)
        for key in [k for k in first if k not in wanted]:
            self.dconf(key, first.pop(key) or None)
        if slots or used or gone:
            if listing(run('dconf', 'read', list_key).stdout) != slots:
                self.dconf(list_key, gvariant(slots))

        # Add-ons: switch ours on, the ones we no longer want off, leave everyone else's alone
        key = '/org/gnome/shell/enabled-extensions'
        on = listing(run('dconf', 'read', key).stdout)
        for uuid, name in p.dconf_once.items():
            if uuid not in on and not self.dry:
                text = (ROOT / 'claude/gnome/extensions.dconf').read_text()
                parts = re.findall(rf'(?ms)^\[{name}(?:/[^\]]*)?\]\n.*?(?=^\[|\Z)', text)
                run('dconf', 'load', '/org/gnome/shell/extensions/', feed='\n'.join(parts))
        dropped = [u for u in self.state['extensions'] if u not in p.extensions]
        new = [u for u in on if u not in dropped] + [u for u in p.extensions if u not in on]
        if new != on:
            self.dconf(key, gvariant(new))
            if [u for u in new if u not in on]:
                p.notes.append('Log out and back in once, so GNOME loads the new add-ons.')
        self.state['extensions'] = list(p.extensions)

    def stop_services(self, p):
        for name in [s for s in self.state['services'] if s not in p.services]:
            if not self.dry:
                run('systemctl', '--user', 'disable', '--now', name)
        self.old_services = self.state['services']
        self.state['services'] = list(p.services)

    def start_services(self, p):
        if p.services:
            run('systemctl', '--user', 'daemon-reload')
        for name in p.services:
            if run('systemctl', '--user', 'enable', '--now', name).returncode:
                self.failed.append(f'{name} did not start. See: systemctl --user status {name}')
        if 'fixit.service' in p.services and any(f.name == 'fixit' for f in self.changed):
            run('systemctl', '--user', 'restart', 'fixit.service')

    def trust(self, p):
        script = ROOT / 'claude/home/.local/bin/trust-folders'
        if p.trust != self.state['trust'] and shutil.which('jq'):
            done = run(str(script), *([] if p.trust else ['--undo']))
            if done.returncode:
                self.failed.append(done.stderr.strip())
        self.state['trust'] = p.trust

    def save(self):
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.journal['files'] or self.journal['dconf']:
            folder = self.root / 'runs' / time.strftime('%Y-%m-%d_%H-%M-%S')
            while folder.exists():
                folder = folder.with_name(folder.name + '+')
            folder.mkdir(parents=True)
            (folder / 'journal.json').write_text(json.dumps(self.journal, indent=1))
            for old in sorted((self.root / 'runs').iterdir())[:-KEEP_RUNS]:
                shutil.rmtree(old)
        self.write(self.state_file, json.dumps(self.state, indent=1).encode(), 0o600)

    def refresh(self):
        """Let running programs pick up the changes."""
        touched = [str(f) for f in self.changed + self.removed]
        if any('/.config/kitty/' in f for f in touched) and not os.environ.get('VIVI_TEST'):
            run('pkill', '-USR1', '-x', '-u', str(os.getuid()), 'kitty')
        if any('/fonts/' in f for f in touched) and shutil.which('fc-cache'):
            run('fc-cache', '-f')

    # ── going back ──

    def undo(self):
        runs = sorted((self.root / 'runs').iterdir()) if (self.root / 'runs').exists() else []
        if not runs:
            return None
        journal = json.loads((runs[-1] / 'journal.json').read_text())
        for name in self.state['services']:
            if name not in journal['state']['services']:
                run('systemctl', '--user', 'disable', '--now', name)
        for path, kind, value, *mode in reversed(journal['files']):
            path = Path(path)
            if kind == 'file':
                self.write(path, (self.root / 'originals' / value).read_bytes(), mode[0])
            elif kind == 'link':
                self.link(path, value)
            else:
                path.unlink(missing_ok=True)
            self.changed.append(path)
        if journal['dconf'] and planning.has_gnome():
            for key, value in reversed(journal['dconf']):
                run('dconf', 'write', key, value) if value else run('dconf', 'reset', key)
        old = journal['state']
        if old['config'] and config.PATH.exists():
            config.PATH.with_name('config.undone.toml').write_text(config.PATH.read_text())
            config.PATH.write_text(old['config'])
        if old['trust'] != self.state['trust'] and shutil.which('jq'):
            run(str(ROOT / 'claude/home/.local/bin/trust-folders'), *([] if old['trust'] else ['--undo']))
        self.write(self.state_file, json.dumps(old, indent=1).encode(), 0o600)
        shutil.rmtree(runs[-1])
        self.refresh()
        return runs[-1].name.rstrip('+').replace('_', ' ')
