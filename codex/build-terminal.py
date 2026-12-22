#!/usr/bin/env python3
"""Build, test and install Vivi's purple Codex with inline image attachments."""
import argparse
import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
VERSION = '0.179.0'


def run(args, **kwargs):
    subprocess.run([str(arg) for arg in args], check=True, **kwargs)


def install(binary):
    launcher = Path.home() / '.local/bin/codex'
    stock_link = launcher.with_name('codex-stock')
    package = Path.home() / '.local/share/vivi-codex' / VERSION
    if not stock_link.exists():
        stock = launcher.resolve(strict=True)
        if stock == (package / 'bin/codex').resolve():
            raise ValueError('Cannot locate the original Codex installation.')
        stock_link.symlink_to(stock)
    stock = stock_link.resolve(strict=True)
    package.joinpath('bin').mkdir(parents=True, exist_ok=True)
    target = package / 'bin/codex'
    temporary = target.with_suffix('.new')
    shutil.copy2(binary, temporary)
    temporary.chmod(0o755)
    temporary.replace(target)
    for name in ['codex-code-mode-host', 'codex-exec-server']:
        sibling = stock.parent / name
        destination = target.parent / name
        if sibling.exists() and not destination.exists():
            destination.symlink_to(sibling)
    for name in ['codex-resources', 'codex-path', 'codex-package.json']:
        resource = stock.parent.parent / name
        destination = package / name
        if resource.exists() and not destination.exists():
            destination.symlink_to(resource)
    version = subprocess.check_output([str(target), '--version'], text=True).strip()
    if version != 'codex-cli ' + VERSION:
        raise ValueError('Unexpected built version: ' + version)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup = launcher.with_name('codex.bak-vivi-' + stamp)
    if launcher.is_symlink():
        backup.symlink_to(os.readlink(launcher))
    elif launcher.exists():
        shutil.copy2(launcher, backup)
    replacement = launcher.with_name('codex.next-vivi-' + stamp)
    replacement.symlink_to(target)
    replacement.replace(launcher)
    print(f'Installed {version} with purple prompts and inline attachments at {target}')
    print(f'Original Codex is available at {stock_link}; restart Codex to load the custom build.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, default=Path.home() / 'codex-vivi-source')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--install-tested-binary', type=Path,
                        help='Install a binary already built and tested during this task.')
    args = parser.parse_args()
    if args.install_tested_binary:
        install(args.install_tested_binary.resolve(strict=True))
        return
    checkout = args.checkout.expanduser().resolve()
    if not checkout.exists():
        run(['git', 'clone', '--depth', '1', '--branch', 'rust-v' + VERSION,
             'https://github.com/openai/codex.git', checkout])
    run([sys.executable, ROOT / 'patches/purple-codex.py', checkout])
    environment = dict(os.environ)
    tools = Path.home() / '.local/share/vivi-codex-build-tools/bin'
    if tools.is_dir():
        environment['PATH'] = str(tools) + os.pathsep + environment['PATH']
    pkgconfig = tools.parent / 'sysroot/usr/lib64/pkgconfig'
    if pkgconfig.is_dir():
        previous = environment.get('PKG_CONFIG_PATH', '')
        environment['PKG_CONFIG_PATH'] = str(pkgconfig) + (os.pathsep + previous if previous else '')
    environment['CARGO_BUILD_JOBS'] = str(args.jobs)
    rust = checkout / 'codex-rs'
    run(['cargo', 'build', '--locked', '--profile', 'dev-small', '-p', 'codex-cli',
         '--bin', 'codex'], cwd=rust, env=environment)
    run(['cargo', 'test', '--locked', '--profile', 'dev-small', '-p', 'codex-tui',
         '--lib', 'vivi_'], cwd=rust, env=environment)
    install(rust / 'target/dev-small/codex')


if __name__ == '__main__':
    main()
