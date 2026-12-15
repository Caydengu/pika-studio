"""Safe copy points depend on presentation order rather than the packet count alone."""

import pytest

from studio.excerpt import boundaries, choose


def test_keep_all_references_in_the_truncated_gop():
    order = [0, 4, 2, 1, 3, 8, 6, 5, 7, 9]
    assert boundaries(order) == [1, 5, 9, 10]
    assert choose(boundaries(order), 7, 2) == 5
    assert choose(boundaries(order), 9, 0) == 9
    with pytest.raises(ValueError, match="last complete"):
        choose(boundaries(order), 7, 1)


@pytest.mark.parametrize("order", [[], [1, 2], [0, 1, 1], [-1, 0], [0, 4, 1, 2]])
def test_timestamp_discontinuity(order):
    with pytest.raises(ValueError, match="presentation"):
        boundaries(order)


@pytest.mark.parametrize(("frames", "slack"), [(0, 0), (6, 0), (True, 0), (4, False), (4, -1), (5, 5)])
def test_invalid_shortening_request(frames, slack):
    with pytest.raises(ValueError):
        choose([1, 5], frames, slack)
