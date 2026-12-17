"""Read-only sanity check for the delivered pilot or a newly rendered take."""
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

from whatamicraft.engine.script.timeline import FPS, LENGTH, SHORT_LENGTH


def verify(path, expected=None, *, cues=None):
    meta = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)
    ]))
    video, audio = meta["streams"]
    assert video["codec_name"] == "h264" and video["pix_fmt"] == "yuv420p"
    assert video["width"] in (540, 1080) and video["height"] * 9 == video["width"] * 16
    frames_count = int(video["nb_frames"])
    length = frames_count // FPS
    if expected is not None:
        assert length == expected and 9 <= length <= 30
    else:
        assert length in (LENGTH, SHORT_LENGTH) or 15 <= length <= 30
    assert video["avg_frame_rate"] == f"{FPS}/1" and frames_count == FPS * length
    assert audio["codec_name"] == "aac" and audio["channels"] == 2
    assert abs(float(audio["duration"]) - length) < 1 / FPS
    # Decode both tracks. Reject black/frozen passages and silent sections.
    def decode(track, args):
        return subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-threads", "1", "-filter_threads", "1", "-i", str(path),
                                        "-map", track, *args, "-"])
    pcm = np.frombuffer(decode("0:a", ["-ac", "2", "-ar", "48000", "-f", "f32le"]), "<f4")
    level = np.mean(pcm[:96000*length].reshape(-1, 96000)**2, axis=1)**.5
    assert np.min(level) > .001 and np.max(abs(pcm)) < 1
    data = decode("0:v", ["-vf", "scale=90:160,format=gray", "-f", "rawvideo"])
    frames = np.frombuffer(data, np.uint8).reshape(length, FPS, -1)
    dark_secs = [(s, round(float(v), 2)) for s, v in enumerate(frames.mean(axis=2).min(axis=1)) if v <= 4]
    assert not dark_secs, f"black/dark frames (min luma <= 4) at seconds: {dark_secs}"
    still_secs = [(s, round(float(v), 2)) for s, v in enumerate(frames.std(axis=1).mean(axis=1)) if v <= 1]
    assert not still_secs, f"low visual motion (std <= 1) at seconds: {still_secs}"
    if cues is not None:
        import whatamicraft.engine.quality.pacing_check as pc
        c_rep = pc.validate_cues(cues)
        a_rep = pc.validate_pcm_continuity(pcm.reshape(-1, 2), 48000, cues)
        assert c_rep.ok and a_rep.ok, c_rep.failures + a_rep.failures
    print(f"OK   {video['width']} × {video['height']}   {length}s   {frames_count} frames   AAC stereo")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
