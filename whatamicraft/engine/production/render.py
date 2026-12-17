"""Offline entry point. Use a fresh destination for every take."""
import argparse
from pathlib import Path
import subprocess
import tempfile
from whatamicraft.engine.script.timeline import FPS, LENGTH
from whatamicraft.engine.formats.episode import episode
from whatamicraft.engine.production.pipeline import stream


def render(output, width, name, workers=3, *, compiled=None, cover_time=None, length=LENGTH, cover_frame=None, embed_cover_frame=False):
    frame,soundtrack=compiled or episode(name)
    height = width * 16 // 9
    output = Path(output).resolve()
    cover = output.with_suffix('.png')
    if output.suffix.lower() != '.mp4' or output.exists() or cover.exists():
        raise SystemExit('Elegí un nombre .mp4 nuevo, sin MP4 ni PNG del mismo nombre.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        dst = Path(folder)
        soundtrack(dst / 'track.wav')
        first_frame = None
        if cover_frame is not None:
            cover_surf = cover_frame(width)
            cover_surf.write_to_png(str(dst / 'cover.png'))
            if embed_cover_frame:
                first_frame = cover_surf
        else:
            frame(cover_time if cover_time is not None else 0.09 if name=='note' else (1.18 if name in ('solar','control') else 0.50), width).write_to_png(str(dst / 'cover.png'))
        args = [
            'ffmpeg', '-v', 'error', '-nostdin',
            '-f', 'rawvideo', '-pixel_format', 'bgr0',
            '-video_size', f'{width}x{height}', '-framerate', str(FPS),
            '-i', 'pipe:0', '-i', str(dst / 'track.wav'),
            '-filter_threads', '1', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
            '-c:v', 'libx264', '-crf', '16', '-preset', 'veryfast',
            '-threads', '1' if workers == 1 else '4', '-g', '60',
            '-c:a', 'aac', '-b:a', '224k',
            '-movflags', '+faststart', str(dst / 'movie.mp4'),
        ]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as enc:
            stream(frame,width,length*FPS,FPS,workers,enc.stdin,first_frame=first_frame)
            enc.stdin.close()
            if enc.wait():
                raise SystemExit('Falló FFmpeg')
        (dst / 'movie.mp4').rename(output)
        (dst / 'cover.png').rename(cover)
    if compiled is None:
        print(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', nargs='?', default='WhatAmICraft-03.mp4')
    parser.add_argument("--episode",default='solar')
    parser.add_argument('--draft', action='store_true')
    parser.add_argument('--workers',type=int,default=3,choices=range(1,9))
    args = parser.parse_args()
    render(args.output, 540 if args.draft else 1080,args.episode,args.workers)
