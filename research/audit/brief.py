"""Build the eight-page decision brief from the checked pilot stills and the audit register."""

import argparse
from hashlib import sha256
from base64 import b64decode
from io import BytesIO
from pathlib import Path

from fontTools.ttLib import TTFont as VariableFont
from fontTools.varLib.instancer import instantiateVariableFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from . import inventory, publish

ROOT = publish.ROOT
REPO = publish.REMOTE
W, H = 596, 842
M = 40
WIDTH = W - 2 * M
PAPER = "#F9F8F3"
INK = "#132E34"
DIM = "#425D60"
GREEN = "#006B5C"
MID = "#498D84"
SOFT = "#E3EFEB"
AMBER = "#F3BD7D"
RUST = "#934622"
MIST = "#BDD4CF"
RULE = "#C8D6D0"


def fonts():
    for name, src, weight in [
        ("Body", "SourceSans3.ttf", 400),
        ("Bold", "SourceSans3.ttf", 650),
        ("Display", "source-serif/SourceSerif4.ttf", 510),
    ]:
        if name in pdfmetrics.getRegisteredFontNames():
            continue
        var = VariableFont(ROOT / "assets/fonts" / src, recalcTimestamp=False)
        axes = {"wght": weight}
        if name == "Display":
            axes["opsz"] = 36
        f = instantiateVariableFont(var, axes)
        f["name"].setName("Study" + name, 6, 3, 1, 0x409)
        temp = BytesIO()
        f.recalcTimestamp = False
        f.save(temp)
        temp.seek(0)
        pdfmetrics.registerFont(TTFont(name, temp))


def width(text, font, size):
    return pdfmetrics.stringWidth(text, font, size)


def note(name):
    return REPO + "research/audit/" + name + ".md"


def guide(name):
    return REPO + "docs/" + name + ".md"


class Sheet:
    def __init__(self, canvas):
        self.c = canvas
        self.number = 0
        self.frames = publish.samples(None)

    def rect(self, x, y, w, h, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - y - h, w, h, fill=1, stroke=0)

    def text(self, x, y, string, size=12, font="Body", color=INK, *, limit=None):
        if limit is not None and width(string, font, size) > limit + 0.1:
            raise ValueError(f"Page {self.number} · long line {string}")
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        self.c.drawString(x, H - y, string)

    def paragraph(self, x, y, w, string, size=12.6, leading=16.4, font="Body", color=INK, *, rows=6):
        lines = []
        line = ""
        for token in string.split():
            joined = (line + " " + token).lstrip()
            if width(joined, font, size) > w and line:
                lines.append(line)
                line = token
            else:
                line = joined
        lines.append(line)
        if len(lines) > rows:
            raise ValueError(
                f"Page {self.number} needs {len(lines)} lines at {y}, have {rows} · {string}"
            )
        for n, line in enumerate(lines):
            self.text(x, y + n * leading, line, size, font, color, limit=w)
        return y + len(lines) * leading

    def link(self, x, y, title, url, *, color=GREEN, size=10.8):
        self.text(x, y, title, size, "Bold", color)
        w = width(title, "Bold", size)
        self.rect(x, y + 2, w, 0.62, color)
        self.c.linkURL(url, (x, H - y - 4, x + w, H - y + size), relative=0, thickness=0)
        return x + w

    def image(self, source, x, y, w):
        img = ImageReader(source)
        cx, cy = img.getSize()
        h = cy * w / cx
        self.c.drawImage(img, x, H - y - h, w, h)
        return y + h

    def plate(self, frame, x, y, w, show=False):
        bottom = self.image(BytesIO(b64decode(self.frames[frame])), x, y, w)
        if show:
            key = "outgoing" if frame == 699 else "incoming"
            points = publish.read("../../examples/match_cut/runway.json")[key]
            a, b = [(x + i * w / 432, H - y - j * w / 432) for i, j in points]
            for thickness, color in ((3.5, INK), (1.7, AMBER)):
                self.c.setLineWidth(thickness)
                self.c.setStrokeColor(HexColor(color))
                self.c.line(*a, *b)
            self.c.setLineWidth(0.9)
            self.c.setStrokeColor(HexColor(INK))
            self.c.setFillColor(HexColor("#FFE5AF"))
            for pair in (a, b):
                self.c.circle(*pair, 3.3, stroke=1, fill=1)
        return bottom

    def begin(self, category, *, dark=False):
        self.number += 1
        self.dark = dark
        self.ink = PAPER if dark else INK
        self.accent = AMBER if dark else GREEN
        self.dim = MIST if dark else DIM
        self.line = "#47666A" if dark else RULE
        self.rect(0, 0, W, H, INK if dark else PAPER)
        self.text(M, 40, "PIKA STUDIO     /     FIELD NOTES", 11.5, "Bold", self.ink)
        tag = f"{category.upper()}     /     {self.number:02} "
        self.text(W - M - width(tag, "Bold", 10.6), 40, tag, 10.6, "Bold", self.accent)
        self.rect(M, 54, WIDTH, 0.7, self.line)
        self.c.bookmarkPage(str(self.number))
        self.c.addOutlineEntry(category, str(self.number))

    def end(self, links):
        self.rect(M, 788, WIDTH, 0.8, self.line)
        x = M
        for title, href in links:
            x = self.link(x, 809, title, href, color=self.accent, size=10.2) + 18
        if x > W - M - 12:
            raise ValueError(f"Footer too long · page {self.number}")
        self.text(W - M - 23, 809, f"{self.number} / 8", 10, "Bold", self.dim)
        self.c.showPage()

    def head(self, title, lead):
        self.text(M, 105, title, 33.5, "Display", self.ink, limit=WIDTH)
        self.paragraph(M, 138, WIDTH, lead, 14.2, 18.8, "Body", self.dim, rows=3)

    def row(self, y, label, copy, *, split=148, height=3, size=12.3):
        self.rect(M, y, WIDTH, 0.7, self.line)
        self.text(M, y + 21, label, 12.5, "Bold", self.accent, limit=split - 8)
        self.paragraph(M + split, y + 21, WIDTH - split, copy, size, 15.7, "Body", self.ink, rows=height)

    def block(self, y, h, title, copy):
        self.rect(M, y, WIDTH, h, SOFT)
        self.text(M + 14, y + 22, title, 14.5, "Bold", GREEN, limit=WIDTH - 28)
        self.paragraph(M + 14, y + 43, WIDTH - 28, copy, 12.3, 15.6, rows=int((h - 48) / 15.6) + 1)


def cover(p):
    p.begin("Production audit", dark=True)
    p.text(
        M, 96, "DECEMBER 2026     /     HISTORY SHORTS     /     60 TO 90 SECONDS", 10.8, "Bold", AMBER
    )
    p.text(M, 159, "How to make a history", 45.5, "Display", PAPER, limit=WIDTH)
    p.text(M, 209, "Short feel real", 45.5, "Display", PAPER)
    p.paragraph(
        M,
        250,
        WIDTH,
        "Keep Blender Cycles. Start with the original record, then spend the 3D budget on the one view it cannot give us.",
        17.1,
        22.4,
        "Body",
        PAPER,
        rows=2,
    )
    bottom = p.image(str(ROOT / "review/plates/atlantic.jpg"), M, 301, WIDTH)
    p.paragraph(
        M,
        bottom + 18,
        WIDTH,
        "Project Habakkuk. A Pika Studio reconstruction of the proposed full-size airfield. The real experiment was a model on a Canadian lake.",
        10.8,
        13.2,
        "Body",
        MIST,
        rows=2,
    )
    for i, (value, label) in enumerate(
        [
            ("16", "supplied posts"),
            ("77", "linked projects"),
            ("35", "other projects"),
            ("89", "camera records"),
        ]
    ):
        x = M + i * 131
        p.text(x, 645, value, 35, "Display", PAPER)
        p.text(x, 666, label, 11.8, "Body", MIST)
    p.rect(M, 692, WIDTH, 0.7, p.line)
    p.paragraph(
        M,
        717,
        WIDTH,
        "This review tests the workflow against the approved one-minute pilot. It leaves the released film unchanged. We have no audience retention data for the cut, so the recommendations for attention are hypotheses to test.",
        12.6,
        16.6,
        "Body",
        PAPER,
        rows=3,
    )
    p.end(
        [
            ("Executive findings", note("README")),
            ("Pilot release", "https://github.com/Caydengu/pika-studio/releases/tag/habakkuk-v2"),
            ("New workflow", guide("HISTORY")),
        ]
    )


def match(p):
    p.begin("Direction")
    p.head(
        "What actually floated?",
        "At 29.17 seconds a white line on a proposed runway becomes a roof ridge. The audience can follow the shape as the story changes scale.",
    )
    w = 199
    for i, (frame, label) in enumerate([(699, "Proposal"), (700, "Model reconstruction")]):
        x = M + 49 + i * (w + 20)
        p.plate(frame, x, 185, w, True)
        p.text(x, 557, f"F{frame}   /   {label}", 11.4, "Bold", DIM, limit=w)
    p.paragraph(
        M,
        588,
        WIDTH,
        "The ridge is 98% of the line’s apparent length. Their midpoints are about 4.1% of a frame diagonal apart. These marks measure the image only. The two physical objects were radically different in scale.",
        12.4,
        15.8,
        rows=3,
    )
    p.row(
        648,
        "Time to answer",
        "The narrator’s question ends 0.60 s before the roof appears. The answer caption and the first aligned word land with the new picture.",
    )
    p.row(
        711,
        "Next time",
        "Name the anchor, cue, camera, light, likely failure and inspection before designing the shot. Ask a viewer what existed and what remained a proposal.",
    )
    p.end(
        [
            ("Kundel study", note("POSTS")),
            ("Original post", "https://x.com/dkundel/status/2131522632688291959"),
            ("Frame marks", REPO + "examples/match_cut/runway.json"),
            ("Cut sheet", guide("CUT_SHEET")),
        ]
    )


def timing(p):
    p.begin("Timing")
    p.head(
        "Protect the time to look",
        "The first two views last 2.25 and 2.79 seconds. Four abrupt changes within the second view help explain why the opening can still feel fast.",
    )
    sources = publish.read("signals.json")["sources"]
    for y, key, label, colors in [
        (201, "final", "Habakkuk     /     18 views", (GREEN, MID)),
        (269, "sutro", "Sutro Baths     /     7 views", ("#315274", "#7694AD")),
    ]:
        p.text(M, y, label, 12, "Bold", INK)
        for i, v in enumerate(sources[key]["views"]):
            px = M + v["first"] * WIDTH / 1440
            p.rect(px, y + 10, v["frames"] * WIDTH / 1440 - 1, 22, colors[i % 2])
    for n in range(5):
        p.text(M + n * (WIDTH - 19) / 4, 319, str(n * 15) + " s", 10, "Body", DIM)
    p.paragraph(
        M,
        343,
        WIDTH,
        "Each block is one view. Both studies span 60 s. The pilot has 19 source clips, two continuous joins and an internal change at F487. Twelve views fall between 1.5 and 3 seconds.",
        11.7,
        15.1,
        "Body",
        DIM,
        rows=3,
    )
    p.text(M, 410, "One script, three slots", 23, "Display")
    p.paragraph(
        M,
        437,
        WIDTH,
        "The performance uses 45.86 s, including short gaps. Another 14.14 s covers the lead, tail and 16 pauses of at least half a second. Keep both fixed to compare the choices.",
        12.5,
        16,
        rows=3,
    )
    for y, label, body in [
        (
            490,
            "60 s    /    fits",
            "Use the tighter answer. Keep a short opening question, one hidden detail and a clear payoff.",
        ),
        (
            553,
            "75 s    /    15 s free",
            "Let a second source complicate the first. If a difficult clue needs a longer look, use part of the extra time there.",
        ),
        (
            616,
            "90 s    /    30 s free",
            "Use a second turn only when it changes the conclusion. Test recall before adding dates or more narration.",
        ),
    ]:
        p.row(y, label, body, split=137)
    p.block(
        682,
        89,
        "A useful place to listen again",
        "At F1084 the cost caption remains over the new chart for 17 frames. Ask what the audience thinks was expensive. A caption crossing a cut can be intentional and still misdirect someone.",
    )
    p.end(
        [
            ("Frame study", note("SIGNAL")),
            ("Sound and narration", note("SOUND")),
            ("Reading budget", guide("READ_BUDGET")),
            ("Sutro reference", "https://x.com/sharifshameem/status/2131470229683548483"),
        ]
    )


def archive(p):
    p.begin("Archive desk")
    p.head(
        "What can this picture prove?",
        "The pilot shows a real convoy for 2.67 seconds. The photograph locates a moment in the story. It cannot tell us which ships later went without air cover.",
    )
    record = publish.read("../../examples/catalogue/brooklyn-review.json")
    source = record["source"]
    path = ROOT / "episodes/habakkuk" / source["file"]
    if sha256(path.read_bytes()).hexdigest() != source["sha256"]:
        raise ValueError("Recheck the acquisition")
    bottom = p.image(str(path), M, 187, 304)
    p.paragraph(M, bottom + 15, 304, source["credit"], 10.6, 13.3, "Body", DIM, rows=2)
    p.text(M + 324, 204, "February 1942", 17, "Display")
    p.paragraph(
        M + 324,
        227,
        192,
        "The holding record qualifies the sailing date and destination. Preserve that uncertainty even if a search result gives a precise day.",
        12,
        15.7,
        rows=6,
    )
    p.paragraph(
        M + 324,
        330,
        192,
        "The scan at left is complete. The pilot removed 21 rows of later caption and edge. Its mount, camera movement and lighting are modern.",
        12,
        15.7,
        rows=6,
    )
    p.row(
        461,
        "Find the action",
        "Search the Library of Congress, Wikimedia Commons and Internet Archive. Match the accession, event date, visible action and credit against the institution’s own record.",
    )
    p.row(
        536,
        "Verify the copy",
        "Two uploads citing NARA 80287 list 388.56 and 413.45 s. Verify the actual file and retained frames. Never reuse a timecode merely because a title matches.",
    )
    p.row(
        611,
        "Inspect the crop",
        "In an 1897 Sutro film, a centred portrait crop could separate a swimmer from the splash. Preserve cause and effect. A wide original can be more useful than a full-screen crop.",
    )
    p.block(
        690,
        82,
        "Keep the editorial decision separate",
        "Record the source, rights, credit, date, crop, sound and exact bytes. A search result can become a candidate. Only a reviewed, permitted copy belongs in the edit.",
    )
    p.end(
        [
            ("Navy record", record["holding"]["url"]),
            ("Commons copy", record["leads"][0]["url"]),
            ("Sutro film", "https://www.loc.gov/item/00694313/"),
            ("Archive tests", note("ARCHIVES")),
            ("Copy review", guide("ARCHIVE_DESK")),
        ]
    )


def geometry(p):
    p.begin("Camera")
    p.head(
        "Keep some landmarks in reserve",
        "A camera can fit every marked corner and still miss the next building. Test it against points the artist never used to choose the pose.",
    )
    p.text(M, 229, "0.64 px", 49, "Display", GREEN)
    p.paragraph(
        M + 183,
        202,
        WIDTH - 183,
        "Median improvement with twelve random fit points versus six. Twelve lowered the held-out RMS error in 291 of 385 completed pairs.",
        13.3,
        17.1,
        rows=4,
    )
    p.rect(M, 273, WIDTH, 0.8, RULE)
    p.text(M, 300, "Typical error on reserved points", 18, "Display")
    p.text(
        M,
        323,
        "Median root mean square (RMS) error in pixels. Counts show completed trials out of 445.",
        11.4,
        "Body",
        DIM,
    )
    study = publish.read("cameras.json")["all"]["arms"]
    for i, (key, label) in enumerate(
        [
            ("random6", "6 random"),
            ("random12", "12 random"),
            ("random24", "24 random"),
            ("spread12", "12 far apart"),
            ("lens105", "Same, lens +5%"),
        ]
    ):
        r = study[key]
        y = 353 + i * 29
        p.text(M, y, label, 11.7, "Bold", INK)
        p.rect(M + 111, y - 10, 260, 11, SOFT)
        p.rect(M + 111, y - 10, 260 * r["median_rms"] / 8, 11, GREEN if i < 3 else RUST)
        p.text(M + 389, y, f"{r['median_rms']:.3f} px", 11.3, "Bold")
        p.text(M + 463, y, f"{r['completed']} / 445", 10.4, "Body", DIM)
    p.paragraph(
        M,
        503,
        WIDTH,
        "The gain above is the median difference within matched pairs. The bars summarize every completed solve for that strategy. They have different denominators.",
        11.4,
        14.5,
        "Body",
        DIM,
        rows=3,
    )
    p.row(
        550,
        "Evidence",
        "Three public sets cover 89 cameras and 467,346 image measurements. Five splits per camera leave 16 marks aside. Starting estimates already miss by over five pixels in 35.6% of observations.",
    )
    p.row(
        627,
        "Limits",
        "The data come from shared reconstructions. They barely exercise lens distortion. They cannot establish absolute scale, a physical lens or a minimum number of marks for all photographs.",
    )
    p.row(
        704,
        "Decision",
        "Try twelve or more identifiable corners at different depths when possible. Keep checks at the edges. A source with no reliable scale or lens still needs a clear statement of uncertainty.",
    )
    p.end(
        [
            ("BAL data", "https://grail.cs.washington.edu/projects/bal/"),
            ("Camera study", note("CAMERAS")),
            ("Protocol", REPO + "research/audit/camera_study.py"),
            ("Using the solver", guide("PHOTO_MATCH")),
        ]
    )


def surface(p):
    p.begin("Rendering")
    p.head(
        "Pay for what changes the shot",
        "The three most expensive sequences account for 54.13% of logged full-size frame work. Start there when testing another renderer or a cheaper material treatment.",
    )
    y = 192
    total = 39013.118
    values = [10871.282, 5410.187, 4837.896]
    names = ["Flight", "Pipes", "Print", "Other"]
    colors = [GREEN, MID, RUST, "#A5B8BE"]
    x = M
    for i, value in enumerate(values + [total - sum(values)]):
        w = value * WIDTH / total
        p.rect(x, y, w - 0.9, 24, colors[i])
        x += w
        p.rect(M + i * 129, y + 39, 8, 8, colors[i])
        p.text(M + i * 129 + 13, y + 47, names[i] + f"   {value / total * 100:.1f}%", 11.6, "Bold")
    p.paragraph(
        M,
        265,
        WIDTH,
        "39,013 seconds summed across 1,440 frames at 2160 × 3840. Jobs overlapped. The sum excludes preparation, revisions and post-production.",
        11.6,
        14.8,
        "Body",
        DIM,
        rows=2,
    )
    p.plate(486, M, 310, 125)
    p.plate(487, M + 132, 310, 125)
    p.text(M + 275, 330, "One block, two scales", 18, "Display")
    p.paragraph(
        M + 275,
        356,
        241,
        "The existing cut changes viewpoint inside one clip. Compare the way light catches each fibre before and after the change. Watch the highlights at speed, too.",
        12.5,
        15.5,
        rows=5,
    )
    p.paragraph(
        M + 275,
        450,
        241,
        "For the next hero object, test the closest view before finishing the wide one. A single uniform surface can read as a miniature.",
        12.5,
        15.5,
        rows=5,
    )
    p.text(
        M,
        550,
        "Pilot F486 and F487. The spoken caption carries across the camera change.",
        10.7,
        "Body",
        DIM,
    )
    p.row(
        571,
        "Scale and light",
        "The runway repeats a measured 3 m sample over 10.31 m. Test grain size, normal direction and the reflection beside a known object. A large repeat may still work for broad colour variation.",
    )
    p.row(
        643,
        "Dynamic range",
        "A numerical test preserved 16 chosen values in a half-float EXR. Several merged into white on display. Inspect exposure brackets before grading. Real scene capture still needs a visual trial.",
    )
    p.row(
        713,
        "Engine choice",
        "Keep Cycles as the reference. Test Unreal on a recurring set, or custom code on an isolated bottleneck. Compare 36 to 72 adjacent frames with fixed lens, shutter, motion and light.",
    )
    p.end(
        [
            ("Render costs", note("REALISM") + "#where-the-time-went"),
            ("Materials", guide("MATERIAL_CHECK")),
            ("Exposure", guide("LINEAR")),
            ("Water contact", guide("WATER_FIT")),
        ]
    )


def tools(p):
    p.begin("Source decisions")
    p.head(
        "What to borrow from the tools",
        "Use the directing and review practices that improve a visible result. Keep the current episode files and one editorial clock across the tools.",
    )
    for x, label, n, color in [
        (M, "Use a practice", 30, GREEN),
        (M + 176, "Run a trial", 22, RUST),
        (M + 352, "Leave out", 25, DIM),
    ]:
        p.text(x, 215, str(n), 32, "Display", color)
        p.text(x + 52, 212, label, 11.5, "Bold", color)
    p.paragraph(
        M,
        244,
        WIDTH,
        "The 88 submitted GitHub references resolve to 77 projects. The recommendations concern specific practices. We inspected code and ran selected tests.",
        11.7,
        14.8,
        "Body",
        DIM,
        rows=3,
    )
    groups = [
        (
            "OpenCreator",
            "Identify the exact edition and where its files live. The new recipe names the episode, archive decision and director’s sheet.",
        ),
        (
            "OpenMontage",
            "Write what a sentence needs the image to prove. Only then request an asset. A reconstruction is never a substitute for independent evidence.",
        ),
        (
            "Huashu Motion",
            "Tie the motion to an actual spoken word. Keep restrained captions on the film and the richer interface in the review room.",
        ),
        (
            "Anyone3D",
            "A test candidate for an anonymous background extra. Inspect contact, hair, movement and permissions before use. A close human performance needs a separate decision.",
        ),
        (
            "Cyril’s eight",
            "Two edits used identical audio. For 36 of 39 matching lines the starts differed by more than one frame. Test on the approved take and inspect frames immediately around each cut.",
        ),
        (
            "Further projects",
            "The study covered 35 more projects. Start a prop trial with a simple TripoSR shape. Compare TRELLIS.2 for material detail only when equipment and terms allow. Include repair time.",
        ),
    ]
    for i, (title, body) in enumerate(groups):
        p.row(292 + i * 71, title, body, split=132)
    p.paragraph(
        M,
        741,
        WIDTH,
        "File verification covered 303 cited revisions including this studio. Some X sources required public mirrors. Viewing and test limits are recorded for each study.",
        11.5,
        14.5,
        "Body",
        DIM,
        rows=3,
    )
    p.end(
        [
            ("Project index", note("REPOSITORIES")),
            ("Cyril", note("CYRIL")),
            ("Four direct links", note("WORKFLOW")),
            ("Motion", note("MOTION")),
            ("Further tools", note("ALTERNATIVES")),
        ]
    )


def next_steps(p):
    p.begin("Production workflow")
    p.head(
        "A practical next commission",
        "Choose a subject with a surviving trace and a surprising answer. Try a photograph-to-reconstruction cut before commissioning a full sequence.",
    )
    tasks = [
        (
            "01   Establish",
            "Test the first second muted. Can a fresh viewer name the object and the question? Check the source that could overturn the premise.",
        ),
        (
            "02   Plan",
            "At 75 seconds, allow a second record to change the interpretation. Keep most views between 1.5 and 3 s and let demanding reveals run longer.",
        ),
        (
            "03   Listen",
            "Protect a continuous performance, edited pauses and separate stems. Audition a licensed original voice blind. Compare name pronunciation, recall and the repair needed.",
        ),
        (
            "04   Inspect",
            "Pass the actual incoming and outgoing pictures to independent reviewers. Inspect the camera, material scale, contact, sound and captions at 270 and 360 px.",
        ),
        (
            "05   Release",
            "Verify credits and mark realistic reconstruction at upload. An active Content ID claim can block a Short over one minute worldwide. Save the exact edition for later analytics.",
        ),
    ]
    for i, (title, body) in enumerate(tasks):
        p.row(190 + i * 78, title, body, split=114)
    p.rect(M, 591, WIDTH, 109, INK)
    p.text(M + 15, 617, "OPEN THE PILOT REVIEW FROM A CHECKOUT", 11, "Bold", AMBER)
    p.text(
        M + 15,
        645,
        "python -m studio.history --recipe examples/history/habakkuk.json --room first",
        10.35,
        "Courier",
        PAPER,
        limit=WIDTH - 30,
    )
    p.text(
        M + 15, 676, "Then open build/habakkuk/edits/breath/review-first/index.html", 12.2, "Body", PAPER
    )
    p.paragraph(
        M,
        731,
        WIDTH,
        "This command needs the project environment and its tracked files. It produces a local reading copy. The optional master review adds cut comparisons, type and light checks after verifying the media and mix.",
        12.1,
        15.7,
        "Body",
        DIM,
        rows=3,
    )
    p.end(
        [
            ("Setup", REPO + "README.md"),
            ("Workflow", guide("HISTORY")),
            ("Disclosure", "https://support.google.com/youtube/answer/14328491?hl=en"),
            ("Music and claims", "https://support.google.com/youtube/answer/15424877?hl=en"),
            ("Release checks", guide("CHECKED_PICTURE")),
        ]
    )


def create(path):
    if path.suffix.lower() != ".pdf" or path.exists() or path.is_symlink():
        raise ValueError("Use a fresh PDF output path")
    inventory.validate(**inventory.inputs())
    fonts()
    data = BytesIO()
    c = Canvas(data, pagesize=(W, H), invariant=True, pageCompression=1)
    c.setTitle("How to make a history Short feel real")
    c.setAuthor("Pika Studio")
    c.setSubject("Historical documentary production and source audit")
    sheet = Sheet(c)
    for page in (cover, match, timing, archive, geometry, surface, tools, next_steps):
        page(sheet)
    c.save()
    with path.open("xb") as stream:
        stream.write(data.getvalue())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    create(parser.parse_args().out)
