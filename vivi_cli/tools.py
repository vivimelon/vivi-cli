"""Programs this setup uses: which are missing, and how to install them."""
import os
import shutil
import subprocess
from pathlib import Path

from .config import ROOT
from .plan import extension_installed, has_gnome

# What we look for -> (why, package name per installer). None = not in that system's own packages
TOOLS = {
    'jq': ('sounds, status line', {'dnf': 'jq', 'apt-get': 'jq', 'pacman': 'jq'}),
    'git': ('branch names', {'dnf': 'git', 'apt-get': 'git', 'pacman': 'git'}),
    'paplay': ('playing sounds', {'dnf': 'pulseaudio-utils', 'apt-get': 'pulseaudio-utils', 'pacman': 'libpulse'}),
    'notify-send': ('pop-up alerts', {'dnf': 'libnotify', 'apt-get': 'libnotify-bin', 'pacman': 'libnotify'}),
}
WANTED = {  # only when that setting is on
    ('shell', 'prompt'): {'starship': ('the prompt', {'dnf': 'starship.rs', 'apt-get': 'starship.rs', 'pacman': 'starship'})},
    ('shell', 'better_commands'): {
        'eza': ('nicer ls', {'dnf': 'eza', 'apt-get': 'eza', 'pacman': 'eza'}),
        'bat': ('nicer cat', {'dnf': 'bat', 'apt-get': 'bat', 'pacman': 'bat'}),
        'fzf': ('fuzzy search', {'dnf': 'fzf', 'apt-get': 'fzf', 'pacman': 'fzf'})},
    ('terminal', 'picture_tray'): {'magick': ('the picture tray', {'dnf': 'ImageMagick', 'apt-get': 'imagemagick', 'pacman': 'imagemagick'})},
    ('claude', 'file_cards'): {
        'ffplay': ('playing sounds from replies', {'dnf': 'ffmpeg-free', 'apt-get': 'ffmpeg', 'pacman': 'ffmpeg'}),
        'magick': ('pictures in replies', {'dnf': 'ImageMagick', 'apt-get': 'imagemagick', 'pacman': 'imagemagick'})},
    ('desktop', 'system_info'): {
        'btop': ('system monitor', {'dnf': 'btop', 'apt-get': 'btop', 'pacman': 'btop'}),
        'fastfetch': ('system info', {'dnf': 'fastfetch', 'apt-get': 'fastfetch', 'pacman': 'fastfetch'})},
}
FONT_DIR = '.local/share/fonts/JetBrainsMonoNerd'


def installer():
    return next((m for m in ('dnf', 'apt-get', 'pacman') if shutil.which(m)), None)


def missing(cfg, home=None):
    """[(name, why, package or None)] for this settings file."""
    home = home or Path.home()
    manager, out = installer(), []
    wanted = dict(TOOLS)
    for (section, key), tools in WANTED.items():
        if cfg[section][key]:
            wanted |= tools
    for tool, (why, packages) in wanted.items():
        if not shutil.which(tool) and not (tool == 'bat' and shutil.which('batcat')):
            out.append((tool, why, packages.get(manager)))
    if cfg['claude']['chat_cards'] and cfg['agents']['claude'] and subprocess.run(
            ['/usr/bin/python3', '-c', 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk'],
            capture_output=True).returncode:
        for package in {'dnf': ['python3-gobject', 'gtk3', 'gobject-introspection'], 'apt-get': ['python3-gi', 'gir1.2-gtk-3.0'], 'pacman': ['python-gobject', 'gtk3']}.get(manager, []):
            out.append((package, 'chat cards', package))
    if cfg['claude']['widgets'] and cfg['agents']['claude'] and subprocess.run(
            ['/usr/bin/python3', '-c', 'import cairo, gi; gi.require_version("Rsvg", "2.0"); from gi.repository import Rsvg; gi.require_foreign("cairo")'],
            capture_output=True).returncode:
        for package in {'dnf': ['python3-gobject', 'python3-cairo', 'librsvg2'], 'apt-get': ['python3-gi', 'python3-gi-cairo', 'gir1.2-rsvg-2.0'], 'pacman': ['python-gobject', 'python-cairo', 'librsvg']}.get(manager, []):
            out.append((package, 'charts and drawings in widgets', package))
    if has_gnome() and manager == 'dnf':
        if cfg['desktop']['folder_icons'] and not Path('/usr/share/icons/Papirus').exists():
            out.append(('Papirus icons', 'folder icons', 'papirus-icon-theme'))
        if cfg['desktop']['colours'] and not extension_installed('user-theme@gnome-shell-extensions.gcampax.github.com', home):
            out.append(('User Themes', 'top bar colours', 'gnome-shell-extension-user-theme'))
        if cfg['desktop']['blur'] and not extension_installed('blur-my-shell@aunetx', home):
            out.append(('Blur my Shell', 'blur', 'gnome-shell-extension-blur-my-shell'))
    if cfg['terminal']['enabled']:
        if not shutil.which('kitty') and not (home / '.local/bin/kitty').exists():
            out.append(('kitty', 'the terminal itself', 'kitty' if manager == 'pacman' else 'kitty.app'))  # Arch's is always new
        fonts = subprocess.run(['fc-list'], capture_output=True, text=True).stdout if shutil.which('fc-list') else ''
        if 'JetBrainsMono' in cfg['terminal']['font'] and not (home / FONT_DIR).exists() and 'JetBrainsMono Nerd' not in fonts:
            out.append(('JetBrainsMono Nerd Font', 'letters and icons', 'font'))
    return out


def install(items, home=None):
    """Install what we can. Shows each command first; sudo asks for the password itself."""
    home = home or Path.home()
    manager = installer()
    packages = [pkg for _, _, pkg in items if pkg and pkg not in ('kitty.app', 'font', 'starship.rs')]
    steps = []
    if packages and manager:
        command = {'dnf': ['dnf', 'install', '-y'], 'apt-get': ['apt-get', 'install', '-y'], 'pacman': ['pacman', '-S', '--needed', '--noconfirm']}[manager]
        sudo = [] if os.geteuid() == 0 else ['sudo']
        # One at a time: a system without one of them should still get the rest
        steps += [[*sudo, *command, package] for package in packages]
    if any(pkg == 'starship.rs' for _, _, pkg in items):  # not in Fedora's or Ubuntu's own packages
        steps.append(['sh', '-c', f'mkdir -p "{home}/.local/bin" && curl -fsSL https://starship.rs/install.sh | sh -s -- -y -b "{home}/.local/bin"'])
    if any(pkg == 'kitty.app' for _, _, pkg in items):
        steps.append(['sh', '-c', 'curl -fL https://sw.kovidgoyal.net/kitty/installer.sh | sh /dev/stdin launch=n && '
                      f'mkdir -p "{home}/.local/bin" "{home}/.local/share/applications" && '
                      f'ln -sf "{home}/.local/kitty.app/bin/kitty" "{home}/.local/kitty.app/bin/kitten" "{home}/.local/bin/" && '
                      f'cp "{home}"/.local/kitty.app/share/applications/kitty*.desktop "{home}/.local/share/applications/"'])
    if any(pkg == 'font' for _, _, pkg in items):
        folder = home / FONT_DIR
        steps.append(['sh', '-c', f'mkdir -p "{folder}" && curl -fL https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.tar.xz '
                      f'| tar -xJ -C "{folder}" && fc-cache -f; [ -n "$(ls -A "{folder}")" ] || {{ rmdir "{folder}"; false; }}'])
    failed = []
    for step in steps:
        print('  $', ' '.join(step)[:150])
        if subprocess.run(step).returncode:
            failed.append(step[-1] if step[0] != 'sh' else step[-1].split('http')[1].split(' ')[0].removeprefix('s://'))
    return failed


def boot_screen():
    """Fedora's start-up screen. Needs sudo and is never part of a normal apply."""
    src = ROOT / 'claude/system/plymouth/hexagon_red'
    for step in (['sudo', 'cp', '-r', str(src), '/usr/share/plymouth/themes/'], ['sudo', 'plymouth-set-default-theme', '-R', 'hexagon_red']):
        print('  $', ' '.join(step))
        if subprocess.run(step).returncode:
            return False
    return True
