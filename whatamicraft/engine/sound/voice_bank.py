"""Synthesize only distinct short lines, on the desktop, with local Kokoro weights."""
import argparse
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
import wave

from whatamicraft.engine.script.script_writer import BANK, WINDOWS, clip, script, spoken


def load_model(root, threads):
    import sherpa_onnx as so
    kokoro = so.OfflineTtsKokoroModelConfig(
        model=str(root/'model.onnx'), voices=str(root/'voices.bin'),
        tokens=str(root/'tokens.txt'), data_dir=str(root/'espeak-ng-data'), lang='en-us')
    config = so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(
        kokoro=kokoro, num_threads=threads, provider='cpu'))
    if not config.validate():
        raise ValueError('Revisá la ruta al modelo Kokoro.')
    return so.OfflineTts(config)


def synthesize(model, line, window, path):
    import numpy as np
    # Trim model padding, never crop the final phoneme to fit a shot.
    rate = 1.04
    for attempt in range(3):
        result = model.generate(spoken(line), sid=3, speed=rate)
        sr = result.sample_rate
        audio = np.asarray(result.samples, dtype=float)
        active = np.flatnonzero(abs(audio) > .002)
        if sr != 24000 or len(active) < 500 or not np.all(np.isfinite(audio)):
            raise ValueError('Audio inválido para '+line)
        audio = audio[max(0, active[0]-480):active[-1]+1200]
        duration = len(audio)/sr
        if duration <= window:
            break
        rate = min(1.26, rate*duration/window*1.04)
    if duration > window:
        raise ValueError(f'Acortá la línea ({duration:.2f} s): {line}')
    audio[:144] *= np.linspace(0, 1, 144)
    audio[-240:] *= np.linspace(1, 0, 240)
    audio *= .88 / np.max(abs(audio))
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        with wave.open(tmp, 'wb') as wav:
            wav.setparams((1, 2, sr, 0, 'NONE', ''))
            wav.writeframes((audio*32767).astype('<i2').tobytes())
    os.replace(tmp.name, path)
    print(f'{duration:.2f}s  {rate:.2f}x  {line}', flush=True)


def valid_clip(path, window):
    try:
        with wave.open(str(path),'rb') as f:
            n = f.getnframes()
            if ((f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, 24000)
                    or not 4800 <= n <= int(24000*window)):
                return False
            data = f.readframes(n)
            return len(data) == 2*n and any(data)
    except (EOFError, OSError, wave.Error):
        return False


def main():
    parser = argparse.ArgumentParser(description='Preparar las voces locales a partir de --plan')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--model', type=Path)
    mode.add_argument('--check', action='store_true', help='Comprobar las voces sin cargar el modelo')
    parser.add_argument('--export', type=Path, help='Copiar solo las líneas del plan a una carpeta nueva')
    parser.add_argument('--out', type=Path, default=BANK)
    parser.add_argument('--threads', type=int, default=3)
    parser.add_argument('--v09', choices=('macro','dive','duel'))
    args = parser.parse_args()
    cards = json.load(sys.stdin)
    if not args.check:
        args.out.mkdir(parents=True, exist_ok=True)
    lines = {}
    for card in cards.values():
        if args.v09:
            from whatamicraft.engine.formats.formats import setup
            text = setup(card, args.v09)[1]
        else:
            text = script(card)[1]
        for line, window in zip(text, WINDOWS, strict=True):
            lines[line] = min(lines.get(line, window), window)
    model = None
    failures = []
    for line, window in lines.items():
        path = clip(line, args.out)
        if valid_clip(path, window):
            continue
        if args.check:
            failures.append('Falta la voz o está incompleta para '+line)
            continue
        if model is None:
            model = load_model(args.model, args.threads)
        try:
            synthesize(model, line, window, path)
        except ValueError as e:
            failures.append(str(e))
    if failures:
        sys.exit('\n'.join(failures))
    if args.export:
        args.export.mkdir(parents=True)
        for line in lines:
            path = clip(line, args.out)
            shutil.copyfile(path, args.export/path.name)
    print(f'{len(lines)} líneas disponibles para {len(cards)} episodios.')


if __name__ == '__main__':
    main()
