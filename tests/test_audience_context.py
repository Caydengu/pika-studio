"""Align the review room to the platform's 100 intervals without claiming audience data."""

from studio import history_room, retention, pacing, read_budget
from studio.project import Episode, ROOT, read


def test_one_second_intervals_and_exact_word_endpoints():
    rows = [dict(start=0, end=24, clips=["a"]), dict(start=24, end=2400, clips=["b"])]
    words = [
        dict(start=0.2, end=1, word="earlier"),
        dict(start=1, end=1.8, word="later"),
        dict(start=1.8, end=2.1, word="carried"),
        dict(start=2.1, end=2.1, word="!"),
    ]
    splits = retention.spoken_views(2400, 24, rows, words)
    assert len(splits) == 100
    assert splits[0] == dict(views=[1], changes=[], words=["earlier"])
    assert splits[1] == dict(views=[2], changes=[24], words=["later", "carried"])
    assert splits[2] == dict(views=[2], changes=[], words=["carried"])
    assert splits[3]["words"] == []
    assert retention.spoken_views(2400, 24, rows, None)[0]["words"] is None


def test_non_integral_frame_intervals_keep_internal_switch_and_remove_joins():
    ep = Episode("habakkuk@breath")
    views = pacing.report(ep)["shots"]
    _, _, _, words = read_budget._aligned(ep, views)
    rows = retention.spoken_views(ep.total, ep.fps, views, words)
    assert rows[33]["changes"] == [487] and rows[33]["views"] == [7, 8]
    assert rows[45]["changes"] == [] and rows[45]["views"] == [9]
    assert rows[48]["changes"] == [700]
    assert rows[75]["changes"] == [1084]
    assert any("expensive" in w for w in rows[75]["words"])
    assert len([n for row in rows for n in row["changes"]]) == 17
    assert not any("ratios" in row for row in rows)


def test_interval_navigation_present_only_for_the_measured_edition():
    doc = read(ROOT / "research/audit/pilot.json")
    html = history_room.page(doc)
    assert 'href="Retention.html#i76"' in html and 'href="Retention.html#i49"' in html
    assert 'href="Retention.html#' not in history_room.page(doc | {"picture": None, "stage": "timed"})
