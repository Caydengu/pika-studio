"""What actually floated? A short director's field guide illustrated from the release."""

import argparse
from press import content_id
from pathlib import Path

import numpy as np

from press import Book, W, H, M, CW, INK, RUST, OCEAN, EGG, SLATE, RELEASE, reference_images

KEYS = {1, 104, 137, 225, 286, 380, 430, 538, 590, 652, 668, 887, 1087, 1176, 1380}
KUNDEL = "https://x.com/dkundel/status/2131522632688291959"
FERN = "https://www.youtube.com/watch?v=PmtFtWVrxFE&t=692s"
LANGLEY = "https://doi.org/10.7202/800233ar"
PERUTZ = "https://doi.org/10.3189/S0022143000007796"
PRINT = "https://commons.wikimedia.org/wiki/File:G2411_troopship_convoy_1942.jpg"
NAVY = "https://www.history.navy.mil/our-collections/photography/numerical-list-of-images/nara-series/80-g/80-G-00001/80-G-2411.html"
HISTORY = "episodes/habakkuk/source/NOTES.md"


def opening(b, proof=False):
    b.start("What actually floated?", dark=True)
    b.art("North", 0, 0, W, H, (0.5, 0.19))
    b.text("PIKA STUDIO", M, 52, "Bold", 18, INK, track=2.3)
    b.text(
        "PREVIEW    /    01" if proof else "FIELD NOTES     /     01",
        W - M,
        52,
        "Bold",
        14,
        INK,
        track=1.65,
        align="right",
    )
    b.line(M, 70, W - M, 70, INK, 0.9)
    b.cap("Unbuilt proposal   /   3D illustration", M, 101, INK)
    b.text("What actually", M - 2, 670, "Display", 84, EGG)
    b.text("floated?", M - 2, 751, "Display", 84, EGG)
    b.text("Directing Project Habakkuk", M + 2, 815, "Bold", 24, EGG)
    b.text("A field guide to the historical short", M + 2, 845, "Text", 19, EGG)
    b.link(2, (0, 0, W, H))

    b.start("Where to begin", "The production")
    b.heading("One story, two objects", 126, 56)
    b.par(
        "One was a plan for a floating runway nearly 2,000 feet long. The other looked like a boathouse. Only the second ever touched water.",
        M,
        181,
        CW,
        face="Book",
        size=24,
        leading=31,
        last=250,
    )
    b.art("Atlantic", 0, 276, W, 328, (0.5, 0.55))
    b.text(
        "A proposed carrier in the North Atlantic. All details of this view are imagined.",
        M,
        628,
        "Text",
        15.6,
        SLATE,
        width=CW,
    )
    b.cap("In the editing room", M, 678)
    for i, (n, section) in enumerate(
        [
            (3, "Build the opening"),
            (6, "Direct the reveal"),
            (10, "Look for weight"),
            (12, "Record and typeset"),
            (14, "Test the cut"),
            (15, "Start the next story"),
        ]
    ):
        x = M + 322 * (i // 3)
        y = 714 + 37 * (i % 3)
        b.text(f"{n:02}", x, y, "Bold", 17, RUST)
        b.text(section, x + 37, y, "Book", 20, width=254, href=n)
    b.foot(
        "Rehearsal edition" if proof else "Watch the film",
        "docs/ALTERNATES.md" if proof else RELEASE,
        "Historical notes",
        HISTORY,
    )

    b.start("Open on an impossibility", "Direction   /   The hook")
    b.heading("Open on an impossibility", 123, 51)
    b.par(
        "“How far did Britain get\nwith an aircraft carrier… made of ice?”",
        M,
        175,
        CW,
        face="Book",
        size=24,
        leading=28,
        last=209,
    )
    for k, (frame, t, idea) in enumerate(
        [
            (1, "0.04 s", "Give us a runway."),
            (104, "4.33 s", "Show its edge."),
            (137, "5.71 s", "Bring in evidence."),
        ]
    ):
        x = M + k * 212
        b.art(frame, x, 242, 200, 355.56)
        b.text(t, x, 623, "Bold", 15, b.accent)
        b.text(idea, x, 650, "Bold", 19, width=201)
    b.par(
        "The plane gives the deck a familiar scale. A lower angle exposes a wall of ice just as the narrator names it. The very next cut puts a real photograph on a chart.",
        M,
        696,
        CW,
        last=754,
    )
    b.par(
        "Try it on mute. Which of these three images could you find in an archive?",
        M,
        790,
        CW,
        face="Book",
        size=18.5,
        leading=23,
        last=822,
    )
    b.foot("Opening comparison", "docs/FIRST_LOOK.md", "Watching fern", "research/channels/fern.md")

    b.start("The photograph", "Evidence   /   February 1942", True)
    b.heading("Put a date on the picture", 123, 49)
    b.art("Print", M, 160, CW, 408.13)
    b.text(
        "Convoy out of Brooklyn, New York. Official U.S. Navy photograph 80-G-2411.",
        M,
        594,
        "Bold",
        16.5,
        width=CW,
    )
    b.text(
        "U.S. National Archives, via Wikimedia Commons. The scan’s later caption is cropped.",
        M,
        616,
        "Text",
        15.4,
        b.sub,
        width=CW,
    )
    b.par(
        "The ships at sea are real. We added the map, paper mount, lighting and camera move. A different source tells us how far the planes could follow them.",
        M,
        665,
        CW,
        last=720,
    )
    b.par(
        "Keep the catalogue number beside the shot. Credit the source and record the crop. Leave out the destination and exact sailing date. Both are uncertain.",
        M,
        757,
        CW,
        last=815,
    )
    b.foot("Catalogue", NAVY, "Source scan", PRINT)


def story(b):
    b.start("Return to the chart", "Direction   /   The chart", True, OCEAN)
    b.heading("Why build it there?", 123, 54)
    b.par(
        "Keep one ship on screen long enough for the viewer to miss the planes.",
        M,
        169,
        CW,
        size=20.4,
        leading=24,
        last=200,
    )
    for k, (frame, t, idea) in enumerate(
        [
            (225, "9.38 s", "The planes turn."),
            (286, "11.92 s", "The ship goes on."),
            (1087, "45.29 s", "A plane returns."),
        ]
    ):
        x = M + k * 212
        b.art(frame, x, 224, 200, 355.56)
        b.text(t, x, 605, "Bold", 15, b.accent)
        b.text(idea, x, 631, "Bold", 19, width=201)
    b.par(
        "Some Atlantic convoys sailed beyond the reach of planes from shore. The gap varied with weather, range and available aircraft. We let the moving pieces show the separation and left the boundary off the map.",
        M,
        675,
        CW,
        last=754,
    )
    b.par(
        "Draw this twice. Keep the little ship in the second drawing. Change only what can reach it.",
        M,
        786,
        CW,
        face="Book",
        size=18.5,
        leading=23,
        last=823,
    )
    b.foot(
        "RCAF history, pp. 516-517",
        "https://www.canada.ca/content/dam/themes/defence/caf/militaryhistory/dhh/popular/creation-national-air-force-4.pdf#page=89",
        "Building the chart",
        "episodes/habakkuk/scenes/chart.py",
    )

    b.start("Two blocks, one camera", "Direction   /   Materials")
    b.heading("Two blocks, one camera", 121, 52)
    b.art(380, M, 155, 303, 538.67)
    b.art(430, 369, 155, 303, 538.67)
    b.text("15.83 s     Ordinary ice", M, 722, "Bold", 17.5, width=303)
    b.text("17.92 s     Ice with wood pulp", 369, 722, "Bold", 17.5, width=303)
    b.par(
        "The crack and the fibres are the point of the cut. Keep the bench, the light and the shape familiar. Perutz describes the material tests. Our two pictures illustrate the difference.",
        M,
        765,
        CW,
        last=821,
    )
    b.foot("Perutz, 1948", PERUTZ, "Material study", "docs/DIRECTOR.md")

    b.start("When should the plane enter?", "Editing   /   The name")
    b.heading("Can the plane wait?", 123, 54)
    b.art(538, M, 158, 309, 549.33)
    x = 387
    b.cap("Two tests at 24 fps", x, 181)
    b.par(
        "Try bringing the plane in as the narrator asks “The plan?” Now let the question finish first.",
        x,
        222,
        285,
        size=19.5,
        leading=25,
        last=323,
    )
    b.line(x, 337, 672, 337, b.fade, 0.65)
    b.text("Earlier", x, 376, "Bold", 21, b.accent)
    b.par(
        "The picture changes during “plan.” The name comes six frames later. Readers have to look back down.",
        x,
        407,
        285,
        size=18.5,
        leading=23.5,
        last=511,
    )
    b.line(x, 518, 672, 518, b.fade, 0.65)
    b.text("Selected", x, 557, "Bold", 21, b.accent)
    b.par(
        "Keep the close-up through the word. About four frames later, put the name and aircraft on screen together.",
        x,
        588,
        285,
        size=18.5,
        leading=23.5,
        last=703,
    )
    b.par(
        "All three independent AI reviewers preferred the second timing. Several pauses and sound cues also changed. Real viewers may respond differently.",
        M,
        759,
        CW,
        last=815,
    )
    b.foot(
        "Blind comparison log",
        "review/TEMPO.md#when-should-the-plane-enter",
        "Timing rules",
        "docs/CUES.md",
    )

    b.start("A change of scale", "Editing   /   The reveal", True)
    b.heading("Keep the near corner", 123, 55)
    b.art(652, M, 155, 303, 538.67)
    b.art(668, 369, 155, 303, 538.67)
    b.text("27.17 s     Atlantic proposal", M, 722, "Bold", 17.5, width=303)
    b.text("27.83 s     First view of the test", 369, 722, "Bold", 17.5, width=303)
    b.par(
        "Hold the angle while the scale changes. On the right, the small boat gives away the size of the roof. The 60-foot experiment tested refrigeration. The full carrier was never built.",
        M,
        765,
        CW,
        last=821,
    )
    b.foot("Langley, pp. 121-125", LANGLEY, "The two dimensions", HISTORY)


def texture(b):
    b.start("Follow one bend in a pipe", "Evidence   /   The return", True, OCEAN)
    b.heading("Follow one bend in a pipe", 122, 49)
    b.art(887, 65, 155, 278, 494.22)
    b.art(1380, 377, 155, 278, 494.22)
    b.text("36.96 s     Inside the test", 65, 679, "Bold", 17.2, b.accent, width=278)
    b.text("57.50 s     Return underwater", 377, 679, "Bold", 17.2, b.accent, width=278)
    b.par(
        "The lab tested pykrete. The crew in Canada cooled ordinary lake ice, according to the construction account in Langley’s study.",
        M,
        723,
        CW,
        size=18.8,
        leading=22.5,
        last=748,
    )
    b.par(
        "Divers found ductwork among the timbers. We staged the bend and light to help viewers recognise the pipe after twenty seconds away.",
        M,
        784,
        CW,
        size=18.8,
        leading=22.5,
        last=817,
    )
    b.foot(
        "Langley, pp. 123-129",
        LANGLEY,
        "Conflicting accounts",
        HISTORY + "#two-experiments-ran-in-parallel",
    )

    b.start("Where water meets ice", "Craft   /   Contact")
    b.heading("Where water meets ice", 122, 53)
    b.art("Alongside", 0, 159, W, 353)
    b.text(
        "Proposed carrier. The exposed ice is an artistic choice to make the premise visible.",
        M,
        538,
        "Text",
        15.9,
        SLATE,
        width=CW,
    )
    for x, label, body in [
        (
            M,
            "The missed beat",
            "A wave struck the side. The spray appeared on time, but the water just beneath it went dark. It looked as if the wave had left no trace.",
        ),
        (
            370,
            "The repair",
            "Store the last few seconds of wave motion. Let foam leave the wall after an impact. Between hits, the water needs to go dark again.",
        ),
    ]:
        b.cap(label, x, 593)
        b.par(body, x, 631, 301, size=18.6, leading=23.6, last=745)
    b.par(
        "Check the same impact from the deck and the water. Scrub backwards. Does the trace still follow the wave?",
        M,
        783,
        CW,
        face="Book",
        size=18.8,
        leading=23.5,
        last=819,
    )
    b.foot(
        "Before and after",
        "review/DECK.md#two-kinds-of-foam",
        "Kevin Ngo’s surface studies",
        "research/CRAFT.md",
    )

    b.start("A shift on the deck", "Craft   /   Human scale", True)
    b.heading("A shift on the deck", 123, 55)
    b.art("Handover", M, 157, CW, 320, (0.5, 0.67))
    b.text(
        "An imagined handover. The two workers, aircraft and cargo are staging decisions.",
        M,
        503,
        "Text",
        15.7,
        b.sub,
        width=CW,
    )
    b.text("Watch the bag.", M, 563, "Book", 27)
    b.par(
        "The hand moves first. The bag follows roughly two and a half frames later. Play the walk slowly to catch a sliding boot or a handle that slips out of the fingers.",
        M,
        602,
        CW,
        last=664,
    )
    b.art("Ripple", M, 696, 266, 131, (0.62, 0.65))
    b.cap("Look down", 341, 709)
    b.par(
        "A boot disturbs the wet film. A tyre cuts off the reflected sky. Give the sun one small patch of water to catch.",
        341,
        744,
        329,
        size=17.9,
        leading=22,
        last=818,
    )
    b.foot("The deck study", "review/DECK.md#a-handover", "Lighting in motion", "docs/LIGHT.md")


def sound(b):
    b.start("A pause you can hear", "Sound   /   The voice")
    b.heading("A pause you can hear", 123, 55)
    b.par("“So what actually floated?”", M, 185, CW, size=34, face="Book", last=192)
    b.par(
        "The last syllable ends at about 27.40 seconds. The roof and the first word of the answer arrive together at 27.83. Listen once with your eyes closed.",
        M,
        232,
        CW,
        last=292,
    )
    b.cap("Dialogue only    /    25.6 to 29.6 seconds", M, 346)
    trace = b.voice[25 * 48000 + 28800 : 29 * 48000 + 28800]
    peaks = np.abs(trace).reshape(800, 240, 2).max(axis=(1, 2))
    peak = float(peaks.max())
    if not peak:
        raise ValueError("Empty dialogue")
    end = M + CW * (27.3967 - 25.6) / 4
    cut = M + CW * (668 / 24 - 25.6) / 4
    b.rect(end, 382, cut - end, 119, "#F6DFC1")
    b.line(M, 441.5, W - M, 441.5, b.fade, 0.65)
    for i, value in enumerate(peaks):
        x = M + (i + 0.5) * CW / 800
        half = float(value) * 51 / peak
        if half > 0.23:
            b.line(x, 441.5 - half, x, 441.5 + half, INK, 0.57)
    b.line(end, 382, end, 501, RUST, 0.95)
    b.line(cut, 382, cut, 501, RUST, 0.95)
    b.text("0.44 s", (end + cut) / 2, 374, "Bold", 16.2, RUST, align="center")
    b.text("“floated?” ends", end - 2, 526, "Bold", 16, b.accent, align="right")
    b.text("Cut to the roof", cut + 2, 526, "Bold", 16, b.accent)
    b.text(
        "Peak level in each five-millisecond interval. Word boundaries are estimates.",
        M,
        570,
        "Text",
        15.5,
        SLATE,
        width=CW,
    )
    b.cap("Direction for a new take", M, 624)
    b.par(
        "Tell one friend what you found. Let the big number take its time. Ask the question as if you really want to know. Picture the roof before you answer.",
        M,
        662,
        CW,
        face="Book",
        size=21,
        leading=26,
        last=731,
    )
    b.par(
        "Use the dry narration first. Then add the score and listen again in mono. Protect the last consonant in each answer.",
        M,
        784,
        CW,
        size=18.6,
        leading=23.8,
        last=821,
    )
    b.foot(
        "Local voice audition",
        "docs/LOCAL_VOICE.md",
        "Timing and word ends",
        "docs/CUES.md#keep-the-answer-behind-the-cut",
    )

    b.start("Type at arm’s length", "Graphics   /   The phone")
    b.heading("Type at arm’s length", 123, 54)
    b.art(590, M, 156, 330, 586.67)
    x = 411
    for y, title, body in [
        (
            188,
            "Name the evidence",
            "“Proposal in 3D” stays in the same place as the camera moves. The viewer can see what kind of picture this is.",
        ),
        (
            390,
            "Let one line measure",
            "A gold line follows the runway. The length appears once, in the caption. Keep “nearly” with the number.",
        ),
        (
            598,
            "Read the phrase",
            "Source Sans 3 at 77 pixels on a 1080-pixel frame. Set the weight to 655. If a line is too long, change the break.",
        ),
    ]:
        b.cap(title, x, y)
        b.par(body, x, y + 39, 259, size=18.4, leading=23.1, last=y + 159)
    b.par(
        "Watch at a quarter of the width with the sound off. Can a reader follow the deck, read the number and still see the line?",
        M,
        784,
        CW,
        size=18.6,
        leading=23.8,
        last=821,
    )
    b.foot("Runway projection", "docs/MEASUREMENT.md", "Phone proof", "docs/TYPEPROOF.md")


def end(b, proof=False):
    b.start("Watch it cold", "Review   /   Audience", True)
    b.heading("Watch it cold", 123, 59)
    b.par(
        "Give each reviewer one job. Hold back the script and the title until they have told the story in their own words.",
        M,
        177,
        CW,
        face="Book",
        size=22.5,
        leading=29,
        last=242,
    )
    b.art(1176, M, 269, 237, 421.33)
    x = 315
    for y, label, prompt in [
        (
            286,
            "Picture only",
            "What actually floated? Name the first moment you could tell which pictures were imagined.",
        ),
        (
            432,
            "Sound only",
            "Where did you think you were at the end? Which sound told you? Was there a word you had to guess?",
        ),
        (
            598,
            "Picture and sound",
            "When did you think the film was over? Tell me the last thing you remember seeing.",
        ),
    ]:
        b.cap(label, x, y)
        b.par(prompt, x, y + 35, 354, size=18.5, leading=23.4, last=y + 115 if y != 432 else 560)
    b.par(
        "Log a time, one problem and one change. Play the same passage in both orders. Save the losing cut and the reason. Check audience retention on the exact cut you publish.",
        M,
        758,
        CW,
        last=820,
    )
    b.foot("Review player", "review/README.md", "Read audience retention", "docs/RETENTION.md")

    b.start("The next story", "Workflow   /   A new film")
    b.heading("The next story", 123, 59)
    b.par(
        "In 1999 a lighthouse travelled 2,900 feet. How do you keep a stationary landmark recognisable while the ground changes under it?",
        M,
        176,
        CW,
        face="Book",
        size=22,
        leading=27,
        last=236,
    )
    for y, label, prompt in [
        (
            289,
            "Pitch",
            "Read the Cape Hatteras field notes. Give me two openings with the same last image. Identify one false impression each opening could create.",
        ),
        (
            422,
            "Evidence",
            "Check what the distance measures. Mark the start and finish on a plan. Separate the length of the move from the distance to the sea.",
        ),
        (
            548,
            "Motion",
            "Lock the lighthouse in the frame. Let the old site move past it. Now try a fixed viewpoint on the ground. Compare both moves with the same narration.",
        ),
    ]:
        b.cap(label, M, y)
        b.par(prompt, M, y + 33, CW, size=19, leading=24, last=y + 90)
    b.line(M, 661, W - M, 661, b.fade, 0.7)
    b.cap("After setup, from the repository", M, 699)
    for i, cmd in enumerate(
        [
            "python -m studio.start create hatteras examples/hatteras/brief.json",
            "python -m studio --episode hatteras plan",
            "python -m studio --episode hatteras evidence --story",
        ]
    ):
        b.text(cmd, M, 738 + 29 * i, "Bold", 18.1, INK, width=CW)
    b.foot(
        "Worked brief",
        "docs/START.md",
        "National Park Service",
        "https://www.nps.gov/caha/learn/historyculture/movingthelighthouse.htm",
    )

    b.start("The screening shelf", "Further viewing   /   Credits")
    b.heading("The screening shelf", 123, 55)
    b.par(
        "Select an underlined name to study the original. The notes in the repository say which passages we could see or hear.",
        M,
        171,
        CW,
        size=19.3,
        leading=25,
        last=204,
    )
    items = [
        (
            "Dominik Kundel",
            KUNDEL,
            "Follow the rainy wheel into the interface. The image changes size and purpose. Try that with a runway and a roof.",
            "Launch study",
            "research/DIRECTION.md",
        ),
        (
            "fern",
            FERN,
            "At about 11:32, a reconstructed interview gives way to a real face. Notice how posture prepares the change of medium.",
            "Viewing notes",
            "research/channels/fern.md",
        ),
        (
            "Sharif Shameem",
            "https://x.com/sharifshameem/status/2131470229683548483",
            "In the Sutro Baths film, follow the foam after the slide empties. Give your own scene a trace of the last action.",
            "Archive exercise",
            "research/SUTRO.md",
        ),
        (
            "Kevin Ngo",
            "https://x.com/kevin_t_ngo/status/2132492085748265166",
            "At about 0:48, check the contact between boat and water. Compare the motion of the hull with the waves.",
            "Surface studies",
            "research/CRAFT.md",
        ),
        (
            "Wood",
            "https://x.com/woodxbt/status/2132507125611893195",
            "Turn a broad creative request into a small trial with a clear way to decide. Keep the test playable.",
            "Worked prompts",
            "docs/DIRECTOR.md",
        ),
    ]
    for i, (author, href, note, label, ref) in enumerate(items):
        y = 245 + i * 94
        b.line(M, y, W - M, y, b.fade, 0.6)
        b.text(author, M, y + 32, "Bold", 20, b.ink, href=href, under=True, width=174)
        b.text(label, M, y + 63, "Text", 16.5, b.accent, href=ref, under=True, width=174)
        b.par(note, 235, y + 26, 437, size=17.25, leading=21.7, last=y + 78)
    b.line(M, 716, W - M, 716, b.fade, 0.6)
    b.par(
        "Project Habakkuk   /   58.04 seconds at 24 fps. Pika Studio created the 3D illustrations, reconstructions, music and synthetic narration with AI assistance. Photograph on pages 3 and 4 courtesy of the U.S. National Archives, via Wikimedia Commons. Type in Source Serif 4 and Source Sans 3.",
        M,
        750,
        CW,
        size=16.5,
        leading=20.8,
        last=824,
    )
    b.foot(
        "Production files",
        "README.md" if proof else RELEASE,
        "Full reference library",
        "research/README.md",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, help="Folder with the released media")
    p.add_argument("output", type=Path, help="New PDF")
    p.add_argument(
        "--proof",
        action="store_true",
        help="Identify the rehearsal and keep links on the production pages",
    )
    args = p.parse_args()
    if args.output.suffix.lower() != ".pdf" or args.output.exists():
        raise ValueError("Choose a new PDF path")
    pictures, voice, receipts, inputs = reference_images(args.folder, KEYS, args.proof)
    book = Book(pictures, voice)
    opening(book, args.proof)
    story(book)
    texture(book)
    sound(book)
    end(book, args.proof)
    if receipts != {p.name: content_id(p) for p in inputs}:
        raise ValueError("Media changed during production")
    book.save(args.output)
    print(len(book.titles), "pages", len(book.stats), "pictures", args.output)
    for name, digest in receipts.items():
        print(digest, name)


if __name__ == "__main__":
    main()
