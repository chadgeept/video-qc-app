"""Tests for reading and showing a video's specs.

Each test makes a tiny clip with FFmpeg, so no client footage is needed.
"""

import subprocess
from fractions import Fraction

import pytest

from video_qc.cli import main
from video_qc.display import format_duration
from video_qc.media.ffmpeg import MediaError
from video_qc.media.probe import _frame_rate, read_media_info


def ffmpeg(*arguments):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, arguments)], check=True)


def make_clip(path, size="320x180", rate="24000/1001", audio=True):
    sound = ["-f", "lavfi", "-i", "sine=r=48000:d=1"] if audio else []
    sound_out = ["-c:a", "pcm_s24le", "-ac", "2"] if audio else []
    ffmpeg("-f", "lavfi", "-i", f"testsrc2=s={size}:r={rate}:d=1",
           *sound, "-c:v", "prores_ks", "-profile:v", "3", *sound_out, path)
    return path


def test_reads_specs(tmp_path):
    info = read_media_info(make_clip(tmp_path / "clip.mov"))
    assert (info.width, info.height) == (320, 180)
    assert info.frame_rate == Fraction(24000, 1001)
    assert not info.may_be_variable
    assert info.duration == pytest.approx(1, abs=0.05)
    assert info.video_codec == "prores"
    assert info.audio[0].channels == 2
    assert info.audio[0].sample_rate == 48000


@pytest.mark.parametrize("rate", ["24", "25", "30000/1001", "30", "60000/1001"])
def test_similar_frame_rates_are_told_apart(tmp_path, rate):
    info = read_media_info(make_clip(tmp_path / "clip.mov", rate=rate, audio=False))
    assert info.frame_rate == Fraction(rate)


def test_variable_frame_rate_is_flagged(tmp_path):
    # FFmpeg evens out the timing when it writes MP4 directly, but keeps
    # uneven timing in MKV. So make an MKV, then copy it into an MP4.
    uneven = tmp_path / "uneven.mkv"
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=2",
           "-vf", "select='lt(n,30)+not(mod(n,3))'", "-c:v", "mpeg4", uneven)
    clip = tmp_path / "variable.mp4"
    ffmpeg("-i", uneven, "-c", "copy", clip)
    assert read_media_info(clip).may_be_variable


def test_interlaced_field_rate_is_not_mistaken_for_frame_rate():
    stream = {"avg_frame_rate": "30000/1001", "r_frame_rate": "60000/1001",
              "field_order": "tt"}
    assert _frame_rate(stream) == (Fraction(30000, 1001), False)


def test_video_without_audio(tmp_path, capsys):
    clip = make_clip(tmp_path / "silent.mov", audio=False)
    assert main([str(clip)]) == 0
    assert "none" in capsys.readouterr().out


def test_output_is_readable(tmp_path, capsys):
    clip = make_clip(tmp_path / "Client film é (final).mov")
    assert main([str(clip)]) == 0
    output = capsys.readouterr().out
    assert "Client film é (final).mov" in output
    assert "320 x 180" in output
    assert "23.976 fps" in output
    assert "ProRes HQ" in output
    assert "PCM 24-bit, stereo, 48 kHz" in output


def test_missing_file(tmp_path, capsys):
    assert main([str(tmp_path / "nope.mov")]) == 2
    assert "could not be found" in capsys.readouterr().err


def test_folder_instead_of_file(tmp_path):
    with pytest.raises(MediaError, match="folder"):
        read_media_info(tmp_path)


def test_damaged_file(tmp_path):
    whole = make_clip(tmp_path / "whole.mov").read_bytes()
    damaged = tmp_path / "damaged.mov"
    damaged.write_bytes(whole[:200])
    with pytest.raises(MediaError, match="damaged"):
        read_media_info(damaged)


def test_audio_only_file(tmp_path):
    clip = tmp_path / "music.wav"
    ffmpeg("-f", "lavfi", "-i", "sine=d=1", clip)
    with pytest.raises(MediaError, match="audio but no video"):
        read_media_info(clip)


def test_ffmpeg_not_installed(tmp_path, monkeypatch):
    clip = make_clip(tmp_path / "clip.mov")
    monkeypatch.setenv("PATH", "")
    with pytest.raises(MediaError, match="FFmpeg was not found"):
        read_media_info(clip)


def test_duration_format():
    assert format_duration(3725.04) == "01:02:05.0"
    assert format_duration(59.96) == "00:01:00.0"
