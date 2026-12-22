import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = ROOT / 'home/.codex/scripts/gothic-statusline.py'
spec = importlib.util.spec_from_file_location('gothic', PROVIDER)
gothic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gothic)


def leaves(node):
    if isinstance(node, str):
        return node
    return ''.join(leaves(child) for child in node.get('children', []) if child is not None)


class FooterTests(unittest.TestCase):
    def test_real_snapshot_fields_and_alignment(self):
        state = {'thread': {'model': {'display_name': 'GPT-6', 'reasoning_level': 'high'},
                           'workspace': {'cwd': '/home/vivi/project'},
                           'usage': {'context': {'used_percentage': 14, 'used_tokens': 57000,
                                                  'context_window_size': 400000}}},
                 'account': {'rate_limits': [{'limit_id': 'codex',
                    'primary_limit': {'window_minutes': 300, 'used_percent': 25, 'resets_at': 1797916500},
                    'secondary_limit': {'window_minutes': 10080, 'used_percent': 75, 'resets_at': 1798000000}}]}}
        tree = gothic.render(state)
        rendered = leaves(tree)
        for value in [gothic.FEATHER, 'GPT-6', 'high', 'chat', '5h', 'week', '14%', '25%', '75%', '57k / 400k', 'project']:
            self.assertIn(value, rendered)
        grid, spacer, hints = tree['children']
        cols = [child for child in grid['children'] if child['type'] == 'col']
        self.assertEqual(len(cols), 4)
        self.assertTrue(all(len(c['children']) == 2 for c in cols))
        self.assertEqual(spacer['type'], 'spacer')
        model_text = cols[0]['children'][0]['children'][0]
        self.assertEqual(model_text['props']['color'], '#C07FC8')
        self.assertIn('ctrl+shift  T new tab', leaves(hints['children'][0]))
        self.assertTrue(leaves(hints['children'][1]).startswith('           W close pane'))
        self.assertLess(len(json.dumps(tree).encode()), 65536)

    def test_missing_and_over_limit_values(self):
        self.assertIn('—', leaves(gothic.render({})))
        self.assertNotIn('0%', leaves(gothic.render({})))
        self.assertIn('120%', leaves(gothic.meter('x', 'test', 120)))
        self.assertEqual(leaves(gothic.meter('x', 'test', 120)).count('━'), 8)
        self.assertEqual(gothic.reset({'resets_at': 1e300}), '')

    def test_stdio_discovery_and_read(self):
        requests = [{'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2024-11-05'}},
                    {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
                    {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
                    {'jsonrpc': '2.0', 'id': 3, 'method': 'resources/read',
                     'params': {'uri': gothic.URI, '_meta': {'com.openai/codex-statusline-state': {}}}}]
        proc = subprocess.run([sys.executable, str(PROVIDER)],
                              input='\n'.join(json.dumps(r) for r in requests) + '\n',
                              capture_output=True, text=True, check=True)
        responses = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([r['id'] for r in responses], [1, 2, 3])
        tool = responses[1]['result']['tools'][0]
        self.assertEqual(tool['_meta']['openai/ui']['entrypoints'][0]['resourceUri'], gothic.URI)
        self.assertEqual(json.loads(responses[2]['result']['contents'][0]['text'])['type'], 'row')
        self.assertEqual(proc.stderr, '')

    def test_install_preserves_settings_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            config = home / 'config.toml'
            original = '# Keep this comment\nmodel = "example"\nsecret_for_test = "preserve-me"\n[tui]\nstatus_line = [\n "model",\n "context-used"\n]\n[features]\nmemories = true\n'
            config.write_text(original)
            (home / 'AGENTS.md').write_text('Keep my existing instructions.\n')
            command = [sys.executable, str(ROOT / 'install-codex-statusline.py'), '--codex-home', str(home)]
            subprocess.run(command, capture_output=True, check=True)
            first = config.read_text()
            parsed = tomllib.loads(first)
            self.assertIn('# Keep this comment', first)
            self.assertEqual(parsed['secret_for_test'], 'preserve-me')
            self.assertEqual(parsed['tui']['status_line'], ['model', 'context-used'])
            self.assertTrue(parsed['features']['memories'])
            self.assertEqual(parsed['tui']['status_line_provider']['server'], 'gothic-statusline')
            self.assertTrue((home / 'scripts/gothic-statusline.py').exists())
            instructions = (home / 'AGENTS.md').read_text()
            self.assertTrue(instructions.startswith('Keep my existing instructions.'))
            self.assertIn('Do not open images in the Codex', instructions)
            self.assertIn('thumbnails inline in the terminal conversation', instructions)
            self.assertNotIn('mcp__codex_tui__open_in_codex', instructions)
            backup = next(home.glob('config.toml.bak-gothic-*'))
            self.assertEqual(backup.read_text(), original)
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
            subprocess.run(command, capture_output=True, check=True)
            self.assertEqual(config.read_text(), first)
            self.assertEqual((home / 'AGENTS.md').read_text(), instructions)
            self.assertEqual(len(list(home.glob('config.toml.bak-gothic-*'))), 1)


if __name__ == '__main__':
    unittest.main()
