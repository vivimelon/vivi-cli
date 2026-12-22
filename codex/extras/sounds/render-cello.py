#!/usr/bin/env python3
"""Render the Codex cello notification pair with FFmpeg (GPL-2.0-or-later)."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'source/violoncello-7.wav'
OUTPUT = ROOT.parents[1] / 'home/.local/share/sounds/codex'


def render(name, filters):
    subprocess.run([
        'ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(SOURCE),
        '-filter_complex', filters, '-map', '[out]', '-ar', '44100', '-ac', '1',
        '-c:a', 'pcm_s16le', '-map_metadata', '-1', str(OUTPUT / name),
    ], check=True)


if __name__ == '__main__':
    OUTPUT.mkdir(parents=True, exist_ok=True)
    render('cello-done.wav',
        '[0:a]asetrate=12800,aresample=44100,atrim=duration=1.9,'
        'highpass=f=45,lowpass=f=4500,afade=t=in:d=0.05,'
        'afade=t=out:st=1.35:d=0.55,volume=6.0,'
        'aecho=0.8:0.7:70:0.12,alimiter=limit=0.85:level=false[out]')
    render('cello-waiting.wav',
        '[0:a]asplit=2[a][b];'
        '[a]asetrate=17920,aresample=44100,atrim=duration=0.55,'
        'asetpts=PTS-STARTPTS,afade=t=in:d=0.04,afade=t=out:st=0.35:d=0.20[a1];'
        '[b]asetrate=20160,aresample=44100,atrim=duration=0.65,'
        'asetpts=PTS-STARTPTS,afade=t=in:d=0.04,afade=t=out:st=0.40:d=0.25,'
        'adelay=650:all=1[b1];'
        '[a1][b1]amix=inputs=2:normalize=0,highpass=f=60,lowpass=f=4500,'
        'volume=6.0,aecho=0.8:0.7:60:0.10,alimiter=limit=0.85:level=false[out]')
