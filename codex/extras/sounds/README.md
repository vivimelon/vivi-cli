# Codex cello notifications

- `cello-done.wav`: one lower, sustained cello cue with a soft release.
- `cello-waiting.wav`: two short higher cello notes for attention.

The installed WAVs live in `../../home/.local/share/sounds/codex/` and play
through `~/.codex/scripts/notify.sh`. Claude's sounds are configured separately.

Recreate the WAVs with FFmpeg:

```bash
python3 codex/extras/sounds/render-cello.py
```

Both are modified versions of `source/violoncello-7.wav` from Sound Icons,
distributed with Speech Dispatcher 0.12.1 on Fedora. Sound Icons copyright
(C) 2003 Brailcom, o.p.s.; licensed under GPL-2.0-or-later. The original sample,
upstream notice, full license (`COPYING`), and rendering script are included.
Changes made December 22, 2026: pitch/time changes, trimming, note arrangement,
fades, filtering, gain balancing, and a short room echo. These derived WAVs
and the rendering script are also GPL-2.0-or-later.
