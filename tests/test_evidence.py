from copy import deepcopy
import shutil

import pytest

from studio.evidence import build, changes, export, link_cards, markdown
from studio.project import Episode, digest, read, write
from studio.renderer import recipe
from studio.titles import Cue


@pytest.fixture(scope="module")
def base():
    return build(Episode("habakkuk"))


def test_all_cards_and_links(base):
    assert (len(base["lines"]), len(base["cards"]), len(base["shots"])) == (13, 33, 15)
    review = base["review"]
    assert set(base["cards"]) == {n for entry in review.values() for n in entry["cards"]}
    assert set(base["shots"]) == {s for entry in review.values() for s in entry["shots"]}
    assert review["stacey"] == dict(
        claims=["expense", "comparison"],
        lines=["bill", "decision"],
        cards=["26", "29"],
        shots=["cost", "flight"],
    )
    assert review["divers"]["shots"] == ["lake_end", "wreck"]
    assert review["nrc"] == dict(
        claims=["expense", "cheap"], lines=["decision"], cards=["29"], shots=["cost", "flight"]
    )
    assert "expense" in base["shots"]["cost"]["picture"]["claims"]
    assert base["cards"]["5"]["shots"] == ["convoy", "gap"]
    assert base["cards"]["20"]["shots"] == ["lake"]
    assert base["cards"]["21"]["shots"] == ["lake"]
    assert base["cards"]["22"]["shots"] == ["lake", "pipes"]
    assert base["cards"]["23"]["shots"] == ["pipes"]
    assert base["cards"]["24"]["shots"] == ["pipes"]
    assert base["cards"]["25"]["shots"] == ["summer"]
    assert base["cards"]["8"]["text"].splitlines() == ["The ships sailed on", "without air cover."]
    assert base["cards"]["31"]["text"].splitlines() == ["Decades later,", "divers found"]
    assert base["cards"]["31"]["shots"] == ["wreck"]
    assert "economy" in review["perutz"]["claims"]
    assert "summer" in review["mcevoy"]["claims"]


def test_split_card_can_cross_lines_or_repeat_words():
    lines = [dict(id="a", text="At 2,000 feet"), dict(id="b", text="Feet of ice")]
    cues = [Cue(0, 10, "At"), Cue(10, 50, "2000 feet. Feet"), Cue(50, 80, "of ice")]
    assert link_cards(lines, cues) == dict(a=[1, 2], b=[2, 3])


@pytest.mark.parametrize(
    "bad", ["The ships sail", "The ships sail on.", "Theships sailed", "The ships sailed on."]
)
def test_no_best_guess(bad):
    with pytest.raises(ValueError, match="mismatch"):
        link_cards([dict(id="a", text="The ships sailed")], [Cue(0, 30, bad)])


def test_edition_change_and_reading_copy(base):
    wide = build(Episode("habakkuk", "wide"))
    delta = changes(base, wide)
    assert delta["perutz"]["before"]["shots"][:2] == ["threshold", "island"]
    assert delta["perutz"]["after"]["shots"][:2] == ["establish", "flyover"]
    assert set(delta) == {"perutz", "museum"}
    page = markdown(base, "stacey")
    assert "steel ship" in page and "Cards 26" in page and "### ref-stacey" in page
    assert "Britain once planned" not in page
    assert all(f"### ref-{k}" in page for k in ("mcevoy", "stacey"))
    assert "Cards 29" in markdown(base, "nrc")
    with pytest.raises(ValueError, match="Unknown source"):
        markdown(base, "missing")


def test_changed_reference_and_deleted_source(base):
    later = deepcopy(base)
    later["references"]["stacey"]["locator"] += " Rechecked"
    assert list(changes(base, later)) == ["stacey"]
    assert changes(base, later)["stacey"]["changed"] == ["reference"]
    assert changes(base, base) == {}
    later["references"].pop("nrc")
    later["review"].pop("nrc")
    assert changes(base, later)["nrc"]["changed"] == ["removed"]
    assert changes(later, base)["nrc"]["changed"] == ["added"]


def test_bad_prior(base):
    with pytest.raises(ValueError, match="prior"):
        changes({}, base)
    other = deepcopy(base)
    other["review"]["stacey"]["cards"] = ["000"]
    with pytest.raises(ValueError, match="prior cards"):
        changes(other, base)


def test_locator_drift_leaves_scene_recipe_untouched(tmp_path, base):
    ep = Episode("habakkuk", build_root=tmp_path)
    shot = ep.select("cost")[0]
    before = recipe(ep, shot, 100)
    folder = tmp_path / "paper"
    files = ("episode.json", "source/claims.json", "edit/captions.json")
    for f in files:
        (folder / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ep.home / f, folder / f)
    real_home, ep.home = ep.home, folder
    prior = tmp_path / "baseline.json"
    write(prior, base)
    claims = read(folder / files[1])
    claims["references"]["stacey"]["locator"] += " New paragraph."
    write(folder / files[1], claims)
    with pytest.raises(ValueError, match="changed"):
        build(ep)
    ep.sources = claims
    path, book = export(ep, "stacey", prior)
    assert list(read(path.with_suffix(".changes.json"))) == ["stacey"]
    assert read(path)["inputs"][files[1]] == digest(folder / files[1])
    assert "New paragraph." in book.read_text()
    with pytest.raises(ValueError, match="copy"):
        export(ep, against=path)
    ep.home = real_home
    assert recipe(ep, shot, 100) == before


def test_a_silent_picture_needs_no_adjacent_spoken_claim(tmp_path, base):
    episode = Episode("habakkuk", build_root=tmp_path)
    assert all("picture" in shot for shot in base["shots"].values())
    old = episode.home
    episode.home = tmp_path / "paper"
    for rel in ("episode.json", "edit/captions.json", "source/claims.json"):
        (episode.home / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(old / rel, episode.home / rel)
    file = episode.home / "source/claims.json"
    notes = episode.sources["pictures"]
    # Isolate the historical background-only and picture-only cases in this fixture.
    episode.sources["claims"]["expense"]["sources"].remove("nrc")
    write(file, episode.sources)
    prior = build(episode)
    assert "Background reading only" in markdown(prior, "nrc")
    notes["cost"]["claims"].append("cheap")
    write(file, episode.sources)
    data = build(episode)
    info = data["review"]["nrc"]
    assert info["shots"] == ["cost"] and not info["lines"] and not info["cards"]
    page = markdown(data, "nrc")
    assert "Picture reference only." in page and "original props" in page
    assert "shots" in changes(prior, data)["nrc"]["changed"]
    assert "fps" in changes(data, dict(data, fps=30))["nrc"]["changed"]
    notes["typo"] = notes["cost"]
    write(file, episode.sources)
    with pytest.raises(ValueError, match="Unknown shot"):
        build(episode)
    del notes["typo"]
    notes["cost"]["claims"] = ["missing"]
    write(file, episode.sources)
    with pytest.raises(ValueError, match="picture cost"):
        build(episode)


@pytest.mark.parametrize("slug", ["habakkuk", "greenwich"])
def test_story_without_recording_or_cards(tmp_path, slug):
    ep = Episode(slug, build_root=tmp_path / "build")
    timed = build(ep)
    src, ep.home = ep.home, tmp_path / "desk"
    for file in ("episode.json", "source/claims.json"):
        path = ep.home / file
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / file, path)
    story = build(ep, story=True)
    assert set(story["inputs"]) == {"episode.json", "source/claims.json"}
    assert not story["cards"]
    assert story["shots"] == timed["shots"]
    assert not any(q["cards"] or q["shots"] for q in story["lines"].values())
    assert all(not v["cards"] for v in story["review"].values())
    assert story["schema"] != timed["schema"]
    assert changes(story, story) == {}
    for pair in [(timed, story), (story, timed)]:
        with pytest.raises(ValueError, match="mode"):
            changes(*pair)
    out, page = export(ep, story=True)
    assert out.name == "story.json" and read(out) == story
    book = page.read_text()
    assert "Caption timing pending" in book and "Cards " not in book
    assert "Evidence for the pictures" in book
    assert "Times cover each line" not in book
    assert "Caption timing pending" not in markdown(timed)
    assert not list(ep.home.glob("voice/*")) and not (ep.home / "edit").exists()
    with pytest.raises(FileNotFoundError):
        build(ep)
    assert out.exists()


def test_story_flags_a_missing_or_mislinked_picture(tmp_path):
    ep = Episode("greenwich", build_root=tmp_path / "build")
    ep.home = tmp_path / "paper"
    write(ep.home / "episode.json", ep.data)
    first = ep.shots[0].id
    picture = ep.sources["pictures"].pop(first)
    write(ep.claims_path, ep.sources)
    with pytest.raises(ValueError, match="picture sources.*" + first):
        build(ep, story=True)
    ep.sources["pictures"][first] = dict(picture, claims=["unknown"])
    write(ep.claims_path, ep.sources)
    with pytest.raises(ValueError, match="picture " + first):
        build(ep, story=True)


def test_story_keeps_picture_sources_independent():
    ep = Episode("habakkuk@short")
    story = build(ep, story=True)
    assert "parent/episode.json" in story["inputs"]
    for k, row in story["review"].items():
        assert row["shots"] == [
            shot.id
            for shot in ep.shots
            if set(ep.sources["pictures"][shot.id]["claims"]).intersection(row["claims"])
        ]
        page = markdown(story, k)
        assert "Caption timing pending" in page
        if row["lines"] and not row["shots"]:
            assert "Spoken source." in page and "Background only" not in page
    assert "edit/captions.json" not in story["inputs"]
