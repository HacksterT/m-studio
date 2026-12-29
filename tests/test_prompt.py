"""What the video model is sent for a shot, to the letter."""

import pytest

from mstudio.problem import ParseError
from mstudio.prompt import write_prompt
from mstudio.series import plan_episode, read_cast

STYLE = (
    "Vertical 9:16 frame. Photorealistic, soft natural light, shallow depth of field."
    " No on-screen text."
)
LIPS = "The lips match the spoken words exactly, with natural blinking and micro-expressions."
SCRIPT = "season-01/e01/script.md"


@pytest.fixture
def prompt(root):
    def of(shot: str):
        cast = read_cast("sample", root)
        shots = {p.shot.id: p.shot for p in plan_episode("sample/s01e01", root).shots}
        return write_prompt(shots[shot], cast.assets, cast.refs)

    return of


def test_two_people_with_two_voices(prompt):
    made = prompt("E01-S02")
    assert made.text == (
        "The woman from <IMAGE_0>, <IMAGE_1> and <IMAGE_2> is Mara and speaks with the voice from"
        " <AUDIO_0>. The man from <IMAGE_3> and <IMAGE_4> is Joel and speaks with the voice from"
        " <AUDIO_1>. The setting is the place in <IMAGE_5>.\n\n"
        'Medium two-shot. Joel comes in, still in his coat, and says: "You\'re up late." Mara turns'
        ' and says lightly: "Couldn\'t sleep."\n\n'
        f"Sound: rain, dialogue.\n\n{LIPS} {STYLE}"
    )
    assert made.pictures == (
        "MARA-front", "MARA-34", "MARA-full-coat", "JOEL-40-front", "JOEL-40-full", "KITCHEN",
    )  # fmt: skip
    assert made.speakers == ("MARA", "JOEL-40")
    assert made.lines == (("JOEL-40", "You're up late."), ("MARA", "Couldn't sleep."))


def test_no_person_and_its_note_left_out(prompt):
    made = prompt("E01-S05")
    assert made.text == (
        "The envelope is the one in <IMAGE_0>.\n\n"
        "Top-down close-up of a cream envelope and a sheet of paper on a wooden table, out of"
        f" focus.\n\nSound: soft room tone. No one speaks.\n\n{STYLE}"
    )
    assert made.notes == ("*(Overlay the note in the edit.)*",)
    assert made.speakers == ()


def test_a_flashback_whose_words_name_no_one(prompt):
    assert prompt("E01-S06").text == (
        "The woman in this shot is the one from <IMAGE_0>. The setting is the place in"
        " <IMAGE_1>.\n\n"
        "Flashback, night. A 20-year-old woman in a denim jacket walks off a porch into the rain"
        " and does not look back.\n\n"
        "Sound: rain, screen door, no dialogue. No one speaks.\n\n"
        f"{STYLE} Flashback treatment: slightly desaturated, gentle vignette."
    )


@pytest.mark.parametrize(
    ("written", "sent"),
    [
        ("opens the envelope *(note)* and unfolds", "opens the envelope and unfolds"),
        ("opens the envelope*(note)*and unfolds", "opens the envelope and unfolds"),
        ("opens the envelope *(a note)*, and unfolds", "opens the envelope, and unfolds"),
        ("opens the envelope *(one)* *(two (2))* and unfolds", "opens the envelope and unfolds"),
    ],
)
def test_a_note_in_the_middle_leaves_the_words_around_it(prompt, edit, written, sent):
    edit(SCRIPT, "opens the envelope and unfolds", written)
    assert (
        f"\n\nClose-up on Mara's hands as she {sent} a single blank sheet of paper.\n\n"
        in prompt("E01-S04").text
    )


def test_a_name_spoken_or_owning_does_not_speak(prompt, edit):
    edit(
        SCRIPT,
        'Joel comes in, still in his coat, and says: "You\'re up late." Mara turns',
        "Joel walks past Mara, takes Mara's cup and says: \"You're up, Mara.\" Pause."
        ' "Late." Mara turns',
    )
    assert prompt("E01-S02").lines == (
        ("JOEL-40", "You're up, Mara."),
        ("JOEL-40", "Late."),
        ("MARA", "Couldn't sleep."),
    )


def test_an_owner_named_first_is_not_the_speaker(prompt, edit):
    edit(SCRIPT, "Mara turns and says lightly", "Mara's hands stop as Joel says")
    assert prompt("E01-S02").lines[1] == ("JOEL-40", "Couldn't sleep.")


@pytest.mark.parametrize(
    ("shot", "old", "new", "message"),
    [
        ("E01-S04", "a single blank", "a *single* blank", "line 31: E01-S04 has an asterisk left"),
        ("E01-S02", "Joel comes in, still in his coat, and", "He", "does not say who says"),
        ("E01-S03", "She says quietly", "Joel says quietly", "Joel is not in its Refs"),
        ("E01-S03", '"He kept it."', '"He kept it.', "without its partner"),
        ("E01-S03", 'She says quietly: "He kept it."', "She waits.", "no quoted words"),
        ("E01-S03", "KITCHEN · Audio: dialogue", "KITCHEN · Audio: rain", "does not say dialogue"),
        ("E01-S03", "**E01-S03** · 4s", "**E01-S03** · 4.5s", "whole seconds"),
    ],
)
def test_what_cannot_be_sent_says_why(prompt, edit, shot, old, new, message):
    edit(SCRIPT, old, new)
    with pytest.raises(ParseError, match=message):
        prompt(shot)


def test_a_flashback_needs_its_block(prompt, edit):
    edit("assets.md", "> Flashback treatment: slightly desaturated, gentle vignette.\n", "")
    with pytest.raises(ParseError, match="no flashback block"):
        prompt("E01-S06")
