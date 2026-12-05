"""Skeleton for a 9:16 animated story video: PIL frames + espeak-ng voices + music bed.

Copy, then edit SCENES, DIALOG and draw_character() for the new story.
Run: python3 story_video.py
Output: story.mp4 (video+audio, ~30 s @ 30 fps)
"""
import math
import os
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SEC = 720, 1280, 30, 30
S = 1.8  # supersample factor
N = FPS * SEC
FRAMES = 'frames'
PARTS = 'parts'
ORIG = 'reference.mp4'  # clip whose music bed is reused

FONT_B = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def px(v):
    return int(v * S)


def bx(x1, y1, x2, y2):
    return [px(x1), px(y1), px(x2), px(y2)]


# (start, end, kind) - kind picks framing/expression in render()
SCENES = [
    (0.0, 3.0, 'wide'),
    (3.0, 6.0, 'hero_close'),
    (6.0, 9.0, 'friend_close'),
    (9.0, 13.0, 'hero_prop'),
    (13.0, 18.0, 'hero_laugh'),
    (18.0, 23.0, 'both_laugh'),
    (23.0, 30.0, 'outro'),
]

# (t0, t1, speaker, line, bubble_side, bubble_top)
DIALOG = [
    (0.5, 2.5, 'FRIEND', 'Lu nyari apa?', 'left', True),
    (3.0, 5.5, 'HERO', 'Kacamata nih, ilang.', 'right', True),
    (6.0, 8.5, 'FRIEND', 'Coba tata mata!', 'left', True),
    (9.0, 12.5, 'HERO', 'Loh, ada di kepala!', 'right', True),
    (13.0, 17.5, 'HERO', 'Ya udah kejatuhan...', 'right', True),
    (18.0, 22.5, 'BOTH', 'Hahahaha!', 'center', True),
    (23.0, 29.5, 'HERO', 'Goblok sih aku.', 'right', True),
]


def background(d, t, night=False):
    top = (40, 35, 50) if night else (240, 232, 214)
    bot = (25, 20, 30) if night else (198, 178, 148)
    for y in range(0, H, 6):
        k = y / H
        d.rectangle([0, px(y), px(W), px(y + 6)],
                    fill=tuple(int(a + (b - a) * k) for a, b in zip(top, bot)))
    d.rectangle([0, px(1090), px(W), px(H)], fill=bot)


def draw_character(d, hx, hy, hr, expr='calm', t=0.0, prop=False):
    """Placeholder body: circle head + eyes + mouth + optional prop."""
    bob = math.sin(t * math.pi * 1.1) * hr * 0.03
    hy += bob
    d.ellipse(bx(hx - hr, hy - hr, hx + hr, hy + hr), fill=(247, 158, 62))
    if prop:
        d.ellipse(bx(hx - hr * 1.1, hy - hr * 1.2, hx + hr * 1.1, hy - hr * 0.1), fill=(32, 30, 36))
    for s in (-1, 1):
        ex = hx + s * hr * 0.4
        r = hr * (0.27 if expr == 'shock' else 0.17)
        d.ellipse(bx(ex - r, hy - r, ex + r, hy + r), fill=(255, 255, 240))
        d.ellipse(bx(ex - hr * 0.06, hy - hr * 0.06, ex + hr * 0.06, hy + hr * 0.06), fill=(40, 36, 34))
    my = hy + hr * 0.5
    if expr == 'laugh':
        d.ellipse(bx(hx - hr * 0.38, my, hx + hr * 0.38, my + hr * 0.55), fill=(40, 36, 34))
    else:
        d.arc(bx(hx - hr * 0.2, my, hx + hr * 0.2, my + hr * 0.2), 0, 180, fill=(40, 36, 34), width=px(hr * 0.05))


def wrap(d, text, font, max_w):
    lines, cur = [], ''
    for word in text.split():
        trial = (cur + ' ' + word).strip()
        if d.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def bubble(d, t, t0, t1, speaker, text, side='left'):
    if not (t0 <= t <= t1):
        return
    f_txt = ImageFont.truetype(FONT_B, px(40))
    f_spk = ImageFont.truetype(FONT_B, px(24))
    lines = wrap(d, text, f_txt, px(560))
    lh = px(46)
    bw = max(d.textlength(l, font=f_txt) for l in lines) + px(48)
    bh = lh * len(lines) + px(74)
    x1 = px(W) / 2 - bw / 2
    y1 = px(52)
    d.rounded_rectangle([x1, y1, x1 + bw, y1 + bh], radius=px(24), fill=(255, 255, 255))
    d.text((x1 + px(20), y1 + px(16)), speaker, font=f_spk, fill=(50, 40, 38))
    for i, line in enumerate(lines):
        d.text((x1 + px(24), y1 + px(60) + i * lh), line, font=f_txt, fill=(30, 26, 30))


def render(t):
    img = Image.new('RGB', (px(W), px(H)), (240, 232, 214))
    d = ImageDraw.Draw(img)
    kind = next((k for s0, s1, k in SCENES if s0 <= t < s1), SCENES[-1][2])
    background(d, t, night=(kind == 'outro'))
    if kind.startswith('both') or kind == 'wide':
        draw_character(d, 200, 720, 105, t=t)
        draw_character(d, 520, 720, 110, t=t, prop=True)
    elif kind == 'hero_prop':
        draw_character(d, 360, 640, 190, expr='shock', t=t, prop=True)
    else:
        draw_character(d, 360, 640, 190, expr=('laugh' if 'laugh' in kind else 'calm'),
                       t=t, prop=kind.startswith('hero'))
    for t0, t1, spk, text, side, _top in DIALOG:
        bubble(d, t, t0, t1, spk, text, side)
    return img.resize((W, H), Image.LANCZOS)


def build_frames():
    shutil.rmtree(FRAMES, ignore_errors=True)
    os.makedirs(FRAMES, exist_ok=True)
    for i in range(N):
        render(i / FPS).save(f'{FRAMES}/f{i:04d}.png')
    subprocess.run(['ffmpeg', '-y', '-framerate', str(FPS), '-i', f'{FRAMES}/f%04d.png',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '19',
                    '-movflags', '+faststart', 'video_only.mp4'], check=True)


def build_audio():
    os.makedirs(PARTS, exist_ok=True)
    subprocess.run(['ffmpeg', '-y', '-i', ORIG, '-vn', '-ac', '1', '-ar', '44100',
                    '-t', str(SEC), f'{PARTS}/bed_raw.wav'], check=True)
    subprocess.run(['ffmpeg', '-y', '-i', f'{PARTS}/bed_raw.wav', '-af', 'volume=0.22',
                    f'{PARTS}/bed.wav'], check=True)
    pitch = {'FRIEND': 78, 'HERO': 92, 'BOTH': 85}
    inputs = ['-i', f'{PARTS}/bed.wav']
    filters = []
    for i, (t0, _t1, spk, text, _s, _a) in enumerate(DIALOG):
        raw = f'{PARTS}/raw{i}.wav'
        out = f'{PARTS}/voice{i}.wav'
        subprocess.run(['espeak-ng', '-v', 'id', '-p', str(pitch[spk]), '-s', '150',
                        '-w', raw, text], check=True)
        subprocess.run(['ffmpeg', '-y', '-i', raw, '-af',
                        'asetrate=44100*1.28,aresample=44100,atempo=0.92,volume=1.35',
                        '-ar', '44100', '-ac', '1', out], check=True)
        inputs += ['-i', out]
        ms = int(t0 * 1000)
        filters.append(f'[{i + 1}:a]adelay={ms}|{ms},volume=1.3[v{i}]')
    filters.append('[0:a]' + ''.join(f'[v{i}]' for i in range(len(DIALOG))) +
                   f'amix=inputs={len(DIALOG) + 1}:duration=first:normalize=0[out]')
    subprocess.run(['ffmpeg', '-y'] + inputs + ['-filter_complex', ';'.join(filters),
                    '-map', '[out]', '-t', str(SEC), f'{PARTS}/mix.wav'], check=True)
    subprocess.run(['ffmpeg', '-y', '-i', 'video_only.mp4', '-i', f'{PARTS}/mix.wav',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-shortest',
                    'story.mp4'], check=True)


if __name__ == '__main__':
    build_frames()
    build_audio()
    print('done: story.mp4')