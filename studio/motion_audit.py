"""Advisory motion review from the small decoded frames used for picture verification."""

from math import ceil
from itertools import pairwise

import cv2
import numpy as np

from .project import need


# Coordinates in the existing 126 x 224 phone preview. Leave out top labels,
# subtitle band, bottom controls and the column of buttons on the right.
_ROI = (8, 38, 109, 140)
_CHANNEL_MEAN = np.array([[1 / 3] * 3], np.float32)
_LIMIT = 5


def _difference(a, b):
    return cv2.transform(cv2.absdiff(a, b), _CHANNEL_MEAN)


def _peak(image):
    return cv2.minMaxLoc(cv2.blur(image, (10, 10), borderType=cv2.BORDER_CONSTANT))[1]


class MotionAudit:
    """A single pass keeps two cropped frames and scalar measurements for each transition."""

    def __init__(self, ep, *, landscape=False):
        # Unlettered widescreen camera studies have no phone or title exclusions.
        self.grid = (256, 128) if landscape else (126, 224)
        self.roi = (0, 0, *self.grid) if landscape else _ROI
        self.fps = ep.fps
        self.total = ep.total
        self.shots = ep.shots
        self.cuts = {s.start: s.id for s in self.shots[1:]}
        # The macro reveal changes cameras inside a shot. Other sound and animation
        # events do not by themselves justify ignoring an unexpected transition.
        macro = ep.data.get("events", {}).get("macro")
        if macro is not None and 0 < macro < ep.total:
            self.cuts.setdefault(macro, "macro")
        self._prev = self._older = self._step = None
        self._change, self._area, self._local = [], [], []
        self._return = {}

    def push(self, small):
        need(
            small.dtype == np.uint8 and small.shape == (self.grid[1], self.grid[0], 3),
            f"Motion audit expects a {self.grid[0]} x {self.grid[1]} BGR byte image",
        )
        n = len(self._change)
        need(n < self.total, "More frames than expected in motion audit")
        x0, y0, x1, y1 = self.roi
        current = small[y0:y1, x0:x1].copy()
        if n:
            step = _difference(current, self._prev)
            self._change.append(cv2.mean(step)[0])
            self._area.append(cv2.countNonZero(cv2.compare(step, 12, cv2.CMP_GT)) / step.size)
            self._local.append(_peak(step))
            if n >= 2 and n not in self.cuts and n - 1 not in self.cuts:
                direct = _difference(current, self._older)
                # A foreign frame departs from and returns to a similar picture.
                # Look for that reversal at the same pixels, even in a small patch.
                reversal = cv2.subtract(cv2.min(step, self._step), direct)
                self._return[n - 1] = (cv2.mean(direct)[0], _peak(reversal))
            self._step = step
        else:
            # Index transition measurements by the frame they enter.
            self._change.append(0.0)
            self._area.append(0.0)
            self._local.append(0.0)
        self._older, self._prev = self._prev, current

    def summary(self):
        need(len(self._change) == self.total, "Incomplete motion audit")
        ranked = sorted(range(1, self.total), key=lambda n: -self._change[n])
        ranks = {n: i for i, n in enumerate(ranked, 1)}

        def onset(n):
            return dict(
                frame=n, seconds=round(n / self.fps, 6), change=round(self._change[n], 3), rank=ranks[n]
            )

        reviews = dict(pops=[], unexpected_cuts=[], quiet_holds=[])
        cuts, shots = [], []
        for shot in self.shots:
            counts = {key: len(v) for key, v in reviews.items()}
            internal = [n for n in self.cuts if shot.start < n < shot.end]
            bounds = [shot.start, *sorted(internal), shot.end]
            for start, end in pairwise(bounds):
                if start:
                    cuts.append(dict(shot=shot.id, mark=self.cuts[start], **onset(start)))
                self._inspect(shot.id, start, end, reviews, onset)
            indices = [n for n in range(shot.start + 1, shot.end) if n not in self.cuts]
            values = [self._change[n] for n in indices]
            curve = []
            for first in range(shot.start, shot.end, self.fps):
                steps = [self._change[n] for n in indices if first <= n < first + self.fps]
                curve.append(round(float(np.mean(steps)), 3) if steps else None)
            shots.append(
                dict(
                    shot=shot.id,
                    start=shot.start,
                    end=shot.end,
                    p50=round(float(np.median(values)), 3) if values else None,
                    p95=round(float(np.percentile(values, 95)), 3) if values else None,
                    peak=onset(max(indices, key=self._change.__getitem__)) if indices else None,
                    mean_by_second=curve,
                    review_counts={key: len(v) - counts[key] for key, v in reviews.items()},
                )
            )

        reviews["pops"].sort(key=lambda r: -r["local_reversal"])
        reviews["unexpected_cuts"].sort(key=lambda r: -r["change"])
        reviews["quiet_holds"].sort(key=lambda r: r["start"] - r["end"])
        return dict(
            advisory=True,
            fps=self.fps,
            frames=self.total,
            roi_xyxy=list(self.roi),
            review_count=sum(map(len, reviews.values())),
            review_counts={k: len(v) for k, v in reviews.items()},
            authored_cuts=cuts,
            shots=shots,
            **{key: items[:_LIMIT] for key, items in reviews.items()},
        )

    def _inspect(self, shot, start, end, reviews, onset):
        # Estimate the surrounding pace on this side of an edit. Exclude both
        # transitions of a possible insert when estimating its local baseline.
        radius = max(2, round(self.fps / 4))

        def baseline(n, width):
            left = self._change[max(start + 1, n - radius) : n]
            right = self._change[n + width : min(end, n + width + radius)]
            return float(np.median(left + right)) if left or right else 0.0

        paired = set()
        for n in range(start + 1, end - 1):
            across, local = self._return[n]
            strength = min(self._change[n], self._change[n + 1])
            if (strength >= 10 and across <= 0.45 * strength) or local >= 50:
                typical = baseline(n, 2)
                if strength >= max(0.35, 2.5 * typical):
                    paired.update((n, n + 1))
                    reviews["pops"].append(
                        dict(
                            shot=shot,
                            **onset(n),
                            exit_change=round(self._change[n + 1], 3),
                            across_change=round(across, 3),
                            local_reversal=round(local, 3),
                            baseline=round(typical, 3),
                        )
                    )

        first = None
        for n in range(start + 1, end + 1):
            if n < end and n not in paired and self._change[n] >= 18 and self._area[n] >= 0.25:
                typical = baseline(n, 1)
                if self._change[n] >= 3 * typical:
                    reviews["unexpected_cuts"].append(
                        dict(
                            shot=shot,
                            **onset(n),
                            baseline=round(typical, 3),
                            changed_fraction=round(self._area[n], 4),
                        )
                    )
            if n < end and self._change[n] <= 1 and self._local[n] <= 5:
                if first is None:
                    first = n - 1
            elif first is not None:
                if n - first >= max(3, ceil(0.5 * self.fps)):
                    reviews["quiet_holds"].append(
                        dict(
                            shot=shot,
                            start=first,
                            end=n,
                            seconds=round((n - first) / self.fps, 6),
                            mean_change=round(float(np.mean(self._change[first + 1 : n])), 3),
                        )
                    )
                first = None
