"""A held-out point is never used to choose, solve or fine-tune an archival camera."""

import numpy as np
import pytest

from research.audit import camera_study as study


def points():
    rng = np.random.default_rng(2026)
    world = rng.uniform(-1, 1, (180, 3))
    world[:, 2] -= 6.0
    xy = -500 * world[:, :2] / world[:, 2:3]
    return world, np.column_stack((np.arange(len(xy)), xy))


def test_no_leak_and_same_comparisons():
    _, obs = points()
    choices, check = study.split(obs[:, 1:], 0, 3)
    assert len(check) == 16
    assert np.array_equal(choices["spread12"], choices["spread24"][:12])
    assert np.array_equal(choices["random6"], choices["random12"][:6])
    assert np.array_equal(choices["spread12"], choices["lens105"])
    for seq in choices.values():
        assert len(set(seq)) == len(seq)
        assert not set(seq).intersection(check)
    obs[check, 1:] += 1e4
    changed, same_check = study.split(obs[:, 1:], 0, 3)
    np.testing.assert_array_equal(check, same_check)
    for key in choices:
        np.testing.assert_array_equal(choices[key], changed[key])


def test_recover_identity_without_seed_pose_or_image():
    world, obs = points()
    results = study.trial(world, obs, [500, 0, 0], 0, 0, "f" * 64)
    for key in ("random6", "random12", "spread12", "spread24"):
        row = results[key]
        assert row["passed"]
        assert row["rms"] < 1e-6
    assert results["lens105"]["rms"] > 0.1


def test_check_disagreement_is_retained():
    world, obs = points()
    _, check = study.split(obs[:, 1:], 0, 0)
    obs[check[0], 1] += 10
    result = study.trial(world, obs, [500, 0, 0], 0, 0, "f" * 64)["spread12"]
    assert result["missed"] and not result["passed"]
    assert result["rms"] == pytest.approx(2.5)


def test_dont_hide_failed_solves():
    rows = [
        dict(passed=True, missed=False, clean_fit=True, any_check_miss=False, median=1, rms=2),
        dict(passed=False, missed=True, clean_fit=True, any_check_miss=True, median=2, rms=4),
        {"error": "projection"},
    ]
    result = study.summarize(rows)
    assert (result["attempted"], result["completed"], result["pass"], result["missed"]) == (3, 2, 1, 1)
    assert result["median_error"] == 1.5 and result["median_rms"] == 3
    assert result["errors"] == {"projection": 1}
    assert study.summarize([rows[-1]])["median_error"] is None


def test_reject_an_unverified_data_file(tmp_path):
    fake = tmp_path / "problem-21-11315-pre.txt.bz2"
    fake.write_bytes(b"not a survey")
    with pytest.raises(ValueError, match="SHA"):
        study.read(fake, "0" * 64)


def test_secondary_run_discards_both_sides_of_ambiguities_before_split():
    world, obs = points()
    world[1] = world[0]
    obs[2, 1:] = obs[3, 1:]
    obs[4, 1:] = obs[3, 1:]
    clean = study.unambiguous(world, obs)
    np.testing.assert_array_equal(clean, obs[5:])


def test_compute_camera_median_using_matched_pairs_only():
    def good(r):
        return {"rms": r}

    failure = {"error": "no projection"}
    rows = [dict(a=good(i), b=good(j)) for i, j in [(1, 2), (3, 2), (2, 2), (5, 7)]]
    rows += [dict(a=failure, b=good(2))] * 2
    assert study.compare(rows, "a", "b", 3) == dict(
        pairs=4, lower=2, equal=1, excluded=2, cameras=1, lower_cameras=0
    )


def test_separate_clean_fit_denominator_and_all_check_misses():
    good = dict(median=1, rms=1, passed=True, missed=False, clean_fit=True, any_check_miss=False)
    fail = dict(median=2, rms=4, passed=False, missed=False, clean_fit=False, any_check_miss=True)
    row = study.summarize([good, fail, {"error": "no solution"}])
    assert row["clean_fit"] == 1 and row["any_check_miss"] == 1 and row["missed"] == 0
    assert study.paired_quartiles([dict(a=good, b=fail), dict(a=good, b=good)], "a", "b") == [
        -2.25,
        -1.5,
        -0.75,
    ]


def test_original_pose_is_diagnostic_only():
    world, obs = points()
    pose = np.array([0.0, 0, 0, 0, 0, 0, 500.0, 0, 0])
    diff, dist = study.original_pose_errors(world, obs, pose)
    assert diff.max() < 1e-6 and dist.max() == 0
    obs[0, 1] += 6
    diff, dist = study.original_pose_errors(world, obs, pose)
    assert (diff > 5).sum() == 1
