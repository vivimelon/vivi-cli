#!/usr/bin/env python3
"""Render short violin cues from CC0 VSCO recordings, preserving their natural pitch."""
import array
from pathlib import Path
import subprocess
import wave

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT.parents[1] / 'home/.local/share/sounds/codex'


def render(name, notes, filters):
    command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y']
    for note in notes:
        command += ['-i', str(ROOT / f'source/violin-{note}.wav')]
    target = OUTPUT / name
    subprocess.run(command + ['-filter_complex', filters, '-map', '[out]',
                   '-ar', '44100', '-ac', '2', '-c:a', 'pcm_s16le',
                   '-map_metadata', '-1', str(target)], check=True)
    with wave.open(str(target)) as audio:
        params = audio.getparams()
        samples = array.array('h', audio.readframes(audio.getnframes()))
    peak = max(abs(value) for value in samples)
    if not peak:
        raise ValueError('Rendered a silent cue')
    gain = 0.42 * 32767 / peak
    samples = array.array('h', (round(value * gain) for value in samples))
    with wave.open(str(target), 'wb') as audio:
        audio.setparams(params)
        audio.writeframes(samples.tobytes())


def note(input_index, length, fade):
    return (f'[{input_index}:a]aresample=44100,'
            'silenceremove=start_periods=1:start_duration=0.015:start_threshold=-55dB,'
            f'atrim=duration={length},asetpts=PTS-STARTPTS,afade=t=in:d=0.025,'
            f'afade=t=out:st={length-fade:.3f}:d={fade}')


if __name__ == '__main__':
    OUTPUT.mkdir(parents=True, exist_ok=True)
    render('violin-done.wav', ['E5', 'C5'],
           note(0, 0.45, 0.10) + '[a];' + note(1, 0.85, 0.25) + '[b];'
           '[a][b]acrossfade=d=0.05:c1=tri:c2=tri,'
           'aecho=0.9:0.9:60:0.06[out]')
    render('violin-waiting.wav', ['E5', 'G5'],
           note(0, 0.35, 0.12) + '[a];' + note(1, 0.42, 0.15) + ',adelay=450:all=1[b];'
           '[a][b]amix=inputs=2:normalize=0,aecho=0.9:0.9:55:0.06[out]')
