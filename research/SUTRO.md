# Two splashes at Sutro Baths

The slide is the brightest diagonal in the room. At 15.42 seconds a plume of white water is rising below the ladder to its left. Somebody is still coming down the slide. Frame just the middle of the image for a phone and the end of the slide disappears. A viewer could easily connect the person to the wrong splash.

This is an observation from the surviving film, [*Sutro Baths, no. 1*](https://www.loc.gov/item/00694313/), Edison Manufacturing Co., 1897. Frederick Blechynden operated the camera and James H. White is credited with production. The Library of Congress identifies the filming date as August 22 in San Francisco. Its [Paper Print Collection viewing copy](https://hdl.loc.gov/loc.mbrsmi/ntscrm.00045665) offers an unusually good comparison with [the contemporary 3D interpretation](https://x.com/sharifshameem/status/2131470229683548483). The viewpoints and dates represented are different. The early film cannot certify the geometry of the later reconstruction.

## Watch the edges as well as the center

Times below refer to the **downloadable MP4**. I inspected the complete running time at two-second intervals, sampled both sides of the changes into and out of the pool at the native frame rate, and revisited the descents at three samples per second. I also checked the sound and decoded picture timing of the transfer.

| In the digital copy | Where the eye goes | What to keep when directing a new scene |
|---|---|---|
| 00:13.042 | The big pale stripe descends toward the right edge. Narrow supports allow a dark wall and an occupied balcony to show through it. A far wall has a row of bright circular openings. The top band is busy with people, the lower water almost featureless white. | Set one diagonal against the building's long horizontal lines. Keep the supports narrow enough to see behind them. Put a spare patch of wall beside the action. |
| 00:14.50–00:15.83 | Two figures are briefly clear of the ledge to the left of the supports. Water rises below them while the rider is partway down the chute. The lower end of the chute remains visible beyond the central splash. | Give separate impacts separate origins. If the impact is on the right, a cut to white water at center can change the viewer's understanding of what caused it. |
| 00:16.17–00:17.17 | The plume at the support falls and another rider enters. A group on the low platform changes shape. Some people lean. Other silhouettes at the back are nearly stationary. | Let one motion end under the beginning of the next. Keep at least one group relatively still so the change has a visible scale. |
| 00:20.75–00:23.08 | The upper railing, the ladder and the three pale circles stay readable through several changes at pool level. A splash at the right boundary spreads out of the frame. It does not fill the whole room with light. | Anchor a handful of edges in the same exposure. Local foam can be bright without lifting the whole scene. In a new mix give the neighboring movement room to recede. |
| 00:29.750–00:29.875 | A large pale intrusion appears at the left border, disappears, then the film cuts to black. The foreground is much brighter than the crowd. | Distinguish a transient mark in a transfer from a change in the room. Preserve source damage in a documentary excerpt or disclose treatment. Do not imitate it as lighting in a modern rendering. |

The speed, contrast and defects of the transfer are uncertain evidence of the live event. It gives us order, overlap, occlusion and approximate placement. It cannot establish the original colour of the water, the brightness of the building or the sound of a crowd.

### A phone crop can change a claim

The digital picture is 1440 × 1080. Using the full height in a 9∶16 frame retains 607.5 pixels of that width before resampling, just 42.19%. A central crop spans roughly x=416 to x=1024. Compare the platform on the left, the descent and the mouth of the chute in the [archive exercise](../docs/ARCHIVE.md#trace-a-film-insert). An editor telling the story of the slide might follow the right-hand line. To show why there are two splashes, hold the whole image first. The narrow view loses the relationship we need.

For the ice carrier this suggests a concrete test. When shooting from near the waterline, let the deck edge, a human figure and the contact between ice and sea all be visible at least once. In the aerial view give the two ends of the runway enough space for their common direction to be obvious. In the [flight-deck study](../docs/ANGLES.md), listen to the drops under the wing. The walker, the other crew member, the rain and the surface wash should change at different times. The [launch-film direction](DIRECTION.md#start-here--the-launch-film) gives the cut its sequence of discoveries. The old footage helps direct what happens inside a shot.

## Keep a receipt for the transfer

The [catalogue](https://www.loc.gov/item/00694313/) notes a running time of 24 seconds at 30 fps. The [downloadable viewing MP4](https://tile.loc.gov/storage-services/service/mbrs/ntscrm/00045665/00045665.mp4) used for this comparison has 741 pictures at 24 fps and runs 30.875 seconds on its video track. Its audio track decodes to silence. The difference is a reason to check the file, with no implication about what the original motion speed should have been.

| Observation | Result |
|---|---|
| Transfer size | 48,901,354 bytes |
| SHA-256 | `20eee244c168159b2fcf30ef6c5789993be13aa054266f16cfa8bfa061c9ef4f` |
| First pool picture | Frame 314, timestamp 160256 at 1/12288 s per tick, 13.041667 s |
| Last pool picture | Frame 717, timestamp 366592, 29.833333 s |
| Return to black | Frame 718, 29.875 s |
| Selected interval | [13,042 ms, 29,875 ms), 404 pictures at 24 fps |
| Picture checks | Every sampled time matched a unique source picture. A second decode of a one-second insert also matched all 24 source timestamps. |

The [practice brief](../examples/sutro/brief.json) identifies this exact object. The MP4 and derived pictures stay outside the repository. The [collection notice](https://www.loc.gov/item/00694313/) discusses conditions that may apply to individual items. Check the copy and the proposed release before using it in a film. Here it serves as a private reference for composition, timing and water movement. No part of it appears in the Habakkuk documentary.
