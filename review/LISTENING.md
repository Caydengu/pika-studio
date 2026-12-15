# When the short version sounded wrong

The ten seconds between a ship losing air cover and a block of ice breaking carry two explanations. One tells us why Britain cared about a runway in the ocean. The next tells us why anyone would put wood pulp in it. Both went missing in a promising fast read.

## The listening test

Two independent AI reviewers listened without picture or filenames that revealed the edit. One heard K4, T8, G1. The other heard G1, T8, K4, and also checked a mono fold-down. These are editorial observations. A real audience test would need its own viewers and channel data.

G1 ran 57 seconds. K4 and T8 ran 45. The shorter two shared one performance. K4 reduced the crack, dipped the music around the name and moved two later phrases. The comparison files used a black screen. Their audio ended at the intended times. Extra black frames in the auditions are excluded from these observations.

| Moment | What the listeners picked up | Next decision |
|---|---|---|
| Short 0–4 s | Both felt the faster “made of ice” gave the idea away at a good moment. | Keep the short opening in contention. |
| Short 4–11 s | “Out of reach” could sound like an escape. The longer take clearly says which protection the ships lost. | Restore the loss of air cover. Animate the ship continuing after the planes leave. |
| Short 12–15 s | Both independently mistook the isolated crack for a possible gunshot. Neither could reliably pick the quieter version by ear. | Keep the words “ice cracks” and rebuild the sound as a spreading fracture. |
| Short 20–26 s | The score clears for “What actually floated?” The 60-foot answer lands after a runway nearly 2,000 feet long. | Keep the scale reversal and give the answer its own view. |
| Short 27–35 s | “Ordinary lake ice” seemed to contradict the wood pulp demonstration. One listener heard “steel” as “still.” | Say what the model tested. The longer read says “a steel ship.” |
| Ending | The resonant change at the dive helped separate the two periods. The words “the model’s cooling pipes” made the discovery more specific. | Check the earlier elbow and the wreck at the same viewing size. Keep the end on the pipes. |

## Rebuild the fracture

K4 and T8 really were different. In the 300 ms starting at 13.0 seconds, the left-or-right peak in the unencoded master was −7.62 dBFS on T8 and −11.44 dBFS on K4. Lowering the peak still left the same abrupt attack.

Seven procedural alternatives followed. The early high notes sounded like a bell. A third version and a revision sounded more brittle but still had a clatter. The final group shortened the high resonances and let the bench respond to the split. The chosen trial uses short clusters of noise, small bright fractures moving left and right, and a lower response from the wood. The [sound source](../episodes/habakkuk/edit/foley.py) gives the fracture and the following sequence separate random seeds. Changes to an individual ice chip now leave the fibres alone.

The [score](../episodes/habakkuk/edit/score.py) reaches its first dip halfway between the deck arrival and the wave. Two trial 45-second clocks exposed out-of-order level changes in the crossing, the cold interior and the lead-in to the wave. Both trial clocks and the long clock now traverse the envelopes in order. Shortening a shot can also crowd individual notes, which calls for another listen.

## Full-length comparison print

The new print uses the G1 reading, a local breath correction after “planned,” a quieter bed beneath the project name and the new ice sound. The original 24 kHz dry track holds 1,562,880 samples. The 57-second master at 48 kHz holds 2,736,000 samples per channel. The dialogue stays at its recorded speed. The [pause edits](../episodes/habakkuk/voice/edits.json) account for the difference.

Two prints on the production installation yielded the same bytes for the bus and each individual track. The first attempt matched every decoded sample but a changing date in a WAV peak chunk affected the file checksums. Keeping the floating-point stems without that optional timestamp fixed the difference. These five signatures describe this print only.

| File | SHA-256 |
|---|---|
| `master.wav` | `5a8f23aed91a768ecf1f53ee7d064687fbfe00aeb2cdd4a44ea988e9f7e70015` |
| `foley.wav` | `1549a019d38a1c5ec7a585eb4b72f515fa16122156b6f8ca11599e263eefcda1` |
| `score.wav` | `e8b48afb3d35b8c11214b61ed570455e485e00ccee5da74feca2428016e2c3d8` |
| `dialogue.wav` | `94859f96500ec52a5d993bda6f1f9846f0dbfc8e7b0c1503983bddd3702b7ee7` |
| `wire.wav` | `77e494fadc1e8ad29fe8ed10e175ee5477372a97113d49aa4c7e4ed096be4dbc` |

The unencoded bus measured −15.58 LUFS integrated and −1.73 dBTP with fourfold oversampling. Check the compressed film separately after the [cut](../docs/FINISH.md).
