"""Coverage of the supplied references and reproducibility of the saved measurements."""

from copy import deepcopy
import json

import pytest

from research.audit import inventory
from studio import history
from studio.project import Episode, ROOT, digest, read

BASE = ROOT / "research/audit"


def test_supplied_reference_accounting():
    assert inventory.validate(**inventory.inputs()) == {
        "posts": 16,
        "mentions": 88,
        "spellings": 78,
        "requested": 77,
        "additional": 35,
        "cited_files": 303,
        "decisions": {"Use": 30, "Trial": 22, "Pass": 25},
        "across_heads": 16,
        "changed_blobs": 2,
    }


def test_replayed_source_inputs_match_the_exact_master_review_without_producing_it(tmp_path):
    name, variant, opts = history.recipe(ROOT / "examples/history/habakkuk.json")
    loaded = read(BASE / "pilot.json")
    picture = loaded["picture"]
    assert picture["movie_sha256"] in (ROOT / "episodes/habakkuk/edits/breath/SHA256SUMS").read_text()
    assert picture["frames"] == 1440 and picture["captions"] == 34
    assert loaded["stage"] == "checked_picture" and loaded["publication_approved"] is False
    assert history.report(Episode(name, variant, build_root=tmp_path), **opts) == loaded | dict(
        picture=None, stage="timed"
    )
    assert not list(tmp_path.iterdir())


def test_numerical_evidence_matches_current_tools():
    study = read(BASE / "cameras.json")
    assert study["solver"] == digest(ROOT / "studio/photo_match.py")
    assert study["protocol"] == digest(BASE / "camera_study.py")
    assert sum(v["cameras"] for v in study["sets"].values()) == 89
    assert sum(v["observations"] for v in study["sets"].values()) == 467346
    assert sum(v["without_duplicates"]["dropped"] for v in study["sets"].values()) == 96776
    assert study["all"]["arms"]["random6"]["missed"] == 240
    assert study["all"]["paired_rms"]["random12 vs random6"]["lower"] == 291
    c = read(BASE / "calibration.json")
    assert c["render_calls"] == 0 and c["input_values"] == c["reloaded_values"]
    assert len(read(BASE / "material_files.json")["files"]) == 12


def test_sensor_and_edit_clocks_use_identical_film():
    pilot = read(BASE / "pilot.json")
    sources = read(BASE / "signals.json")["sources"]
    assert sum(row["frames"] for row in sources.values()) == 24844
    assert sources["final"]["sha256"] == pilot["picture"]["movie_sha256"]
    for key in ["final", "clean"]:
        assert [x["first"] for x in sources[key]["views"][1:]] == [
            x["frame"] for x in pilot["boundaries"]["changes"]
        ]
    assert [r["first"] // 24 for r in sources["sutro"]["views"]] == [0, 8, 17, 25, 34, 42, 51]


@pytest.mark.parametrize(
    "bad", ["post", "missing", "decision", "slot", "swap", "name", "path", "blob", "lines", "revision"]
)
def test_a_bad_citation_cannot_hide_inside_aggregate_counts(bad):
    data = deepcopy(inventory.inputs())
    rows = data["entries"]
    first = rows[0]
    if bad == "post":
        data["posts"][-1]["id"] = "1" * 19
    elif bad == "missing":
        data["files"].pop()
    elif bad == "decision":
        first["decision"] = "Install"
    elif bad == "slot":
        first["mentions"][0]["slot"] = 0
    elif bad == "swap":
        first["mentions"][0]["status"] = data["posts"][0]["url"]
    elif bad == "name":
        first["name"] = "owner/name"
    elif bad == "path":
        data["files"][0]["path"] += "/no-such-file"
    elif bad == "blob":
        data["files"][0]["oid"] = "0"
    elif bad == "lines":
        for f in data["files"]:
            f["lines"] = 1
    elif bad == "revision":
        first["commit"] = "0" * 40
    with pytest.raises(ValueError):
        inventory.validate(**data)


def test_no_private_host_paths_or_tokens_in_research_bundle():
    for path in BASE.iterdir():
        if path.suffix in {".md", ".json", ".in", ".html"}:
            text = path.read_text()
            assert not any(
                t in text
                for t in (
                    "/move/u/",
                    "/var/tmp/",
                    "/Users/",
                    "ghp_",
                    "github_pat_",
                    "turn0search",
                    "cite",
                    "sediment://",
                )
            ), path
            if path.suffix == ".json":
                json.loads(text)


def test_camera_comparison_includes_the_unpaired_trials():
    report = read(BASE / "cameras.json")["all"]["paired_rms"]
    study = (BASE / "CAMERAS.md").read_text()
    for row in report.values():
        assert row["pairs"] + row["excluded"] == 445
        summary = "| {pairs} | {lower} | {excluded} | {lower_cameras} of {cameras} |".format(**row)
        assert summary in study
