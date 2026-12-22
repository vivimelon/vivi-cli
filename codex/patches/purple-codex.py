#!/usr/bin/env python3
"""Apply purple prompts/activity and inline attachment previews to Codex 0.179.0."""
import argparse
from pathlib import Path
import subprocess

COMMIT = 'def35dcf1e9d26e96d542cbe87d9db15d088cb6b'
PATCH = Path(__file__).with_name('terminal-appearance.patch')


def apply(checkout):
    checkout = Path(checkout).resolve()
    head = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
    if head != COMMIT:
        raise ValueError(f'Expected Codex rust-v0.179.0 ({COMMIT}), got {head}; refusing to guess.')
    command = ['git', '-C', str(checkout), 'apply']
    if subprocess.run(command + ['--reverse', '--check', str(PATCH)], capture_output=True).returncode == 0:
        print('Terminal appearance patch already applied.')
        return
    subprocess.run(command + ['--check', str(PATCH)], check=True)
    subprocess.run(command + [str(PATCH)], check=True)
    print('Applied purple draft/sent text, activity shimmer, and inline user-image thumbnails.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    apply(parser.parse_args().checkout)
