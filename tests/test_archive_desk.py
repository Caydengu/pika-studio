"""Discovery can explain the choice. It cannot grant permission to a copy."""

from copy import deepcopy
import json
from pathlib import Path

import pytest

from studio import archive_desk as desk
from studio import project, start
from studio.project import Episode, digest, write


def lead(tmp, *, film=False):
    key = "00694313" if film else "17867667"
    path = tmp / f"{key}.json"
    data = dict(
        version=1,
        media="film" if film else "photograph",
        provider="loc" if film else "commons",
        query="historic photograph",
        retrieved="2026-12-16T07:06:00Z",
        leads=[
            dict(
                id=key,
                title="Catalogue metadata",
                creator="",
                description="",
                url=f"https://www.loc.gov/item/{key}/"
                if film
                else f"https://commons.wikimedia.org/w/index.php?curid={key}",
                date="1897" if film else "1942-02-19",
                credit="",
                rights=["Example"],
                notes=[],
                warnings=["Inspect the original."],
            )
        ],
    )
    write(path, data)
    return path, key


def completed(draft):
    return draft | {
        "decision": "study",
        "review": {
            "identity": "Match the accession and the complete scan.",
            "date": "Use month only. The exact day is less certain.",
            "scope": "Internal framing comparison, retain the source credit.",
            "changes": "Compare the edges to the full image, picture only.",
        },
    }


def test_template_separates_candidate_from_holding_record_and_local_copy(tmp_path):
    ep = Episode("habakkuk@breath")
    item = lead(tmp_path)
    draft = desk.draft(ep, "brooklyn", [item])
    assert draft["decision"] is None
    assert draft["leads"][0]["date"] == "1942-02-19"
    assert draft["leads"][0]["notes"] == []
    assert "creator" in draft["leads"][0] and "credit" in draft["leads"][0]
    assert draft["leads"][0]["warnings"] == ["Inspect the original."]
    assert draft["source"]["date"] == "February 1942"
    assert draft["source"]["identifier"] == "80-G-2411"
    assert draft["picture"]["dimensions"] == [740, 505]
    assert "history.navy.mil" in draft["holding"]["url"]
    assert draft["inputs"][draft["source"]["file"]] == draft["source"]["sha256"]
    with pytest.raises(ValueError, match="decision"):
        desk.check(ep, "brooklyn", [item], draft)
    receipt = desk.check(ep, "brooklyn", [item], completed(draft))
    assert receipt["decision"] == "study"
    assert receipt["use"] == "redistributable"
    assert receipt["publish"] is False
    assert len(receipt["review_sha256"]) == 64


@pytest.mark.parametrize("field", ["date", "scope", "identity", "changes"])
def test_no_implicit_review_or_bad_fields(tmp_path, field):
    ep = Episode("habakkuk@breath")
    item = lead(tmp_path)
    review = completed(desk.draft(ep, "brooklyn", [item]))
    review["review"][field] = " "
    with pytest.raises(ValueError, match=field):
        desk.check(ep, "brooklyn", [item], review)


def test_changes_to_lead_or_fact_sheet_invalidate_decision(tmp_path):
    ep = Episode("habakkuk@breath")
    path, key = lead(tmp_path)
    review = completed(desk.draft(ep, "brooklyn", [(path, key)]))
    for name in ("picture", "source", "inputs", "leads"):
        bad = deepcopy(review)
        bad[name] = {}
        with pytest.raises(ValueError, match="changed"):
            desk.check(ep, "brooklyn", [(path, key)], bad)
    write(path, json.loads(path.read_text()) | {"query": "something else"})
    with pytest.raises(ValueError, match="changed"):
        desk.check(ep, "brooklyn", [(path, key)], review)


def test_reject_mismatched_leads_and_non_archival_shots(tmp_path):
    ep = Episode("habakkuk@breath")
    a = lead(tmp_path)
    with pytest.raises(ValueError, match="media"):
        desk.draft(ep, "brooklyn", [lead(tmp_path, film=True)])
    with pytest.raises(ValueError, match="archive shot"):
        desk.draft(ep, ep.shots[0].id, [a])
    with pytest.raises(ValueError, match="duplicate"):
        desk.draft(ep, "brooklyn", [a, a])
    with pytest.raises(ValueError, match="absent"):
        desk.draft(ep, "brooklyn", [(a[0], "100")])


def test_film_uses_actual_presentation_times_and_rejects_overrun(tmp_path, monkeypatch):
    brief = json.loads(Path("examples/sutro/brief.json").read_text())
    monkeypatch.setattr(project, "ROOT", tmp_path)
    (tmp_path / "episodes").mkdir()
    record = brief["archives"]["baths"]
    path = tmp_path / record["file"]
    path.parent.mkdir(parents=True)
    path.write_bytes(b"timing fixture")
    record.update(sha256=digest(path), interval=[0, 1000])
    brief["shots"][0]["frames"] = 24
    start.create("baths", brief, source_root=tmp_path)
    ep = Episode("baths")
    item = lead(tmp_path, film=True)
    clock = dict(
        pts=[13, 263, 513, 763], time_base="1/1000", end_pts=1013, end_basis="fixture", stream=0
    )
    monkeypatch.setattr(desk.archive_clip, "probe", lambda p: clock)
    draft = desk.draft(ep, "baths", [item])
    assert draft["picture"]["held"] == 20
    assert draft["picture"]["source_window"] == [1, 4]
    assert draft["picture"]["audio"] == "excluded"
    assert desk.check(ep, "baths", [item], completed(draft))["use"] == "film_only"
    clock["end_pts"] -= 1
    with pytest.raises(ValueError, match="beyond"):
        desk.draft(ep, "baths", [item])


def test_cli_new_files_only_and_reproducible_response(tmp_path, capsys):
    item = lead(tmp_path)
    out = tmp_path / "draft.json"
    args = ["--episode", "habakkuk@breath", "--shot", "brooklyn", "--lead", str(item[0]), item[1]]
    desk.main(args + ["--draft", str(out)])
    with pytest.raises(SystemExit):
        desk.main(args + ["--draft", str(out)])
    ready = tmp_path / "ready.json"
    write(ready, completed(json.loads(out.read_text())))
    capsys.readouterr()
    desk.main(args + ["--check", str(ready)])
    assert json.loads(capsys.readouterr().out)["decision"] == "study"


def test_truncated_still_with_a_valid_header_and_matching_hash_fails(tmp_path):
    from types import SimpleNamespace

    path = tmp_path / "photo.jpg"
    data = (Episode("habakkuk").home / "assets/atlantic/G2411_troopship_convoy_1942.jpg").read_bytes()
    path.write_bytes(data[: len(data) // 2])
    record = dict(media="photograph", file=path.name, sha256=digest(path))
    with pytest.raises((OSError, ValueError)):
        desk._inspect(SimpleNamespace(home=tmp_path, parent=None), None, record)
