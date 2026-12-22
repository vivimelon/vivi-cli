# Codex violin notifications

- `violin-done.wav`: a gentle E5–C5 phrase, about 1.3 seconds.
- `violin-waiting.wav`: two short rising notes, E5–G5, about 0.9 seconds.

These use soft, naturally pitched solo violin recordings. The renderer trims
and arranges the notes, adds short fades and a small room tail, and balances
the output peaks to 42% (-7.5 dBFS). No pitch shifting is used.

The installed WAVs live in `../../home/.local/share/sounds/codex/` and play
through `~/.codex/scripts/notify.sh`.

Recreate them with FFmpeg and Python:

```bash
python3 codex/extras/sounds/render-violin.py
```

## Source and license

The source recordings are from [VS Chamber Orchestra: Community Edition](https://github.com/sgossner/VSCO-2-CE)
by Sam Gossner and Simon Dalzell, with sample cutting by Elan Hickler/Soundemote.
Upstream revision: `440300901dfe9275fd84e0b7763af1f8443ae62e`.

| Local file | Upstream path |
|---|---|
| `source/violin-C5.wav` | `Strings/Solo Violin/Arco Vib/LLVln_ArcoVib_C5_p.wav` |
| `source/violin-E5.wav` | `Strings/Solo Violin/Arco Vib/LLVln_ArcoVib_E5_p.wav` |
| `source/violin-G5.wav` | `Strings/Solo Violin/Arco Vib/LLVln_ArcoVib_G5_p.wav` |

The recordings are CC0-1.0; the full dedication is included in `COPYING-CC0`.
The arranged notification WAVs and this renderer are also dedicated under CC0-1.0.
Created December 22, 2026. These replace the earlier cello cues.
