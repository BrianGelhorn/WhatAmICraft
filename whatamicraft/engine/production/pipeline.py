"""Ordered rendering into bounded, anonymous shared memory. No frame files."""
import mmap
import multiprocessing as mp
import sys
import threading
from collections import deque

_frame = _shared = None

def _start(frame, shared):
    global _frame, _shared
    _frame, _shared = frame, shared

def _draw(job):
    n, slot, width, fps, size = job
    try:
        surface = _frame(n / fps, width)
    except Exception as error:
        raise RuntimeError(f'Cuadro {n} a {width}px: {type(error).__name__} {error}') from None
    pixels = surface.get_data()
    if len(pixels) != size:
        raise ValueError("Tamaño de fotograma inesperado")
    _shared[slot*size:(slot+1)*size] = pixels
    return n

def stream(frame, width, count, fps, workers, sink, *, first_frame=None):
    """The parent writes to FFmpeg. A slot is reused only after its write."""
    if not 1 <= workers <= 8:
        raise ValueError("Elegí entre 1 y 8 procesos")
    size = width * (width * 16 // 9) * 4
    start = 0
    if first_frame is not None and count > 0:
        pixels = first_frame.get_data()
        if len(pixels) != size:
            raise ValueError("Tamaño de fotograma de portada inesperado")
        sink.write(pixels)
        print(f'0/{count}', flush=True)
        start = 1
    if start >= count:
        return
    if workers == 1 or not sys.platform.startswith("linux") or threading.active_count() > 1:
        for n in range(start, count):
            surface = frame(n/fps, width)
            sink.write(surface.get_data())
            if n % 90 == 0:
                print(f'{n}/{count}', flush=True)
        return
    slots = workers + 1
    ctx = mp.get_context("fork")
    with mmap.mmap(-1, slots * size) as shared:
        with ctx.Pool(workers, initializer=_start, initargs=(frame,shared)) as pool:
            def submit(n):
                return pool.apply_async(_draw, ((n,n%slots,width,fps,size),))
            pending=deque(submit(n) for n in range(start, min(start + slots, count)))
            for n in range(start, count):
                if pending.popleft().get(timeout=120) != n:
                    raise RuntimeError("Secuencia de cuadros incorrecta")
                offset = (n%slots)*size
                with memoryview(shared)[offset:offset+size] as pixels:
                    sink.write(pixels)
                if n + slots < count:
                    pending.append(submit(n+slots))
                if n % 90 == 0:
                    print(f'{n}/{count}', flush=True)
