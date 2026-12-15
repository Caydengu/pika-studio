"""Streaming editorial cues for rapid changes in decoded picture brightness."""

from collections import deque
from math import isfinite
from operator import index

import cv2
import numpy as np

# Display-referred Rec.709 luma approximation on OpenCV's BGR byte values.
_WEIGHTS = np.array([[0.0722, 0.7152, 0.2126]], dtype=np.float32)
_GLOBAL = 40
_LOCAL = 72
_PATCH = 0.006
_SCATTERED = 0.04
_WHITE = 250
_WHITE_AREA = 0.02


def _patch(mask):
    """Largest 8-connected area and its bounding box in normalized image space."""
    h, w = mask.shape
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    x, y, dx, dy, n = stats[1 + stats[1:, cv2.CC_STAT_AREA].argmax()]
    return float(n / mask.size), [round(float(c), 5) for c in (x / w, y / h, (x + dx) / w, (y + dy) / h)]


class BrightnessAudit:
    """Push each full-size uint8 BGR frame once. Cut indices start new shots."""

    def __init__(self, fps, cuts=()):
        self.fps = float(fps)
        if not isfinite(self.fps) or self.fps <= 0:
            raise ValueError("Expected a positive frame rate")
        self.cuts = sorted({index(c) for c in cuts})
        if self.cuts and self.cuts[0] <= 0:
            raise ValueError("Each cut must be the first frame after a previous shot")
        self._span = max(1, round(self.fps * 0.25))
        self._recent = deque()
        self._prev = self._shape = None
        self._count = 0
        self._events = []
        self._cuts = []
        self._peaks = {}
        self._white_runs = []

    def _at(self, i):
        return dict(frame=i, seconds=round(i / self.fps, 6))

    def _peak(self, name, value, **extra):
        current = self._peaks.get(name)
        if current is None or value > current["value"]:
            self._peaks[name] = dict(**self._at(self._count), value=value, **extra)

    def push(self, frame):
        if frame.dtype != np.uint8 or frame.ndim != 3 or frame.shape[2] != 3 or not frame.size:
            raise ValueError("Expected a nonempty uint8 BGR frame")
        h, w = frame.shape[:2]
        if self._shape is None:
            self._shape = frame.shape
            scale = min(1, 160 / max(h, w))
            self._grid = max(1, round(w * scale)), max(1, round(h * scale))
        elif frame.shape != self._shape:
            raise ValueError("Frame dimensions changed during brightness audit")
        i = self._count
        # Measure very bright pixels before reducing resolution. A glint or white
        # subtitle can disappear entirely if the resize comes first.
        near = cv2.countNonZero(cv2.inRange(frame, (_WHITE,) * 3, (255,) * 3)) / (h * w)
        white = cv2.countNonZero(cv2.inRange(frame, (255,) * 3, (255,) * 3)) / (h * w) if near else 0.0
        saturated = (h * w - cv2.countNonZero(cv2.inRange(frame, (0,) * 3, (254,) * 3))) / (h * w)
        self._peak("any_channel_ceiling_fraction", saturated)
        self._peak("near_white_fraction", near)
        self._peak("full_white_fraction", white)
        if near >= _WHITE_AREA:
            if not self._white_runs or self._white_runs[-1]["last"]["frame"] < i - 1:
                self._white_runs.append(dict(first=self._at(i), peak=dict(**self._at(i), fraction=near)))
            run = self._white_runs[-1]
            run["last"] = self._at(i)
            if near > run["peak"]["fraction"]:
                run["peak"] = dict(**self._at(i), fraction=near)
        small = cv2.resize(frame, self._grid, interpolation=cv2.INTER_AREA)
        y = cv2.transform(small, _WEIGHTS).astype(np.int16)
        self._peak("mean_luma", float(y.mean()))
        if self._prev is not None:
            self._transition(y - self._prev)
        self._prev = y
        self._count += 1

    def _transition(self, delta):
        i = self._count
        mean = float(delta.mean())
        magnitude = np.abs(delta)
        changed = float((magnitude >= _LOCAL).mean())
        # Keep the local maximum spatially averaged so one bad pixel doesn't win.
        h, w = delta.shape
        kernel = max(1, round(w / 10)), max(1, round(h / 10))
        local = cv2.boxFilter(magnitude, cv2.CV_32F, kernel, borderType=cv2.BORDER_REPLICATE)
        # Ignore replicated borders when selecting the strongest whole patch.
        kw, kh = kernel
        valid = local[kh // 2 : kh // 2 + h - kh + 1, kw // 2 : kw // 2 + w - kw + 1]
        _, maximum, _, (x, y) = cv2.minMaxLoc(valid)
        center = [(x + kw / 2) / w, (y + kh / 2) / h]
        direct = i in self.cuts
        context = dict(cut=direct, signed_mean_delta=mean, large_change_fraction=changed)
        self._peak("absolute_mean_delta", abs(mean), **context)
        if mean:
            self._peak("rise" if mean > 0 else "fall", abs(mean), **context)
        self._peak("local_mean_absolute_delta", maximum, center_xy=center, **context)
        self._peak("large_change_fraction", changed, cut=direct)
        self._peak("cut_delta" if direct else "within_shot_delta", abs(mean), **context)
        if direct:
            self._cuts.append(
                dict(
                    **self._at(i),
                    signed_mean_delta=mean,
                    large_change_fraction=changed,
                    local_max=maximum,
                )
            )
        if any(abs(i - c) <= 1 for c in self.cuts):
            self._peak("near_cut_delta", abs(mean), **context)
            self._peak("near_cut_local", maximum, center_xy=center, **context)
        while self._recent and i - self._recent[0][0] > self._span:
            self._recent.popleft()
        if abs(mean) < _GLOBAL and changed < _PATCH:
            return
        best = None
        for onset, first, initial in self._recent:
            global_turn = abs(initial) >= _GLOBAL and abs(mean) >= _GLOBAL and initial * mean < 0
            opposite = ((first >= _LOCAL) & (delta <= -_LOCAL)) | (
                (first <= -_LOCAL) & (delta >= _LOCAL)
            )
            fraction = float(opposite.mean())
            if not global_turn and fraction < _PATCH:
                continue
            patch, box = _patch(opposite) if fraction else (0.0, None)
            if not global_turn and patch < _PATCH and fraction < _SCATTERED:
                continue
            # Prefer broad overlapping changes, then stronger mean reversals,
            # then the most recent matching transition. One entry per return.
            strength = min(abs(initial), abs(mean)) if global_turn else 0.0
            score = (fraction, strength, onset)
            if best is None or score > best[0]:
                event = dict(
                    first=self._at(onset),
                    reversal=self._at(i),
                    scope="global" if global_turn else "localized",
                    mean_deltas=[initial, mean],
                    reversing_fraction=fraction,
                    largest_patch_fraction=patch,
                    patch_xyxy=box,
                    cuts=[c for c in self.cuts if onset <= c <= i],
                )
                best = score, event
        if best:
            self._events.append(best[1])
            self._peak("reversing_fraction", best[1]["reversing_fraction"], first=best[1]["first"])
        self._recent.append((i, delta, mean))

    def summary(self):
        """Report after the last frame. Fraction metrics range from zero to one."""
        if not self._count:
            raise ValueError("No decoded frames")
        if self.cuts and self.cuts[-1] >= self._count:
            raise ValueError("Declared cut outside decoded picture")
        densest = None
        start = 0
        for end, event in enumerate(self._events):
            frame = event["reversal"]["frame"]
            while frame - self._events[start]["reversal"]["frame"] >= self.fps:
                start += 1
            count = end - start + 1
            if densest is None or count > densest["count"]:
                densest = dict(
                    count=count, first=self._events[start]["reversal"], last=event["reversal"]
                )
        return dict(
            purpose="Editorial review of rapid brightness reversals and highlights.",
            frames=self._count,
            fps=self.fps,
            grid_wh=list(self._grid),
            frame_origin=0,
            settings=dict(
                max_gap_frames=self._span,
                global_delta=_GLOBAL,
                local_delta=_LOCAL,
                contiguous_fraction=_PATCH,
                distributed_fraction=_SCATTERED,
                near_white_min_channel=_WHITE,
                near_white_fraction=_WHITE_AREA,
            ),
            review_count=len(self._events),
            events=self._events,
            densest_second=densest,
            peaks=self._peaks,
            cuts=self._cuts,
            near_white_runs=self._white_runs,
        )
