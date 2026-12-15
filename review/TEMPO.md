# Where the extra six seconds went

Two independent model reviewers watched the picture and voice tracks of two edits in opposite orders. Each made a first pass before seeing the other. These were unscored timing studies, using some retimed silent preview footage and new 3D studies. The tests can identify confusing edits. They cannot measure audience retention. The narrator and wording changed together, so this comparison cannot isolate the effect of runtime alone.

| Board | Length | What changed |
|---|---:|---|
| N4 | 45.42 s | A convoy sails beyond air cover. A floating runway could fill the gap. The model and cost are explained very briefly. |
| G3 | 51.25 s | Two planes turn away as the miniature ship continues. A runway is placed where the ship has been left alone. The Canadian test and projected cost have more time. |

### What people could follow

Both reviewers preferred the G3 story. The line “The planes turned back. The ships kept going.” at 10.9–14 s made the location of a proposed runway intelligible. One preferred the N4 performance. The other found G3 more convincing. Both heard a distracting breath and a second ending in the long pause around 44–45 s.

| Problem | Evidence in the two cuts | Next test |
|---|---|---|
| What was ice for? | G3 resolved the geographic gap at 16.7 s. A viewer wanted to know why Britain turned to ice at all. | Set up the hope of a cheap structure. Pay it off with the Canadian estimate comparing steel. |
| Why does the model look like a cabin? | In both edits the low roof at 28–37 s was hard to connect to a runway. | Name the test model at the cut to the lake. Match the roof exterior to pipes inside. State ordinary lake ice. |
| Did the full-size ship sail? | “The ship cost too much” in N4 sounded like a bill. “The full-size ship would cost too much” in G3 was clearer, but a reviewer still had to infer the outcome. | Say the carrier was never built. Distinguish the estimate from an actual cost. |
| Does the ending pay off? | The clean elbow and corroded elbow were understood. Switching from pipes to ducts in G3 lost some of the connection. | Use “pipes” twice and keep the interval between cancellation and the lake short. |

### Reusable screen

Start with the full read and a tighter version. Give an editor the entire sequence in each order. Ask for a retelling, an exit point and the first visual detail that had to be inferred. Keep the useful explanation, then remove pauses, repeated nouns and transitions that do no work. Repeat the check with the final narration. Review the last five seconds in isolation and coming directly after the apparent resolution.

## Three cuts with the same pictures

The tenth screening used 540 × 960 proofs from the 15 animated shots. Three independent GPT-6.3 Astra reviewers were given neutral file labels and no scripts. One heard G4 first, one listened in the order N9, H3, G4, and one saw a **silent** N9, G4, H3 sequence at 224 pixels wide, sampling 1.5 frames per second. The first reviewer's player initially returned two G4 sections out of order. That reviewer replayed G4 in sequence. This was an editorial diagnostic. The three voice performances and text also differ, and the results provide no estimate of views or audience retention.

| Proof | Cut | What worked | What held it back |
| --- | --- | --- | --- |
| N9 | 45.00 s | Cold silent recall included the two dimensions, the Canadian lake, ordinary ice and the final discovery. | The roof appeared to be afloat decades later. Two intakes sounded conspicuous, and the break competed with “cracks.” |
| G4 | 49.42 s | Both picture reviewers chose it. A low musical pause led into the roof and rowboat. The change from a 2,000-foot runway to a 60-foot model was retained. The cooling explanation was short enough to follow and long enough to recognize the pipes at the end. | Inhales on either side of “Decades later” stood out. A reviewer wanted to know why the initial saving might disappear when building at scale. |
| H3 | 57.00 s | The sound reviewer chose it for delivery and balance. Separate sentences about the planes and ships explained the need for air cover. | The map and the longer explanation of the cooling system gave both picture reviewers time to lose interest. |

**Changes from this screening.** On N9 we moved the dive from frame 990 to 978. At 24 fps, picture and caption now arrive together at 40.75 seconds. The wind must clear before the dive and the roof creak must be heard above water. [The revised release envelope](../episodes/habakkuk/edit/foley.py) fits a 29-frame roof view while preserving all five WAVs of H3. The ice break lost about 2 dB during the spoken word. On G4 we lowered three intakes and gave the final line 130 ms more space after “later.” We retained the change from “The model’s ice melted” above water to “Decades later” on the lake bed. Both revisions passed the caption comparison on every proof frame.

<details><summary>Screening copies with sound, SHA-256</summary>

```text
0fe5369e9de0d22c0f777bd590a0c0b65224d460c47aeda6fd7a92e8454e59f7  N9
a5b52dcdfc49deea3b04526a98d5fc7c87c29e9f44bdacd7bdaae39150cc3c2d  G4
1fd4824e8b061a2442c03954a2d3a414a6d6d2099ace7b9289613818188e2d9c  H3
```

</details>
