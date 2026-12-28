"""Joining the cut, with real FFmpeg on clips it makes itself: coloured frames and pure tones."""

import hashlib
import json
import math
import shutil
from array import array
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import SAMPLE
from mstudio import cut as cutting
from mstudio.cli import main
from mstudio.ffmpeg import binary, probe, run
from mstudio.problem import StudioError
from mstudio.timeline import read_timeline

try:
    binary("ffmpeg"), binary("ffprobe")
except StudioError:
    pytest.skip("needs FFmpeg", allow_module_level=True)

ONE = "sample/s01e01"
CLIP, THEME, VOICE, STING, BEEP = 200, 440, 1000, 2000, 3000  # the tone each sound is, in Hz
LENGTHS = {"S01": 1.5, "S02": 1.5, "S03": 1, "S04": 1, "S05": 3, "S06": 2}
FLASH = 1.0  # when S06 turns white and beeps


def tone(hz: int, seconds: float, volume: float = 0.2) -> tuple[str, ...]:
    # aevalsrc, since the sine source is quieter than it says
    return "-f", "lavfi", "-i", f"aevalsrc={volume}*sin(2*PI*{hz}*t):d={seconds}:s=48000"


def make_clips(takes: Path) -> None:
    """The shapes real clips come in: two sizes, three sound rates, a cover picture, no sound."""

    def clip(shot: str, size: str, rate: int | None, fps: int = 24, look: str = "null") -> Path:
        path = takes / f"E01-{shot}" / "1.mp4"
        path.parent.mkdir(parents=True)
        seconds = LENGTHS[shot]
        sound = (*tone(CLIP, seconds), "-ar", str(rate), "-ac", "2", "-c:a", "aac") if rate else ()
        run(
            *("-f", "lavfi", "-i", f"color=0x305070:s={size}:r={fps}:d={seconds},{look}"),
            *sound,
            *("-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", path),
        )
        return path

    covered = clip("S01", "480x848", 48000)
    plain = covered.with_name("plain.mp4")
    covered.rename(plain)
    cover = plain.with_name("cover.jpg")
    run("-f", "lavfi", "-i", "color=red:s=480x848", "-frames:v", "1", cover)
    run(
        *("-i", plain, "-i", cover, "-map", "0", "-map", "1", "-c", "copy"),
        *("-disposition:v:1", "attached_pic", covered),
    )
    cover.unlink()
    plain.unlink()
    clip("S02", "864x496", 32000)
    clip("S03", "480x848", None)
    clip("S04", "854x480", 44100, fps=30)
    clip("S05", "720x1280", 48000)
    # Mostly black, then white with a beep at the same moment.
    flash = f"drawbox=c=black:t=fill,drawbox=c=white:t=fill:enable='gte(t,{FLASH})'"
    last = clip("S06", "480x848", None, look=flash)
    silent = last.with_name("silent.mp4")
    last.rename(silent)
    beep = f"aevalsrc=0.5*sin(2*PI*{BEEP}*t)*gte(t\\,{FLASH}):d=2:s=48000"
    run("-i", silent, "-f", "lavfi", "-i", beep, "-c:v", "copy", "-c:a", "aac", last)
    silent.unlink()


@pytest.fixture(scope="module")
def studio(tmp_path_factory):
    """The sample with every clip, voice and piece of music it needs, and its cut made once."""
    root = tmp_path_factory.mktemp("cut") / "series"
    shutil.copytree(SAMPLE, root / "sample")
    folder = root / "sample" / "season-01" / "e01"
    make_clips(folder / "takes")
    (folder / "vo").mkdir()
    run(*tone(VOICE, 0.8), "-ac", "1", "-ar", "24000", folder / "vo" / "E01-S05.wav")
    run(*tone(THEME, 20), root / "sample" / "audio" / "theme.mp3")
    run(*tone(STING, 6), root / "sample" / "audio" / "sting.wav")
    path = folder / "timeline.json"
    data = json.loads(path.read_text())
    for shot in data["shots"]:
        shot["take"] = 1
    data["shots"][4]["vo"][0]["at"] = 0.5
    data["sting"]["at"] = 1.5
    data["shots"][4]["overlays"], data["cards"] = [], []  # test_lettering.py has the words
    path.write_text(json.dumps(data))

    with pytest.MonkeyPatch.context() as m:
        m.setattr(cutting, "PRESET", "ultrafast")
        before = contents(root)
        assert main(["cut", ONE], root) == 0
        yield root, before


@pytest.fixture(scope="module")
def finished(studio) -> Path:
    return studio[0] / "sample/season-01/e01/out/cut.mp4"


@pytest.fixture(scope="module")
def heard(finished) -> array:
    return samples(finished)


@pytest.fixture
def folder(studio, tmp_path) -> Path:
    """The episode again, to be changed freely."""
    shutil.copytree(studio[0], tmp_path / "series")
    return tmp_path / "series/sample/season-01/e01"


@pytest.fixture
def lay_out(folder):
    def run_() -> cutting.Layout:
        return cutting.lay_out(
            read_timeline(folder / "timeline.json"), folder, folder.parent.parent / "audio"
        )

    return run_


def change(folder: Path, how) -> None:
    data = json.loads((folder / "timeline.json").read_text())
    how(data)
    (folder / "timeline.json").write_text(json.dumps(data))


def contents(root: Path) -> dict[str, str]:
    files = (p for p in root.rglob("*") if p.is_file() and "out" not in p.parts)
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def samples(path: Path) -> array:
    """The left channel. Folding two into one would make them louder."""
    raw = path.with_name("heard.raw")
    run("-i", path, "-map", "0:a:0", "-af", "pan=mono|c0=c0", "-ar", "48000", "-f", "f32le", raw)
    return array("f", raw.read_bytes())


def level(sound: array, hz: int, start: float, seconds: float = 0.1) -> float:
    """How loud one tone is there, in dB."""
    part = sound[round(start * 48000) : round((start + seconds) * 48000)]
    turn = 2 * math.pi * hz / 48000
    a = sum(x * math.cos(turn * i) for i, x in enumerate(part))
    b = sum(x * math.sin(turn * i) for i, x in enumerate(part))
    return 20 * math.log10(2 * math.hypot(a, b) / len(part) + 1e-9)


def starts() -> dict[str, float]:
    at, found = 0.0, {}
    for shot, seconds in LENGTHS.items():
        found[shot] = at
        at += seconds
    return found


def test_the_finished_file(finished):
    info = probe(finished)
    assert (info.video["width"], info.video["height"]) == (1080, 1920)
    assert (info.video["r_frame_rate"], info.video["codec_name"]) == ("24/1", "h264")
    assert int(info.video["nb_frames"]) == round(sum(LENGTHS.values()) * 24)
    assert (info.audio["codec_name"], info.audio["sample_rate"]) == ("aac", "48000")
    assert info.audio["channels"] == 2
    assert float(info.audio["duration"]) == pytest.approx(10, abs=0.05)


def test_nothing_it_reads_is_changed(studio):
    root, before = studio
    assert contents(root) == before


def test_picture_and_sound_are_in_step_at_the_last_shot(finished, heard):
    flash = starts()["S06"] + FLASH
    raw = finished.with_name("seen.raw")
    run("-i", finished, "-vf", "scale=1:1,format=gray", "-f", "rawvideo", raw)
    seen = raw.read_bytes()
    white = next(i for i in range(round(starts()["S06"] * 24), len(seen)) if seen[i] > 128) / 24
    beep = next(t for t in range(8000, 10000, 5) if level(heard, BEEP, t / 1000, 0.01) > -30) / 1000
    assert white == pytest.approx(flash, abs=0.001)
    assert beep == pytest.approx(flash, abs=0.02)


def test_voiceover_lowers_the_clip_and_the_music(heard):
    at = starts()["S05"]
    speaking, after = at + 0.8, at + 1.7
    assert level(heard, VOICE, speaking) > level(heard, VOICE, after) + 40
    for hz in (CLIP, THEME):
        assert level(heard, hz, after) - level(heard, hz, speaking) == pytest.approx(9, abs=1)


def test_music_and_sting_play_where_the_timeline_says(heard):
    at = starts()
    assert level(heard, THEME, at["S03"] + 0.5) < -60
    assert level(heard, THEME, at["S05"] + 2.5) > -45
    assert level(heard, STING, at["S06"] + 1.2) < -60
    assert level(heard, STING, at["S06"] + 1.7) > -40


def test_no_click_at_a_cut(heard):
    """A click is a jump between one sample and the next that no tone here could make."""

    def jump(at: float) -> float:
        i = round(at * 48000)
        return max(abs(heard[n + 1] - heard[n]) for n in range(i - 480, i + 480))

    usual = jump(starts()["S01"] + 0.75)
    for shot in ("S02", "S03", "S04", "S05"):
        assert jump(starts()[shot]) <= usual * 1.1


def test_loudness_and_peaks(finished):
    said = run("-i", finished, "-af", "loudnorm=print_format=json", "-f", "null", "-")
    found = json.loads(said[said.rindex("{") : said.rindex("}") + 1])
    assert float(found["input_i"]) == pytest.approx(-14, abs=1)
    assert float(found["input_tp"]) < 0


def test_loud_moments_are_held_down_when_a_quiet_mix_is_raised(tmp_path):
    mixed, made = tmp_path / "mix.wav", tmp_path / "made.wav"
    bursts = "sin(2*PI*300*t)*if(lt(mod(t\\,1)\\,0.003)\\,0.9\\,0.03)"
    run("-f", "lavfi", "-i", f"aevalsrc={bursts}:d=6:s=48000:c=mono", "-ac", "2",
        "-c:a", "pcm_f32le", mixed)  # fmt: skip
    cutting._master(mixed, SimpleNamespace(frames=6 * 24), made)
    assert max(abs(x) for x in samples(made)) <= 10 ** (cutting.PEAK_DB / 20) * 1.02
    assert len(samples(made)) == 6 * 48000


def test_a_silent_episode_is_left_silent(folder, capsys):
    for shot in LENGTHS:
        take = folder / "takes" / f"E01-{shot}" / "1.mp4"
        shutil.copy(folder / "takes/E01-S03/1.mp4", take) if shot != "S03" else None

    def bare(data):
        data |= {"music": [], "sting": None}
        data["shots"] = [{"id": "E01-S01", "take": 1}, {"id": "E01-S02", "take": 1}]

    change(folder, bare)
    assert main(["cut", ONE], folder.parents[2]) == 0
    assert "2 shots, 2.0 seconds, silent" in capsys.readouterr().out


def test_cutting_again_converts_only_what_changed(folder, monkeypatch):
    converted = []
    real = cutting.run

    def spy(*args, **kwargs):
        converted.extend(a for a in args if str(a).endswith(".part.mkv"))
        return real(*args, **kwargs)

    monkeypatch.setattr(cutting, "run", spy)
    main(["cut", ONE], folder.parents[2])
    assert converted == []

    def trim(data):
        data["shots"][1] |= {"start": 0.5}
        data["shots"].insert(0, data["shots"].pop(2))

    change(folder, trim)
    assert main(["cut", ONE], folder.parents[2]) == 0
    assert len(converted) == 1
    assert len(list((folder / "out/cache").iterdir())) == 6
    assert probe(folder / "out/cut.mp4").seconds == pytest.approx(9.5, abs=0.01)


def test_moving_a_shot_moves_everything_on_it(folder, lay_out):
    before = lay_out()
    change(folder, lambda d: d["shots"].insert(0, d["shots"].pop(4)))  # S05 first
    change(folder, lambda d: d.update(music=[]))
    after = lay_out()
    assert before.voices[0].at == starts()["S05"] + 0.5
    assert after.voices[0].at == 0.5
    assert after.sting.at == before.sting.at
    assert after.seconds == before.seconds


def test_a_trim_moves_what_follows(folder, lay_out):
    change(folder, lambda d: d["shots"][0].update(start=0.25, end=1.25))
    layout = lay_out()
    assert layout.pieces[0].seconds == 1
    assert layout.voices[0].at == starts()["S05"]  # half a second in, and half a second earlier


def test_everything_missing_is_named_before_ffmpeg_starts(folder, monkeypatch, capsys):
    monkeypatch.setattr(cutting, "run", lambda *a: pytest.fail("FFmpeg was started"))
    (folder / "takes/E01-S02/1.mp4").unlink()
    (folder / "vo/E01-S05.wav").unlink()
    (folder.parent.parent / "audio/theme.mp3").unlink()
    change(folder, lambda d: d["shots"][0].update(take=None))
    assert main(["cut", ONE], folder.parents[2]) == 1
    said = capsys.readouterr().err
    for missing in ("E01-S01: no take is chosen", "E01-S02/1.mp4", "vo/E01-S05", "audio/theme"):
        assert missing in said


@pytest.mark.parametrize(
    ("how", "message"),
    [
        (lambda d: d["shots"][4]["vo"][0].update(at=2.7), "runs 0.5 seconds past the end of its"),
        (lambda d: d["shots"][0].update(end=9), "trimmed from 0 to 9, and take 1 is 1.50"),
        (lambda d: d["shots"][0].update(start=5), "trimmed from 5"),
        (lambda d: d["music"][0].update(start=16), "theme.mp3 ends 2.0 seconds before E01-S06"),
        (lambda d: d["music"][0].update(at=1.5), "after its end"),
        (lambda d: d["sting"].update(at=3), "sting: starts 3 seconds into E01-S06"),
        (lambda d: d["shots"][0].update(overlays=[{"text": "x", "at": 2}]), "shows from 2 seconds"),
        (
            lambda d: d["shots"][0].update(overlays=[{"text": "x", "at": 1, "seconds": 2}]),
            "from 1 seconds to 3, and the shot is 1.5",
        ),
    ],
)
def test_what_does_not_fit_is_refused(folder, lay_out, how, message):
    change(folder, how)
    with pytest.raises(StudioError, match=message):
        lay_out()


def test_a_bad_result_does_not_replace_a_good_one(folder, monkeypatch, capsys):
    good = (folder / "out/cut.mp4").read_bytes()
    with pytest.raises(StudioError, match="its picture is 10.00 seconds, not 12.00"):
        cutting.check_result(probe(folder / "out/cut.mp4"), 12)

    def refuse(*_):
        raise StudioError("came out wrong")

    monkeypatch.setattr(cutting, "check_result", refuse)
    assert main(["cut", ONE], folder.parents[2]) == 1
    assert (folder / "out/cut.mp4").read_bytes() == good
    assert {p.name for p in (folder / "out").iterdir()} >= {"cache", "cut.mp4"}
    assert not list((folder / "out").glob("making-*"))


def test_a_take_that_is_no_longer_the_chosen_one_is_mentioned(folder, capsys):
    (folder / "picks.json").write_text('{"E01-S01": {"take": 2}}')
    assert main(["cut", ONE], folder.parents[2]) == 0
    assert "E01-S01 is cut with take 1, and take 2 is chosen" in capsys.readouterr().out
