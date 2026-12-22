#!/usr/bin/env python3
"""Apply Vivi's purple input/activity styling to a Codex 0.179.0 source checkout.

Usage: python3 patches/purple-codex.py /path/to/codex
This edits source only. Build and installation are separate, explicit steps.
"""
import argparse
import datetime
from pathlib import Path
import shutil

PURPLE = 'ratatui::style::Color::Rgb(192, 127, 200)'
MARK = '// Vivi purple input/activity styling'


def transform(style, shimmer, status):
    if all(MARK in s for s in (style, shimmer, status)):
        return style, shimmer, status
    if any(MARK in s for s in (style, shimmer, status)):
        raise ValueError('Partially patched checkout; restore backups before retrying.')

    def replace_once(source, before, after):
        if source.count(before) != 1:
            raise ValueError('Source differs from Codex 0.179.0; refusing to guess: ' + before[:70])
        return source.replace(before, after, 1)

    # Both the editable composer and submitted messages use these shared prompt styles.
    style = replace_once(style,
        'None => Style::default(),\n    }\n}\n/// Pair known text',
        'None => Style::default(),\n    }.fg(' + PURPLE + ')\n}\n/// Pair known text')
    style = replace_once(style,
        'return history_prompt_fallback(effective_stdout_color_level());',
        'return history_prompt_fallback(effective_stdout_color_level()).fg(' + PURPLE + ');')
    # Keep background/contrast calculation; choose the requested foreground at the end.
    start = style.index('fn painted_prompt_style(')
    end = style.index('\npub fn proposed_plan_style_for', start)
    painted = style[start:end]
    if not painted.rstrip().endswith('}\n}'):
        raise ValueError('Unexpected painted_prompt_style layout')
    painted = painted.rstrip()[:-1].rstrip()
    painted += '.fg(' + PURPLE + ')\n}\n'
    style = style[:start] + painted + style[end:]

    # Preserve the shimmer brightness animation, changing its base hue only.
    shimmer = replace_once(shimmer, 'Some((colors.fg?, colors.bg))',
                           'Some(((192, 127, 200), colors.bg))')
    shimmer = replace_once(shimmer, 'return vec![text.to_owned().into()];',
                           'return vec![Span::styled(text.to_owned(), Style::default().fg(' + PURPLE + '))];')
    shimmer = replace_once(shimmer, 'Style::default().dim()', 'Style::default().fg(' + PURPLE + ')')
    status = replace_once(status, 'spans.push(indicator);', 'spans.push(indicator.fg(' + PURPLE + '));')
    return tuple(MARK + '\n' + s for s in (style, shimmer, status))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    args = parser.parse_args()
    base = args.checkout / 'codex-rs/tui/src'
    paths = [base / name for name in ('style.rs', 'summary_shimmer.rs', 'status_indicator_widget.rs')]
    originals = [p.read_text() for p in paths]
    updated = transform(*originals)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for path, before, after in zip(paths, originals, updated):
        if before != after:
            shutil.copy2(path, path.with_name(path.name + '.bak-vivi-' + stamp))
            path.write_text(after)
    print('Purple source styling applied. Build and test before installing; see docs/CODEX-APPEARANCE.md.')


if __name__ == '__main__':
    main()
