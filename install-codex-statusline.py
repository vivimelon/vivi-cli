#!/usr/bin/env python3
"""Install the purple Gothic Codex footer/theme and image-preview instructions, preserving other configuration."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parent


def set_key(document, section, key, value):
    # Parse and replace complete assignments, including multiline arrays/tables.
    parsed = tomllib.loads(document)
    if parsed.get(section, {}).get(key) == tomllib.loads('v = ' + value)['v']:
        return document
    sections = list(re.finditer(r'(?m)^\[([^\]\n]+)\][ \t]*(?:#.*)?$', document))
    match = next((s for s in sections if s[1] == section), None)
    assignment = f'{key} = {value}\n'
    if match is None:
        return document.rstrip() + f'\n\n[{section}]\n' + assignment
    end = next((s.start() for s in sections if s.start() > match.start()), len(document))
    body = document[match.end():end]
    start = re.search(r'(?m)^' + re.escape(key) + r'\s*=', body)
    if start:
        offset = start.start()
        for line in body[offset:].splitlines(keepends=True):
            offset += len(line)
            try:
                tomllib.loads(body[start.start():offset])
                break
            except tomllib.TOMLDecodeError:
                pass
        else:
            raise ValueError('Cannot safely replace ' + section + '.' + key)
        body = body[:start.start()] + assignment + body[offset:]
    else:
        body = body.rstrip() + '\n' + assignment
    return document[:match.end()] + body + document[end:]


def install(codex_home):
    config = codex_home / 'config.toml'
    original = config.read_text() if config.exists() else ''
    provider = codex_home / 'scripts/gothic-statusline.py'
    updated = original
    for section, key, value in [
        ('tui', 'theme', '"gothic"'),
        ('tui', 'status_line_provider', '{ server = "gothic-statusline", tool = "gothic_footer" }'),
        ('tui', 'terminal_title', '["project-name", "run-state"]'),
        ('features', 'tui_extensions_statusline', 'true'),
        ('mcp_servers.gothic-statusline', 'command', '"python3"'),
        ('mcp_servers.gothic-statusline', 'args', json.dumps(['-u', str(provider)])),
    ]:
        updated = set_key(updated, section, key, value)
    tomllib.loads(updated)
    codex_home.mkdir(parents=True, exist_ok=True)
    if not os.access(codex_home, os.W_OK):
        raise PermissionError(f'{codex_home} is read-only; run this installer in your normal terminal.')
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for relative in ['scripts/gothic-statusline.py', 'themes/gothic.tmTheme', 'AGENTS.md']:
        source, target = ROOT / 'home/.codex' / relative, codex_home / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        content = source.read_bytes()
        if relative == 'AGENTS.md':
            start, end = '<!-- vivi-image-preview:start -->', '<!-- vivi-image-preview:end -->'
            section = source.read_text().split(start, 1)[1].split(end, 1)[0]
            block = start + section + end
            existing = target.read_text() if target.exists() else ''
            if start in existing:
                if existing.count(start) != 1 or existing.count(end) != 1:
                    raise ValueError('Malformed Vivi image-preview markers in AGENTS.md')
                before, rest = existing.split(start, 1)
                _, after = rest.split(end, 1)
                content = (before + block + after).encode()
            else:
                content = (existing.rstrip() + '\n\n' + block + '\n').lstrip().encode()
        if target.exists() and target.read_bytes() == content:
            continue
        if target.exists():
            shutil.copy2(target, target.with_name(target.name + '.bak-gothic-' + stamp))
        target.write_bytes(content)
    if updated != original:
        if config.exists():
            backup = config.with_name(config.name + '.bak-gothic-' + stamp)
            shutil.copy2(config, backup)
            backup.chmod(0o600)
            print(f'Config backup: {backup}')
        with tempfile.NamedTemporaryFile(mode='w', dir=codex_home, delete=False) as output:
            temp = Path(output.name)
            output.write(updated)
        try:
            os.replace(temp, config)
        finally:
            temp.unlink(missing_ok=True)
    print('Gothic footer installed. Restart Codex (a new conversation may be needed for MCP discovery).')
    print('If the footer is still the default: /statusline → Choose a status line provider → Gothic.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--codex-home', type=Path, default=Path.home() / '.codex')
    args = parser.parse_args()
    try:
        install(args.codex_home.expanduser().resolve())
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{exc}\n')
