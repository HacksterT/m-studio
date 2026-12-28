"""Making the cast: in rounds, inside the limit, and never paying twice for what exists."""

import json
import re
import shutil

import httpx
import pytest

from fake_media import JPEG
from mstudio.approvals import hashes, refs_scope, write_approval
from mstudio.cli import main
from mstudio.refs import Gallery
from mstudio.spend import Budget

FREE_STANDING = ["MARA-front", "KITCHEN", "JOEL-40-front", "ENVELOPE", "PORCH"]
DEPENDENT = ["MARA-34", "MARA-full-coat", "JOEL-40-full", "YOUNG-MARA-front"]


@pytest.fixture
def studio(root, fake, capsys):
    """Run a refs command on the sample. Returns what it printed, or the error."""
    media = fake.media()

    def run(*args: str, fails: bool = False) -> str:
        code = main(["refs", args[0], "sample", *args[1:]], root, media)
        out, err = capsys.readouterr()
        assert code == (1 if fails else 0), out + err
        return err if fails else out

    return run


@pytest.fixture
def approve(root):
    def up_to(limit: float) -> None:
        scope = refs_scope("sample", root)
        write_approval(scope, limit, hashes(scope))

    return up_to


@pytest.fixture
def gallery(root) -> Gallery:
    return Gallery(root / "sample")


def made(gallery: Gallery) -> dict[str, int]:
    folder = gallery.refs / "takes"
    return {p.name: len(gallery.takes(p.name)) for p in folder.iterdir()} if folder.is_dir() else {}


def test_episode_1_in_order_fronts_picks_then_dependents(studio, approve, gallery, fake):
    approve(6)
    out = studio("make", "--episode", "1")
    assert made(gallery) == dict.fromkeys(FREE_STANDING, 4)
    assert "0 of 9 pictures chosen" in out
    assert "Waiting for MARA-front to be chosen: MARA-34, MARA-full-coat, YOUNG-MARA-front" in out
    assert "Waiting for JOEL-40-front to be chosen: JOEL-40-full" in out

    studio("pick", "MARA-front", "3")
    out = studio("make", "--episode", "1")
    assert "Waiting for MARA-front" not in out
    assert "Waiting for JOEL-40-front" in out
    studio("pick", "JOEL-40-front", "1")
    studio("make", "--episode", "1")
    assert made(gallery) == dict.fromkeys(FREE_STANDING + DEPENDENT, 4)
    assert len(fake.paid) == 9
    assert "MARA-full-dress" not in made(gallery)  # Episode 2's


def test_a_dependent_is_sent_with_the_chosen_front_and_cites_it(studio, approve, fake):
    approve(6)
    studio("make", "--episode", "1")
    studio("pick", "MARA-front", "3")
    fake.paid.clear()
    studio("make", "--episode", "1")
    bodies = [body for _, body in fake.paid]
    assert len(bodies) == 3
    assert {len(b["references"]) for b in bodies} == {1}
    assert bodies[0]["prompt"] == (
        "The person is the one in <IMAGE_0>. Same woman, three-quarter view facing left, same hair"
        " and sweater. Plain warm gray background. Vertical 9:16 frame. Photorealistic, soft"
        " natural light, shallow depth of field. No on-screen text."
    )
    assert fake.requests.count(("POST", "/api/imagine/upload")) == 1  # once a run, for all three


def test_a_free_standing_picture_cites_nothing(studio, approve, fake):
    approve(6)
    studio("make", "--episode", "1")
    body = fake.paid[0][1]
    assert body["references"] == []
    assert body["prompt"].startswith("Front-facing head-and-shoulders portrait")
    assert (body["n"], body["aspect_ratio"], body["resolution"], body["quality"]) == (
        4, "9:16", "2k", "medium",
    )  # fmt: skip


def test_nothing_is_made_or_uploaded_without_approval(studio, fake, gallery):
    assert "mstudio approve sample refs --budget" in studio("make", "--episode", "1", fails=True)
    assert fake.requests == []
    assert made(gallery) == {}


def test_it_stops_at_the_limit_and_carries_on_with_more(studio, approve, fake, gallery):
    approve(0.70)
    err = studio("make", "--episode", "1", fails=True)
    assert "would pass the limit" in err
    assert len(fake.paid) == 2
    approve(6)
    studio("make", "--episode", "1")
    assert made(gallery) == dict.fromkeys(FREE_STANDING, 4)
    assert len(fake.paid) == 5


def test_running_again_pays_for_nothing_that_is_here(studio, approve, fake):
    approve(6)
    studio("make", "--episode", "1")
    before = len(fake.paid)
    out = studio("make", "--episode", "1")
    assert len(fake.paid) == before
    assert "Ready to choose: MARA-front" in out


def test_a_stop_before_the_copy_is_finished_for_free(studio, approve, fake, gallery):
    approve(6)
    studio("make", "--episode", "1")
    before = len(fake.paid)
    take = gallery.takes("MARA-front")[1]
    take.picture.unlink()
    studio("make", "--episode", "1")
    assert gallery.takes("MARA-front")[1].picture == take.picture
    assert len(fake.paid) == before


def test_a_lost_answer_is_not_asked_for_again(studio, approve, fake, gallery):
    approve(6)
    fake.fail = httpx.ReadTimeout("slow")
    assert "may have been charged" in studio("make", "--episode", "1", fails=True)
    out = studio("make", "--episode", "1")
    assert "MARA-front was asked for and its answer was lost" in out
    assert "MARA-front" not in made(gallery)
    studio("make", "--again", "MARA-front")
    assert made(gallery)["MARA-front"] == 4
    assert "answer was lost" not in studio("make", "--episode", "1")


def test_again_makes_four_more_and_keeps_the_old(studio, approve, gallery):
    approve(6)
    studio("make", "--episode", "1")
    studio("pick", "MARA-front", "2")
    old = [t.picture.read_bytes() for t in gallery.takes("MARA-front")]
    chosen = gallery.chosen("MARA-front").read_bytes()
    studio("make", "--again", "MARA-front")
    takes = gallery.takes("MARA-front")
    assert [t.number for t in takes] == list(range(1, 9))
    assert [t.picture.read_bytes() for t in takes[:4]] == old
    assert gallery.chosen("MARA-front").read_bytes() == chosen


def test_again_needs_a_chosen_source_and_a_real_name(studio, approve, fake):
    approve(6)
    assert "made from MARA-front, which is not chosen" in studio(
        "make", "--again", "MARA-34", fails=True
    )
    assert "no picture called MARA-hat" in studio("make", "--again", "MARA-hat", fails=True)
    assert fake.paid == []


def test_pick_records_the_choice_and_copies_it(studio, approve, gallery):
    approve(6)
    studio("make", "--episode", "1")
    studio("pick", "MARA-front", "3")
    assert gallery.chosen("MARA-front").read_bytes() == (
        gallery.takes("MARA-front")[2].picture.read_bytes()
    )
    assert gallery.picks() == {
        "MARA-front": {"take": 3, "run_id": "run-1", "url": "/media/images/run-1/2.png"}
    }
    note = json.loads(gallery.takes("MARA-front")[2].note.read_text())
    assert note["run_id"] == "run-1"
    assert note["cost_usd"] == pytest.approx(0.08)
    assert note["prompt"].startswith("Front-facing")


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("MARA-front", "9"), "no take 9. It has: 1, 2, 3, 4"),
        (("MARA-34", "1"), "no take 1. It has: none yet"),
        (("MARA-hat", "1"), "no picture called MARA-hat"),
    ],
)
def test_a_wrong_pick_is_refused(studio, approve, args, message):
    approve(6)
    studio("make", "--episode", "1")
    assert message in studio("pick", *args, fails=True)


def test_changing_a_choice_says_what_was_made_from_the_old_one(studio, approve):
    approve(6)
    studio("make", "--episode", "1")
    studio("pick", "MARA-front", "1")
    studio("make", "--episode", "1")
    assert "earlier choice" not in studio("pick", "MARA-front", "1")
    assert "MARA-34, MARA-full-coat, YOUNG-MARA-front" in studio("pick", "MARA-front", "2")


def test_a_picture_put_there_by_hand_is_used_and_never_replaced(studio, approve, gallery, fake):
    approve(6)
    gallery.refs.mkdir(exist_ok=True)
    mine = gallery.refs / "MARA-front.png"
    mine.write_bytes(fake.picture + b"mine")
    studio("make", "--episode", "1")
    assert "MARA-front" not in made(gallery)
    assert "MARA-34" in made(gallery)
    studio("make", "--again", "MARA-front")
    assert "put there by hand" in studio("pick", "MARA-front", "1", fails=True)
    assert mine.read_bytes().endswith(b"mine")


def test_the_extension_follows_the_contents(studio, approve, gallery, fake):
    approve(6)
    studio("make", "--episode", "1")
    studio("pick", "MARA-front", "1")
    assert gallery.chosen("MARA-front").name == "MARA-front.png"
    fake.picture = JPEG  # though the service's url still ends in .png
    studio("make", "--again", "MARA-front")
    studio("pick", "MARA-front", "5")
    assert gallery.takes("MARA-front")[4].picture.name == "5.jpg"
    assert [p.name for p in gallery.refs.glob("MARA-front.*")] == ["MARA-front.jpg"]


def test_a_fresh_checkout_fetches_its_choices_back_for_free(studio, approve, gallery, fake):
    approve(6)
    studio("make", "--episode", "1")
    studio("pick", "MARA-front", "3")
    chosen = gallery.chosen("MARA-front").read_bytes()
    shutil.rmtree(gallery.refs)  # git keeps picks.json and not refs/
    fake.paid.clear()
    assert "MARA-front  fetched back, no charge" in studio("make", "--episode", "1")
    assert gallery.chosen("MARA-front").read_bytes() == chosen
    assert not any("head-and-shoulders" in body["prompt"] for _, body in fake.paid)
    studio("make", "--again", "MARA-front")
    assert [t.number for t in gallery.takes("MARA-front")] == [4, 5, 6, 7]  # 3 stays the choice's
    studio("pick", "MARA-front", "4")


def test_a_choice_that_is_gone_everywhere_is_not_remade_unasked(studio, approve, gallery, fake):
    approve(6)
    studio("make", "--episode", "1")
    studio("pick", "MARA-front", "3")
    fake.gone.add(gallery.picks()["MARA-front"]["url"])
    shutil.rmtree(gallery.refs)
    fake.paid.clear()
    err = studio("make", "--episode", "1", fails=True)
    assert "gone here and in media-services" in err
    assert "--again MARA-front" in err
    assert fake.paid == []


def test_takes_deleted_in_the_service_do_not_stop_the_rest(studio, approve, gallery, fake):
    approve(6)
    studio("make", "--episode", "1")
    for take in gallery.takes("MARA-front"):
        fake.gone.add(json.loads(take.note.read_text())["url"])
        take.picture.unlink()
    out = studio("make", "--episode", "1")
    assert "No take of MARA-front is left" in out
    assert "Ready to choose: KITCHEN" in out


def test_real_costs_reach_the_record(studio, approve, root):
    approve(6)
    studio("make", "--episode", "1")
    assert Budget(refs_scope("sample", root)).spent() == pytest.approx(5 * 0.32)


def test_the_sheet_shows_every_take_numbered_beside_its_prompt(studio, approve, gallery):
    approve(6)
    studio("make", "--episode", "1")
    studio("pick", "MARA-front", "3")
    page = gallery.refs / "sheet.html"
    assert studio("sheet").strip() == str(page)
    html = page.read_text("utf-8")
    images = re.findall(r'<img src="([^"]+)"', html)
    assert len(images) == 20
    assert all((gallery.refs / src).is_file() for src in images)
    assert "Front-facing head-and-shoulders portrait of a 35-year-old woman" in html
    assert html.count('class="chosen"') == 1
    assert "3, chosen" in html
    assert "MARA-34, MARA-full-coat" in html.split("No takes yet")[1]
    assert "<script" not in html
    assert "//" not in html


def test_status_counts_the_chosen_pictures(studio, approve, root, capsys, fake):
    approve(6)
    studio("make", "--episode", "1")
    studio("pick", "MARA-front", "3")
    studio("pick", "PORCH", "1")
    assert main(["status", "sample"], root, fake.media()) == 0
    out = capsys.readouterr().out
    assert "Episode 1   2 of 9" in out
    assert "Episode 2   2 of 7" in out
