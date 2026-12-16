# Match audience retention to an edit

Open the offline page to answer a specific question. Did the first fall in viewing start while the aircraft were turning back, while the name of the project was on screen or when the roof appeared? The page can identify what shared the screen. Check audience feedback before attributing a drop to a particular line.

## Inspect the edit first

Keep the master and its sibling `.cut.json` and `.checks.json` files together. Use the source checkout that created the release. Run the [delivery checks](DELIVERY.md) first.

```sh
python -m studio.retention build/Greenwich.mp4 --out build/Greenwich-retention.html
```

Use a new output filename. The page contains small pictures from the checked encode, its SHA-256, shot boundaries, named sound and motion events, and any burned-in captions. It opens directly from disk. It needs no server, login, tracking code or API key. Treat it like the film itself if the story is private.

Click the filmstrip, drag the playhead or use the arrow keys. The blue bars show the time each caption stays on screen. Gold ticks mark events from the episode file. Event names can be shorthand for a score or motion cue. They do not transcribe the narration.

YouTube measures [100 equal parts of a video](https://developers.google.com/youtube/analytics/dimensions#audience-retention). The first point ends at one hundredth of the running time. The end of each interval is exclusive. That gives 0.45 seconds per point for a 45-second film. Each still comes from the frame containing the midpoint. The list includes all shots and cards that overlap any part of that interval, even a fraction of a frame. A word spanning two intervals can appear in both lists. An event on the boundary appears in the second. In the standalone export, both displayed frame numbers start at one. The source frame includes the trim on a shorter edition.

### Use the history review room

In [the full review](HISTORY.md#5-inspect-the-actual-master), **F numbers are zero-based** to match the cut sheet. A local source frame still starts at one. Follow an interval link from the boundary table, or open `Retention.html#i76` for the pilot example. The 76th interval covers 45.0–45.6 seconds. Its picture is F1087. The camera cut at F1084 and the aligned words “be expensive” are in that same interval. Jump to the actual cut in a separate tab. The room keeps the imported report in its original tab.

The view numbers follow the story board, including the camera change inside a clip. Two clips from one continuous move share a view. On the minute, interval 34 includes F487 and interval 49 includes F700, even though its single picture at F698 still shows the previous view. Read the voice tokens as a guide to sound. They include pronunciation spellings such as “pie-crete.” Use the captions to check the published spelling. An interval with no aligned word can still contain sound.

Use the [review player](../review/README.md) to check actual motion and voices on either side of a change. The 100 samples cannot establish exact viewer exit frames.

## Bring in one report

This step applies only to a published video with a report from the channel owner. The template shows no viewing figures before import.

1. Record which local master was uploaded, its SHA-256, the YouTube video ID, the query window and any traffic filter. A change in the uploaded edit or a platform trim needs its own timing map.
2. Export the original JSON from an authorized [YouTube Analytics channel retention report](https://developers.google.com/youtube/analytics/channel_reports#audience-retention). Use the query below with real dates and a single ID. Omit other filters. To inspect just organic traffic, append `;audienceType==ORGANIC` to the video filter and select **Organic** when importing.
3. Choose **Import report**. Select the JSON, enter the upload ID and dates, verify the cut, confirm and apply. The raw rows carry no proof that this exact file was uploaded. The confirmation is a human check.
4. To keep the result, choose **Save linked report**. This writes just the movie hash, ratios and report details. Opening that file later restores the window and filters, locked to the same bytes. A different grade, encode or caption edition has a different hash even if running times match. An invalid import leaves the last good view in place. Clear the data or close the tab to forget the session.

```text
ids=channel==MINE
startDate=YYYY-MM-DD
endDate=YYYY-MM-DD
filters=video==VIDEO_ID
dimensions=elapsedVideoTimeRatio
metrics=audienceWatchRatio
```

The importer reads `columnHeaders` and `rows`. It finds the two columns by name and orders all 100 distinct interval ends from 0.01 through 1.00. It rejects missing, repeated or malformed observations. Do not invent points if the report is unavailable or incomplete. Keep private reports out of source control. Never include an access token or a raw API request in the file.

## Decide what to change

| Editorial question | What to inspect | What to try next |
|---|---|---|
| Did viewers get past the opening? | Record **Stayed to watch**, engaged views and traffic source in Studio. | Compare a first frame that shows the ice with one that reveals it after the aircraft. Keep the line and level identical in a private screen. |
| Could the viewer explain the turn? | Inspect the two intervals before and after a drop at the roof. Ask what existed at full scale. | Move “test model” earlier or add an object for scale. Change one thing at a time. |
| Did a detail merit a replay? | Look for repeated viewing near the number, cutaway or wreck. Play the same passage on mute. | Check whether the line was rewarding, too fast to read or ambiguous. Collect unaided answers before repeating the explanation. |

**Audience watch ratio** divides views of that part by total video views. Repeat viewing can put it above 100%. The display shows differences in percentage points, calculated before rounding. Largest rise and drop jump to the later interval of the pair. The first occurrence wins a tie. A spike can indicate confusion as well as interest. [YouTube’s guide to key moments](https://support.google.com/youtube/answer/9314415) explains both readings.

For Shorts, keep [Stayed to watch and engaged views](https://support.google.com/youtube/answer/12220281?hl=en) separate from plays and the within-video curve. Compare similar audiences, upload ages and story lengths. Log the hypothesis, dates, count, alternative explanations, change and follow-up evidence in the episode review. A comparison across unrelated public posts cannot isolate the effect of a caption.
