# When a good camera fit hides an error

**For a hero reconstruction, try twelve or more well-identified marks spread over the structure and in depth. Put additional checks aside first.** Some checks should probe the edge of the intended frame or a surface farther from the camera. Lock the lens from independent evidence. If that is impossible, describe the view as an interpretation and show which dimensions remain uncertain.

In paired trials, **twelve random marks lowered check RMS by a median 0.64 px compared with six**. They improved 291 of 385 completed comparisons. The middle half of the signed differences ran from −2.00 to −0.01 px. Going from twelve to twenty-four improved 306 of 412 matched comparisons, by a median 0.30 px. This study sampled three counts. It cannot locate an optimum or establish a universal minimum. The [matcher](../../docs/PHOTO_MATCH.md) already withholds a camera on a failed check. The new coverage report makes it easier to decide where to collect the next observation. The five-pixel limit is an illustrative stress test. Real tolerances depend on scan quality, size, repeated manual picks and the intended crop.

## What changed when the marks came from real photographs?

The initial lab check used a virtual camera and known geometry. Withholding 108 projected points there gave a maximum error below 0.001 px. To test a harder situation, I used the smallest [Trafalgar Square](https://grail.cs.washington.edu/projects/bal/trafalgar.html), [Dubrovnik](https://grail.cs.washington.edu/projects/bal/dubrovnik.html) and [Venice](https://grail.cs.washington.edu/projects/bal/venice.html) problems from Agarwal, Snavely, Seitz and Szeliski’s [Bundle Adjustment in the Large](https://grail.cs.washington.edu/projects/bal/). This is **one new camera fit at a time**, with the supplied 3D points and lens held fixed. It does not run bundle adjustment.

Across **89 cameras** there are **467,346 observations**. Five repeat splits per camera yielded 445 attempts per strategy. For each split I held 16 observations aside. The six random marks are the first six of the same twelve and twenty-four. The central selection uses marks nearest the centroid of the remaining image points. The spread selection starts near that centroid and then repeatedly picks the point farthest from its nearest selected neighbour. The focal-length stress case changes only the spread-12 focal length by +5%. No original pose initializes a solve. No fit is retried with its worst marks removed.

| Fit strategy | Completed / 445 | Median check RMS, px | Clean fit hid a miss | All within the test including precision |
|---|---:|---:|---:|---:|
| 6 random | 392 | 6.36 | 240 | 21 |
| 12 random | 427 | 5.56 | 95 | 26 |
| 24 random | 413 | 5.11 | 17 | 16 |
| 12 central | 61 | 26.89 | 44 | 2 |
| 12 spread | 437 | 5.825 | 20 | 11 |
| 24 spread | 435 | 5.37 | 9 | 9 |
| 12 spread, focal length +5% | 428 | 7.37 | 1 | 0 |

**Read the columns together.** Median RMS is the median across completed solves of the root mean square of the 16 radial check errors. A hidden miss requires every fitted residual to be ≤5 px and some reserved residual >5 px. A badly wrong lens may rarely hide a miss because the fit itself is already poor. The last column requires all fit and check residuals, Blender position precision and reprojection after rounding to pass. Larger sets test more marks, so a single failure becomes more likely. No one column ranks the strategies.

**Why the hidden-miss column can fall sharply.** With six marks, 261 completed trials met the limit on every fitted point. Of those, 240 missed at least one reserved mark. With twelve marks the corresponding figures are 121 and 95. That is partly a consequence of examining more fit points. Across *all* completed solves a check missed in 370 of 392 six-point trials and 391 of 427 twelve-point trials. Use the paired differences below to judge the change.

### Which differences survive matching the exact same observations?

| Pair · lower check RMS for the first | Repeats with both results | Lower | No paired result | Cameras with lower median paired difference |
|---|---:|---:|---:|---:|
| 12 random vs 6 random | 385 | 291 | 60 | 72 of 85 |
| 24 random vs 12 random | 412 | 306 | 33 | 77 of 86 |
| 12 spread vs 12 central | 61 | 61 | 384 | 12 of 12 |
| 12 spread vs 12 random | 424 | 192 | 21 | 41 of 87 |
| 24 spread vs 24 random | 408 | 152 | 37 | 25 of 86 |
| 24 spread vs 12 spread | 435 | 316 | 10 | 64 of 89 |
| 12 spread vs +5% lens | 428 | 325 | 17 | 68 of 87 |

Camera counts require at least three matched repeats out of five. The repeats share cameras and source estimates. Treat these as descriptive comparisons. Twelve available, recognizable marks were usually worth finding. Maximizing pixel separation alone did **not** reliably beat random selection. A worn or misidentified corner remains a poor control however far away it is.

### Why did the centre strategy fail so often?

The pre-optimization data include duplicate observations. Of the 384 unavailable central fits, 320 failed uniqueness checks, 54 put a point behind the camera and 10 projected a point off the measurement gate. Concentrating observations near a single spot is especially sensitive to repeated marks.

I retained the original run and added a **post-hoc** check. Before splitting each camera, discard every member of a repeated pixel position or repeated single-precision 3D position. This removed 96,776 observations. The central strategy still completed only 202 of 445, with a 20.25 px median RMS and 162 hidden misses. Twelve random marks still beat six on 304 of 398 matched repeats. The spread strategy beat the central one on 196 of 202 matched repeats, but beat random selection in only 194 of 437. Use visual identity, depth distribution and independent checks together. The [complete tables](cameras.json) include the exclusions and every location separately.

## How noisy were the published starting points?

Separately reprojecting all 467,346 points using the supplied **starting** poses, before making any new camera fit, gives a 3.39972 px median error. Already 166,473 observations (35.6%) miss by more than 5 px. The focal lengths span 809.50–12,324.81 px, so the same pixel budget tests different angles. Under the published normalized radial formula, the largest radial shift calculated at any observed radius is below 0.0001 px. This set barely tests lens distortion. Use a separately calibrated lens and its own checks on a distorted scan.

## Limits and reproduction

The points and lens estimates are derived from the same community photographs. Withheld observations are independent of our fit selection, **not** independent survey truth. The releases contain intermediate reconstructions, unsurveyed units and no scan boundaries. The [published model](https://grail.cs.washington.edu/projects/bal/) uses centred coordinates, positive Y upward and two normalized radial terms. We reverse Y, preserve that metric and put a virtual gate 64 px beyond the largest absolute observed coordinate on each axis. Gate size includes the checked extent for field-of-view validation. It does not determine the ordering or the focal length. The fixture is explicitly numeric, with no verified photograph, absolute scale, human landmark identification, recovered historical lens or accepted production camera.

Download the three **numeric** `.txt.bz2` files linked in [the results](cameras.json) into a spare directory without unpacking them. The [protocol](camera_study.py) checks all three SHA-256 values before reading their respective arrays. It uses NumPy 2.5.5 and OpenCV 5.1.0 here. Other solver builds may vary. No image or external executable is involved.

```sh
python -m research.audit.camera_study /path/to/bal > local-cameras.json
python -m pytest -q tests/test_camera_study.py tests/test_photo_match.py
```
