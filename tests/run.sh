#!/usr/bin/env bash
# All tests, side by side (about 15 seconds). Uses pretend home folders; your own setup is never touched.
cd "$(dirname "$0")/.." || exit 1
{
  python3 -B -c "import tests.test_vivi as t, unittest
for c in (t.Applying, t.Widgets, t.Greeting, t.Setup):
    print(*(f'tests.test_vivi.{c.__name__}.{n}' for n in unittest.TestLoader().getTestCaseNames(c)), sep='\n')"
  echo "tests.test_vivi.Settings tests.test_vivi.Themes"
  echo "discover -s codex/tests"
} | xargs -P 6 -d '\n' -I{} sh -c 'out=$(python3 -B -m unittest {} 2>&1) && echo "ok    {}" || { echo "$out"; echo "FAIL  {}"; exit 1; }' \
  && echo "All good." || { echo "Something failed."; exit 1; }
