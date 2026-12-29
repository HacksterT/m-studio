import pytest

from mstudio.problem import ParseError
from mstudio.script import parse_episode, without_tags

SHOT = "**E01-S01** · 7s · Refs: MARA · Audio: {audio}\nMara stands at the window."


def script(body: str) -> str:
    return f"# Episode 1: X\n\n{body}"


def problems(text: str) -> list[tuple[int, str]]:
    with pytest.raises(ParseError) as e:
        parse_episode(text)
    return [(p.line, p.message) for p in e.value.problems]


def test_a_malformed_shot_line_is_rejected_not_skipped():
    [(line, message)] = problems(script("**E01-S01** · 7s · Refs MARA · Audio: wind\nprompt"))
    assert line == 3
    assert "does not parse" in message


def test_the_first_line_names_the_episode():
    [(line, message)] = problems("Episode 1")
    assert line == 1
    assert "starts with" in message


def test_a_split_shot_keeps_its_letter():
    text = "# Episode 4: X\n\n**E04-S05b** · 8s · Refs: JOEL · Audio: dialogue\nJoel speaks."
    [shot] = parse_episode(text).shots
    assert (shot.id, shot.number, shot.split, shot.refs) == ("E04-S05b", 5, "b", ("JOEL",))


def test_every_problem_is_reported_at_once():
    text = script("## Shots\n\n**E01-S01** · 7 · bad\n\n**EO1-S02** · 7s · bad")
    assert [line for line, _ in problems(text)] == [5, 7]


def test_a_prompt_cut_in_two_by_a_blank_line_is_an_error():
    text = script(f"## Shots\n\n{SHOT.format(audio='wind')}\n\nShe turns around.")
    [(line, message)] = problems(text)
    assert line == 8
    assert "belongs to no shot" in message


def test_shots_with_no_blank_line_between_keep_their_own_prompts():
    second = SHOT.format(audio="wind").replace("S01", "S02")
    shots = parse_episode(script(f"## Shots\n\n{SHOT.format(audio='wind')}\n{second}")).shots
    assert [s.prompt for s in shots] == ["Mara stands at the window."] * 2


def test_a_misspelled_section_is_an_error():
    [(line, message)] = problems(script('## V0\n\n- S01: "Hello."'))
    assert line == 3
    assert "unknown section" in message


@pytest.mark.parametrize(
    ("audio", "expected"),
    [
        ("dialogue", True),
        ("rain, dialogue, then sting", True),
        ("Dialogue", True),
        ("rain, no dialogue", False),
        ("rain", False),
    ],
)
def test_dialogue_comes_from_the_audio_line(audio, expected):
    [shot] = parse_episode(script(SHOT.format(audio=audio))).shots
    assert shot.has_dialogue is expected


def test_voiceover_that_does_not_parse_is_an_error():
    [(line, message)] = problems(script("## VO\n\n- S05: I should have mailed it."))
    assert line == 5
    assert "voiceover" in message


@pytest.mark.parametrize(
    ("item", "shot", "style", "text"),
    [
        ("- S05: *Shut the gate.*", "E01-S05", None, "Shut the gate."),
        ("- S05b, blue, small: *A: b, c*", "E01-S05b", "blue, small", "A: b, c"),
    ],
)
def test_simple_overlays_are_read(item, shot, style, text):
    [overlay] = parse_episode(script(f"## Overlays\n\n{item}")).overlays
    assert (overlay.shot, overlay.style, overlay.text) == (shot, style, text)
    assert not overlay.needs_person


@pytest.mark.parametrize(
    ("item", "shot"),
    [
        ("- S02: a shop sign: *Open (late)*", "E01-S02"),
        ("- S02: *Mill Road* then *Harbor*", "E01-S02"),
        ("- S02: *Shut the gate.* (in chalk)", "E01-S02"),
        ("- S02, left and right:\n  - *One.*\n  - *Two.*", "E01-S02"),
        ("- S02: *A note that wraps\n  onto a second line.*", "E01-S02"),
        ("- the last shot: *Shut the gate.*", None),
        ("Put the note on the last shot.", None),
    ],
)
def test_other_overlays_are_kept_whole_for_a_person(item, shot):
    overlays = parse_episode(script(f"## Overlays\n\n{item}\n- S03: *Simple.*")).overlays
    if item.startswith("Put"):  # loose text takes no list item with it
        assert len(overlays) == 2
    assert overlays[0].needs_person
    assert overlays[0].shot == shot
    assert overlays[0].source == item.removeprefix("- ")
    assert overlays[1].text == "Simple."


def test_a_verse_card_needs_its_reference():
    [(line, message)] = problems(script("## Verse card\n\n> Be still, and know that I am God."))
    assert line == 5
    assert "reference" in message


@pytest.mark.parametrize(
    ("written", "heard"),
    [
        ("No tags [2] here (or so).", "No tags [2] here (or so)."),
        ("[sigh] I should have [long-pause] mailed it.", "I should have mailed it."),
        (
            "I <soft>should <slow>have</slow></soft>, [pause]mailed it [breath].",
            "I should have, mailed it.",
        ),
        ("Come now.[pause]Sit.", "Come now. Sit."),
        ("[sigh]", ""),
    ],
)
def test_what_directs_a_voice_is_not_what_is_heard(written, heard):
    assert without_tags(written) == heard
