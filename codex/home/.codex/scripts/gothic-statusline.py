#!/usr/bin/env python3
"""Gothic Codex footer. Dependency-free stdio MCP; never reads chat files or credentials."""
import datetime as dt
import json
import math
import sys
from pathlib import Path

URI = 'ui://gothic-statusline/footer'
PURPLE, BONE, ASH, DIM, GOLD = '#C07FC8', '#D9CFC1', '#6E626C', '#3A3038', '#C9A35A'
FEATHER, CANDLE, HOURGLASS, MOON, CASTLE = '\U000f06d3', '\U000f05e2', '\U000f051f', '\U000f0f65', '\U000f011a'


def text(value, color=BONE):
    return {'type': 'text', 'props': {'color': color, 'preserveWhitespace': True}, 'children': [str(value)]}


def group(*children):
    return {'type': 'text', 'props': {'preserveWhitespace': True}, 'children': list(children)}


def column(*children):
    return {'type': 'col', 'props': {'gap': 0}, 'children': list(children)}


def shortcuts():
    def key(label, action):
        return group(text(label), text(' ' + action, ASH))
    return column(
        group(text('ctrl+shift  ', ASH), key('T', 'new tab'), text(' · ', DIM), key('Enter', 'split')),
        group(text('           ', ASH), key('W', 'close pane'), text(' · ', DIM), key('←/→', 'switch tab')),
    )


def number(value):
    if isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value):
        return value
    return None


def tokens(value):
    value = number(value)
    if value is None:
        return '—'
    return f'{value / 1e6:.1f}M' if value >= 1e6 else f'{value / 1000:.0f}k'


def meter(icon, label, value):
    value = number(value)
    if value is None:
        return group(text(f'{icon} {label:<4} ', ASH), text('━━━━━━━━', DIM), text('   —', ASH))
    used = max(0, min(100, value))
    filled = int(used * 8 / 100 + 0.5)
    color = PURPLE if value >= 85 else GOLD if value >= 60 else BONE
    return group(text(f'{icon} ', color), text(f'{label:<4} ', ASH),
                 text('━' * filled, color), text('━' * (8 - filled), DIM), text(f' {value:3.0f}%', color))


def windows(account):
    snapshots = account.get('rate_limits') or []
    candidates = []
    for snapshot in snapshots:
        if not isinstance(snapshot, dict):
            continue
        matching = {w.get('window_minutes'): w for w in
                    [snapshot.get('primary_limit'), snapshot.get('secondary_limit')]
                    if isinstance(w, dict) and w.get('window_minutes') in (300, 10080)}
        # Keep both windows from the same quota; prefer the main Codex quota.
        candidates.append(((snapshot.get('limit_id') == 'codex', len(matching)), matching))
    return max(candidates, key=lambda item: item[0])[1] if candidates else {}


def reset(window, weekly=False):
    timestamp = number(window.get('resets_at'))
    if timestamp is None:
        return ''
    try:
        when = dt.datetime.fromtimestamp(timestamp).astimezone()
        return when.strftime('%a') if weekly else when.strftime('%I:%M%p').lstrip('0').lower().replace(':00', '')
    except (ValueError, OverflowError, OSError):
        return ''


def render(state):
    thread = state.get('thread') or {}
    model = thread.get('model') or {}
    context = (thread.get('usage') or {}).get('context') or {}
    cwd = (thread.get('workspace') or {}).get('cwd') or ''
    limits = windows(state.get('account') or {})
    short, week = limits.get(300, {}), limits.get(10080, {})
    model_line = group(text(f'{FEATHER} {model.get("display_name") or "Codex"}', PURPLE))
    if model.get('reasoning_level'):
        model_line['children'].append(text(f' · {model["reasoning_level"]}', ASH))
    details = f'{tokens(context.get("used_tokens"))} / {tokens(context.get("context_window_size"))}'
    resets = ' · '.join(s for s in [reset(short), reset(week, True)] if s)
    folder = group(text(f'{CASTLE} ', ASH), text(Path(cwd).name or cwd)) if cwd and Path(cwd) != Path.home() else text('')
    columns = [
        [model_line, meter(HOURGLASS, '5h', short.get('used_percent'))],
        [meter(CANDLE, 'chat', context.get('used_percentage')), meter(MOON, 'week', week.get('used_percent'))],
        [text(details, ASH), text(f'↻ {resets}' if resets else '', ASH)],
        [folder, text('')],
    ]
    # Match Claude's grid: three spaces after A, two after B, three after C.
    left = {'type': 'row', 'props': {'gap': 0, 'wrap': 'wrap', 'rowGap': 0},
            'children': [column(*columns[0]), text('   '), column(*columns[1]),
                         text('  '), column(*columns[2])]}
    if cwd and Path(cwd) != Path.home():
        left['children'].extend([text('   '), column(*columns[3])])
    return {'type': 'row', 'props': {'gap': 3, 'wrap': 'wrap', 'rowGap': 0},
            'children': [left, {'type': 'spacer'}, shortcuts()]}


def dispatch(method, params):
    if method == 'initialize':
        return {'protocolVersion': params.get('protocolVersion', '2024-11-05'),
                'capabilities': {'tools': {}, 'resources': {}},
                'serverInfo': {'name': 'gothic-statusline', 'version': '1.0.0'}}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': [{'name': 'gothic_footer', 'title': 'Gothic — feather, chat and quota bars',
                          'description': 'Display the Gothic two-row Codex footer.',
                          'inputSchema': {'type': 'object', 'properties': {}},
                          'annotations': {'readOnlyHint': True, 'openWorldHint': False},
                          '_meta': {'openai/ui': {'entrypoints': [{'type': 'statusline', 'resourceUri': URI}]}}}]}
    if method == 'resources/list':
        return {'resources': [{'uri': URI, 'name': 'Gothic footer', 'mimeType': 'application/json'}]}
    if method == 'resources/templates/list':
        return {'resourceTemplates': []}
    if method == 'resources/read':
        if params.get('uri') != URI:
            raise ValueError('Unknown resource')
        state = (params.get('_meta') or {}).get('com.openai/codex-statusline-state') or {}
        return {'contents': [{'uri': URI, 'mimeType': 'application/json', 'text': json.dumps(render(state))}]}
    if method == 'tools/call' and params.get('name') == 'gothic_footer':
        return {'content': [{'type': 'text', 'text': 'Select Gothic in /statusline → Choose a status line provider.'}]}
    raise ValueError('Unknown method')


def main():
    for line in sys.stdin:
        request = None
        try:
            request = json.loads(line)
            if 'id' not in request:
                continue
            result = dispatch(request.get('method'), request.get('params') or {})
            response = {'jsonrpc': '2.0', 'id': request['id'], 'result': result}
        except (ValueError, TypeError, AttributeError) as exc:
            response = {'jsonrpc': '2.0', 'id': request.get('id') if isinstance(request, dict) else None,
                        'error': {'code': -32602, 'message': str(exc)}}
        print(json.dumps(response), flush=True)


if __name__ == '__main__':
    main()
