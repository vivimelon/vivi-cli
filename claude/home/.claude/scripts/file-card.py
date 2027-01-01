#!/usr/bin/python3 -I
"""What the file-cards mod shows for a file, as JSON.

file-card.py sound PATH   -> {"seconds", "wave": [0..1, ...]}
file-card.py picture PATH -> {"file": small PNG copy, "width", "height"}
Answers are kept in ~/.cache/file-cards for 30 days, so reopening an old chat is quick.
"""
import array
import hashlib
import json
import os
import subprocess
import sys
import time

CACHE = os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'), 'file-cards')
BARS, RATE, KEEP_DAYS = 48, 4000, 30


def sound(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f'file:{path}', '-t', '7200', '-vn', '-ac', '1', '-ar', str(RATE), '-f', 's16le', '-'],
                         stdin=subprocess.DEVNULL, capture_output=True, check=True).stdout
    samples = array.array('h', raw[:len(raw) // 2 * 2])
    if not samples:
        raise ValueError('no sound in it')
    size, wave = len(samples) / BARS, []
    for i in range(BARS):
        part = samples[int(i * size):max(int(i * size) + 1, int((i + 1) * size))]
        part = part[::max(1, len(part) // 2000)]
        wave.append((sum(v * v for v in part) / len(part)) ** .5)
    top = max(wave) or 1
    return {'seconds': round(len(samples) / RATE, 2), 'wave': [round((v / top) ** .7, 2) for v in wave]}


def picture(path, name):
    out = os.path.join(CACHE, name + '.png')
    subprocess.run(['magick', f'{path}[0]', '-auto-orient', '-thumbnail', '1000x700>', f'png:{out}'],
                   stdin=subprocess.DEVNULL, capture_output=True, check=True)
    size = subprocess.run(['magick', 'identify', '-format', '%w %h', out], capture_output=True, text=True, check=True).stdout.split()
    return {'file': out, 'width': int(size[0]), 'height': int(size[1])}


def tidy():
    for entry in os.scandir(CACHE):
        if time.time() - entry.stat().st_mtime > KEEP_DAYS * 86400:
            os.unlink(entry.path)


kind, path = sys.argv[1:]
os.makedirs(CACHE, mode=0o700, exist_ok=True)
name = hashlib.sha256(f'1 {kind} {path} {os.stat(path).st_mtime_ns}'.encode()).hexdigest()[:32]
kept = os.path.join(CACHE, name + '.json')
try:
    with open(kept) as f:
        answer = json.load(f)
    if kind == 'picture' and not os.path.exists(answer['file']):
        raise FileNotFoundError
except (OSError, ValueError):
    answer = sound(path) if kind == 'sound' else picture(path, name)
    with open(kept, 'w') as f:
        json.dump(answer, f)
    try:
        tidy()
    except OSError:
        pass  # another chat was tidying at the same time
print(json.dumps(answer))
