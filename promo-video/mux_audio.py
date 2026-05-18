from __future__ import annotations

import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "promo-video" / "output"


def ffmpeg_path() -> str:
    names = [
        ROOT / "node_modules" / "ffmpeg-static" / "ffmpeg.exe",
        ROOT / "node_modules" / "ffmpeg-static" / "ffmpeg",
    ]
    for name in names:
        if name.exists():
            return str(name)
    return "ffmpeg"


def mux() -> None:
    video = OUT_DIR / "profit-tracker-financial-pulse.mp4"
    preferred_audio = OUT_DIR / "lauren-duski-allabout.mp3"
    fallback_audio = OUT_DIR / "financial-pulse-soundtrack.wav"
    audio = preferred_audio if preferred_audio.exists() else fallback_audio
    temp = OUT_DIR / "profit-tracker-financial-pulse.with-audio.mp4"

    if not video.exists():
        raise FileNotFoundError(video)
    if not audio.exists():
        raise FileNotFoundError(audio)

    subprocess.run(
        [
            ffmpeg_path(),
            "-y",
            "-i",
            str(video),
            "-i",
            str(audio),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(temp),
        ],
        check=True,
    )
    temp.replace(video)
    print(video)


if __name__ == "__main__":
    mux()
