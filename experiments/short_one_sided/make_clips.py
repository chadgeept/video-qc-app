"""Makes clips where a voice is on one side only, and the other side hisses.

    python make_clips.py VOICE HOW_MANY SEED FOLDER

VOICE is part of the name of a voice that Windows can speak with, such as David or Zira.
"""

import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WORDS = (
    "Our team spent three weeks filming this story around the school. We asked students "
    "what they wanted to change, and most of them had an answer ready. Some talked about "
    "lunch. Others talked about the late bus, which never seems to be on time. One teacher "
    "told us she has kept every thank you card since her first year. Nobody expected that. "
    "By the end we had nine hours of interviews, and only four minutes to use."
)
LENGTH = 24
HISSES = (-70, -60, -55, -50)  # dB, from a good microphone input to a poor one
LASTS = (3, 4, 6, 8, LENGTH)  # seconds


def speak(voice: str, file: Path) -> None:
    script = (
        "Add-Type -AssemblyName System.Speech;"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.SelectVoice(($s.GetInstalledVoices().VoiceInfo.Name -like '*{voice}*')[0]);"
        f"$s.SetOutputToWaveFile('{file}'); $s.Speak('{WORDS}'); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)


def make(voice: Path, folder: Path, number: int, seed: int) -> dict:
    chance = random.Random(seed * 1000 + number)
    lasts = LASTS[number % len(LASTS)]
    hiss = HISSES[number // len(LASTS) % len(HISSES)]
    start = 0 if lasts == LENGTH else round(chance.uniform(2, LENGTH - lasts - 2), 2)
    side = chance.choice(("left", "right"))
    speech = chance.choice((-20, -24, -28))  # dB, about how loud the voice is
    name = f"{number:02}.mp4"
    dead = f"volume=0:enable='between(t,{start},{start + lasts})'"
    order = "[voice][other]" if side == "left" else "[other][voice]"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-y",
         "-ss", f"{chance.uniform(0, 3):.2f}", "-i", str(voice),
         "-f", "lavfi", "-i",
         f"anoisesrc=r=48000:c=white:a=1:seed={number},volume={hiss + 5}dB",
         "-f", "lavfi", "-i", "testsrc2=s=160x90:r=30",
         "-filter_complex",
         f"[0]aresample=48000,loudnorm=I={speech}:TP=-2,aresample=48000,"
         "aformat=sample_fmts=fltp:channel_layouts=mono,asplit[voice][copy];"
         f"[copy]{dead}[cut];[cut][1]amix=normalize=0:duration=first[other];"
         f"{order}join=inputs=2:channel_layout=stereo[sound]", "-map", "2:v", "-map", "[sound]",
         "-c:v", "mpeg4",
         "-t", str(LENGTH), "-c:a", "aac", "-b:a", "160k", str(folder / name)], check=True)
    return {"clip": name, "side": side, "start": start, "end": start + lasts,
            "lasts": lasts, "hiss": hiss, "voice": speech}


def main() -> None:
    voice, count, seed, folder = sys.argv[1:]
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    speech = folder / "voice.wav"
    speak(voice, speech)
    with ThreadPoolExecutor(4) as pool:
        made = list(pool.map(lambda n: make(speech, folder, n, int(seed)), range(int(count))))
    (folder / "clips.json").write_text(json.dumps(made, indent=1))


if __name__ == "__main__":
    main()
