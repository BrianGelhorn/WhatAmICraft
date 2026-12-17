"""Single-writer inventory on the mini PC. No publishing or network listener."""
import argparse
from contextlib import contextmanager, redirect_stdout
import fcntl
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
# Direct CLI, SSH commands and timers must see the same private native libraries.
if (__name__ == "__main__" and not os.environ.get("WAC_RUNTIME_ACTIVE")
        and (Path.home() / ".local/opt/whatamicraft/runtime/usr").is_dir()):
    os.execv("/bin/bash", ["bash", str(ROOT.parent.parent / "deploy" / "runtime.sh"), "/usr/bin/python3", *sys.argv])

DATA = Path(os.environ.get("WAC_DATA", Path.home() / ".local/share/whatamicraft"))
REPO = ROOT.parents[1]
ENGINE = ROOT.parent / "engine"
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
LIMITS = {".json": 128*1024, ".png": 8*1024**2, ".mp4": 64*1024**2}
STATES = ("ready", "published", "rejected")
TARGET = 7
DESKTOP_TTL = 300  # A desktop polls every two minutes when idle.
REMOTE = "/usr/bin/python3 -m whatamicraft.studio.inventory"


def catalog():
    from whatamicraft.engine.generate import load_cards, select
    cards = load_cards()
    return {key: cards[key] for key in select(cards, None, len(cards), 42)}


def paths(folder, key):
    base = "WhatAmICraft-" + key.replace("_", "-")
    return [folder / (base + ext) for ext in LIMITS]


def complete(folder, key):
    return all(p.is_file() and 0 < p.stat().st_size <= LIMITS[p.suffix]
               for p in paths(folder, key))


def validate(folder, key, cards):
    import cairo
    from whatamicraft.engine.quality.verify import verify
    from whatamicraft.engine.script.script_writer import VOICE, script
    from whatamicraft.engine.script.timeline import LENGTH, SHORT_LENGTH, SHORT_REVEAL as REVEAL
    meta, cover, video = paths(folder, key)
    if not complete(folder, key):
        raise ValueError("Trío incompleto")
    info = json.loads(meta.read_bytes())
    if info["draft"] is not False or info["card"] != json.loads(json.dumps(cards[key])):
        raise ValueError("Ficha distinta de la versión de producción")
    if info.get("edition") == 10:
        if (not isinstance(info.get("seconds"), int) or not 15 <= info["seconds"] <= 30
                or info.get("style") not in ("quiz", "snappy", "natural-pulse", "slime-pulse")
                or not info.get("lines") or not info.get("shots")):
            raise ValueError("La ficha no corresponde al formato Quiz")
    elif info.get("edition") == 8:
        rows, lines = script(cards[key])
        if (info.get("seconds") != SHORT_LENGTH or info.get("reveal") != REVEAL
                or info.get("voice") not in (VOICE, "off") or info.get("lines") != lines
                or info.get("shots") != [row["fact"] for row in rows]):
            raise ValueError("La ficha no corresponde al guion de 9 segundos")
    elif info.get("edition", 7) != 7:
        raise ValueError("Edición desconocida")
    png = cairo.ImageSurface.create_from_png(str(cover))
    if (png.get_width(), png.get_height()) != (1080, 1920):
        raise ValueError("Portada inválida")
    size = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                    "-show_entries", "stream=width,height", "-of", "csv=p=0", video])
    if size.strip() != b"1080,1920":
        raise ValueError("Resolución incorrecta")
    expected_len = info["seconds"] if info.get("edition") == 10 else (SHORT_LENGTH if info.get('edition')==8 else LENGTH)
    with redirect_stdout(sys.stderr):
        verify(video, expected_len)
    return info


def instrumental(source, destination, key, cards, info):
    """Reuse a validated picture track. Only the music and effects are remixed."""
    from whatamicraft.engine.script.script_writer import VOICE, script
    from whatamicraft.engine.sound.short_audio import soundtrack
    if info.get("edition") != 8 or info.get("voice") != VOICE:
        return
    if destination.exists():
        raise ValueError("Ya existe la versión sin voz")
    _, pic, video = paths(source, key)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        root = Path(temp)
        mix = root / "mix.wav"
        staged = root / "instrumental"
        staged.mkdir()
        meta, cover, mp4 = paths(staged, key)
        soundtrack(mix, card=cards[key], rows=script(cards[key])[0], voices=())
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", video, "-i", mix,
                        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "224k", "-movflags", "+faststart", mp4], check=True)
        cover.hardlink_to(pic)
        meta.write_text(json.dumps(dict(info, voice="off"), indent=2) + "\n")
        validate(staged, key, cards)
        staged.rename(destination)


class Inventory:
    def __init__(self, data, cards):
        self.data, self.cards = data, cards
        for name in (*STATES, "incoming"):
            (data / name).mkdir(mode=0o700, parents=True, exist_ok=True)
        self.state = data / "state.json"

    @contextmanager
    def locked(self):
        with (self.data / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = json.loads(self.state.read_text()) if self.state.exists() else {}
            job = state.get("job")
            if job and (job["expires"] <= time.time() or self.used(job["key"])):
                if job["worker"] == "desktop" and job["expires"] <= time.time():
                    state.pop("desktop_seen", None)
                state.pop("job")
            yield state
            temp = self.state.with_suffix(".tmp")
            temp.write_text(json.dumps(state))
            temp.replace(self.state)

    def used(self, key):
        return any((self.data / status / key).exists() for status in STATES)

    def status(self, state):
        existing = {s: sorted(p.name for p in (self.data / s).iterdir() if p.is_dir())
                    for s in STATES}
        broken = [k for k in existing["ready"] if k not in self.cards or
                  not complete(self.data / "ready" / k, k)]
        ready = [k for k in existing["ready"] if k not in broken]
        next_key = next((key for key in self.cards if not self.used(key)), None)
        # Prefer the desktop, even at zero stock, when it has checked in recently.
        # After a failed render the mini PC can fill the empty slot while it recovers.
        recent = time.time() - state.get("desktop_seen", 0) <= DESKTOP_TTL
        failure = state.get("last_error")
        if failure and failure[1] == "desktop" and time.time()-failure[2] <= DESKTOP_TTL:
            recent = False
        worker = "desktop" if ready or recent else "noblex"
        if not next_key or len(ready) >= TARGET or state.get("paused"):
            worker = None
        job = state.get("job")
        return {**existing, "ready": ready, "incomplete": broken, "target": TARGET,
                "paused": bool(state.get("paused")), "next": next_key,
                "worker": worker if not job else None,
                "running": {k: v for k, v in job.items() if k != "token"} if job else None,
                "last_error": state.get("last_error")}

    def claim(self, worker):
        with self.locked() as state:
            if worker == "desktop":
                state["desktop_seen"] = int(time.time())
            status = self.status(state)
            if worker != status["worker"] or worker not in ("desktop", "noblex"):
                return None
            if shutil.disk_usage(self.data).free < 512*1024**2:
                raise OSError("Menos de 512 MiB libres en el controlador")
            seconds = 1200 if worker == "desktop" else 7200
            job = dict(key=status["next"], worker=worker, token=secrets.token_hex(16),
                       expires=int(time.time()) + seconds)
            state["job"] = job
            return job

    def fail(self, token):
        with self.locked() as state:
            if state.get("job", {}).get("token") == token:
                job = state.pop("job")
                state["last_error"] = [job["key"], job["worker"], int(time.time())]

    def mark(self, key, destination):
        if key not in self.cards or destination not in ("published", "rejected"):
            raise ValueError("Revisá el ID y el estado")
        with self.locked():
            src = self.data / "ready" / key
            if destination == "published" and not complete(src, key):
                raise ValueError("Faltan archivos")
            src.rename(self.data / destination / key)

    def check(self, state, key, token):
        if key not in self.cards:
            raise ValueError("ID ajeno al catálogo")
        job = state.get("job", {})
        if token is not None and (job.get("token") != token or job.get("key") != key):
            raise ValueError("Reserva vencida o ajena")
        if token is None and job.get("key") == key:
            raise ValueError("Render en curso")
        return not self.used(key)

    def accept(self, folder, key, token):
        info = validate(folder, key, self.cards)
        if info.get("edition") == 8:
            instrumental(folder, folder / "instrumental", key, self.cards, info)
        with self.locked() as state:
            if not self.check(state, key, token):
                return "skipped"
            folder.rename(self.data / "ready" / key)
            if token is not None:
                state.pop("job")
                state.pop("last_error", None)
            return "ready"

    def receive(self, src, token):
        key, sizes = json.loads(src.readline(1024))
        if len(sizes) != len(LIMITS) or not all(type(n) is int and 0 < n <= max_n
                                              for n, max_n in zip(sizes, LIMITS.values())):
            raise ValueError("Tamaños inválidos")
        with self.locked() as state:
            duplicate = not self.check(state, key, token)
        if duplicate:
            # Drain the sender outside the inventory lock.
            remaining = sum(sizes)
            while remaining:
                chunk = src.read(min(remaining, 256*1024))
                if not chunk:
                    raise EOFError("Envío incompleto")
                remaining -= len(chunk)
            return "skipped"
        with tempfile.TemporaryDirectory(dir=self.data / "incoming") as folder:
            for path, size in zip(paths(Path(folder), key), sizes):
                with path.open("xb") as dst:
                    while size:
                        chunk = src.read(min(size, 1024*256))
                        if not chunk:
                            raise EOFError("Envío incompleto")
                        dst.write(chunk)
                        size -= len(chunk)
            return self.accept(Path(folder), key, token)


def render(folder, key, workers):
    subprocess.run([sys.executable, ENGINE / "generate.py", "--block", key, "--voice", "auto",
                    "--out", folder, "--workers", str(workers)], check=True, stdout=sys.stderr)


def upload(command, folder, key):
    if not complete(folder, key):
        raise ValueError("Faltan archivos de " + key)
    files = paths(folder, key)
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        with process.stdin as stream:
            stream.write((json.dumps([key, [f.stat().st_size for f in files]]) + "\n").encode())
            for path in files:
                with path.open("rb") as src:
                    shutil.copyfileobj(src, stream)
        if process.wait():
            raise RuntimeError("Falló la recepción")


def desktop(command, cards):
    job = json.loads(subprocess.check_output([*command, "claim"]))
    if job is None:
        return
    key, token = job["key"], job["token"]
    if key not in cards or len(token) != 32 or any(c not in "0123456789abcdef" for c in token):
        raise ValueError("Respuesta de control inválida")
    try:
        with tempfile.TemporaryDirectory() as folder:
            render(Path(folder), key, 3)
            upload([*command, "receive", token], Path(folder), key)
    except BaseException:
        subprocess.run([*command, "fail", token], check=False)
        raise


def local(queue):
    job = queue.claim("noblex")
    if not job:
        return
    try:
        with tempfile.TemporaryDirectory(dir=queue.data / "incoming") as folder:
            render(Path(folder), job["key"], 1)
            queue.accept(Path(folder), job["key"], job["token"])
    except BaseException:
        queue.fail(job["token"])
        raise


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="action", required=True)
    for name in ("status", "pause", "resume", "claim", "local"):
        subs.add_parser(name)
    subs.add_parser("receive").add_argument("token", nargs="?")
    subs.add_parser("fail").add_argument("token")
    mark = subs.add_parser("mark")
    mark.add_argument("key")
    mark.add_argument("destination", choices=("published", "rejected"))
    for name in ("desktop", "import"):
        p = subs.add_parser(name)
        p.add_argument("host")
        if name == "import":
            p.add_argument("folder", type=Path)
    args = parser.parse_args()
    cards = catalog()
    action = args.action
    if action in ("desktop", "import"):
        cmd = ["ssh", "-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
               "-oConnectTimeout=8", "-oServerAliveInterval=20", "-oServerAliveCountMax=3",
               "-oForwardAgent=no", "-oClearAllForwardings=yes"]
        if os.getenv("WAC_SOCKET"):
            cmd += ["-S", os.environ["WAC_SOCKET"]]
        cmd += ["--", args.host, REMOTE]
        if action == "desktop":
            return desktop(cmd, cards)
        items = sorted(args.folder.glob("WhatAmICraft-*.json"))
        if not items:
            parser.error("No encontré fichas para importar")
        for item in items:
            key = json.loads(item.read_bytes())["card"]["id"]
            if key not in cards or item != paths(args.folder, key)[0]:
                parser.error("Ficha desconocida: " + item.name)
            upload([*cmd, "receive"], args.folder, key)
        return
    queue = Inventory(DATA, cards)
    if action == "local":
        return local(queue)
    if action == "claim":
        print(json.dumps(queue.claim("desktop")))
        return
    if action == "fail":
        return queue.fail(args.token)
    if action == "receive":
        print(queue.receive(sys.stdin.buffer, args.token))
        return
    if action == "mark":
        queue.mark(args.key, args.destination)
    with queue.locked() as state:
        if action in ("pause", "resume"):
            state["paused"] = action == "pause"
        print(json.dumps(queue.status(state), indent=2))


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Ejecutá Python sin -O")
    os.umask(0o077)
    main()
