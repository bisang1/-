"""Render loop -> H.264, audio mux with loudness normalisation (-14 LUFS), and QC helpers
(preview frames with the safe zone, contact sheet, loudness readout, caption width check)."""
import os
import re
import subprocess
import numpy as np
from PIL import Image
from . import gfx, captions


def render(frame_fn, n_frames, out_mp4, audio_wav=None, fps=gfx.FPS, crf=18, grain=3, size=(gfx.OW, gfx.OH)):
    """frame_fn(f) -> uint8 (H, W, 3) at full resolution."""
    tmp = out_mp4 + '.video.mp4'
    vf = f'noise=alls={grain}:allf=t' if grain else 'null'
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{size[0]}x{size[1]}', '-r', str(fps),
           '-i', '-', '-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf), '-pix_fmt', 'yuv420p', tmp]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(n_frames):
        pr.stdin.write(np.ascontiguousarray(frame_fn(f)).tobytes())
        if f % 150 == 0:
            print(f'  frame {f}/{n_frames}', flush=True)
    pr.stdin.close()
    pr.wait()
    if audio_wav:
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', tmp, '-i', audio_wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                        '-af', 'loudnorm=I=-14:TP=-1.0:LRA=9', '-ar', '48000', '-c:a', 'aac', '-b:a', '256k', '-shortest',
                        '-movflags', '+faststart', out_mp4], check=True)
        os.remove(tmp)
    else:
        os.replace(tmp, out_mp4)
    return out_mp4


def preview(frame_fn, times, prefix='prev', fps=gfx.FPS, safe=True, sheet=True):
    """Save half-size previews (with safe-zone tint) at the given seconds, plus one sheet image."""
    ims = []
    for t in times:
        im = Image.fromarray(frame_fn(int(round(t * fps)))).resize((540, 960), Image.BILINEAR)
        if safe:
            im = captions.safe_overlay(im)
        ims.append(im)
    if sheet and ims:
        cols = min(6, len(ims))
        rows = (len(ims) + cols - 1) // cols
        s = Image.new('RGB', (270 * cols, 480 * rows))
        for i, im in enumerate(ims):
            s.paste(im.resize((270, 480)), ((i % cols) * 270, (i // cols) * 480))
        s.save(f'{prefix}_sheet.png')
        return f'{prefix}_sheet.png'
    return None


def contact_sheet(mp4, out_png, fps=1.5, cols=10):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mp4, '-vf', f'fps={fps},scale=150:-1,tile={cols}x8', '-frames:v', '1', out_png], check=True)
    return out_png


def loudness(mp4):
    r = subprocess.run(['ffmpeg', '-i', mp4, '-af', 'ebur128=framelog=quiet', '-f', 'null', '-'], capture_output=True, text=True)
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)
    return float(m[-1]) if m else None


def duration(mp4):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp4], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)
