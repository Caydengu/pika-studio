"""Check list positions, original links, reviewed file identities and line anchors without a network."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent
GITHUB = "https://github.com/"
LINK = re.compile(
    r"https://github\.com/([^/]+/[^/]+)/blob/([0-9a-f]{40})/([\w./@-]+)(?:#L(\d+)(?:-L(\d+))?)?"
)
SHA = re.compile("[0-9a-f]{40}")
SLOTS = {
    "Direct": 4,
    "Cyril": 8,
    "Marcelo": 3,
    "Avery essay": 1,
    "Avery": 11,
    "Wluha": 20,
    "Sammy": 21,
    "Stopslop": 20,
}


def inputs():
    return {
        key: json.loads((BASE / file).read_text(encoding="utf8"))[key]
        for key, file in [
            ("posts", "posts.json"),
            ("entries", "repositories.json"),
            ("files", "files.json"),
        ]
    }


def need(value, context):
    if not value:
        raise ValueError(f"Inspection register mismatch at {context}")


def validate(*, posts, entries, files):
    sources = {}
    for p in posts:
        url = p["url"].lower()
        need(
            re.fullmatch("[0-9]{19}", p["id"])
            and url == f"https://x.com/{p['author']}/status/{p['id']}".lower(),
            p["id"],
        )
        need(url not in sources and (BASE / p["detail"]).is_file(), p["author"])
        sources[url] = p["target_count"]
    need(len(set(p["id"] for p in posts)) == 16, "post count")
    seen, heads, counts = defaultdict(set), {}, Counter()
    spellings = set()
    for row in entries:
        name, sha = row["name"], row["commit"]
        key = name.lower()
        need(key not in heads and SHA.fullmatch(sha) and (BASE / row["detail"]).is_file(), name)
        heads[key] = sha
        need(row["decision"] in ("Use", "Trial", "Pass") and row["action"].strip(), name)
        for m in row["mentions"]:
            source, slot = m["source"], m["slot"]
            need(source in SLOTS and slot not in seen[source], m)
            seen[source].add(slot)
            if source != "Direct":
                url = m["status"].lower()
                need(url in sources and sources[url] == SLOTS[source], m)
                counts[url] += 1
            match = re.fullmatch(r"https://github.com/([\w.-]+/[\w.-]+)(?:/tree/main(/.*))?", m["url"])
            need(match, m["url"])
            spelling, part = match.groups()
            spellings.add(spelling)
            resolved = {"kaomei/explainer-video": "doorlessai/explainer-video"}.get(spelling, spelling)
            need(
                key == resolved.lower() and m["target"] == GITHUB + name + "/tree/" + sha + (part or ""),
                m["url"],
            )
    need(all(seen[s] == set(range(1, n + 1)) for s, n in SLOTS.items()), "source order")
    need(all(counts[url] == target for url, target in sources.items()), "post coverage")
    pins = {}
    across = changed = 0
    for f in files:
        key = f["repo"], f["commit"], f["path"]
        need(
            key not in pins
            and SHA.fullmatch(f["commit"])
            and SHA.fullmatch(f["oid"])
            and isinstance(f["lines"], int)
            and f["lines"] >= 0,
            key,
        )
        pins[key] = f["lines"]
        head = heads.get(f["repo"].lower())
        if head and head != f["commit"]:
            need(f.get("index_commit") == head and SHA.fullmatch(f.get("index_blob", "")), key)
            across += 1
            changed += f["oid"] != f["index_blob"]
    cited = set()
    for path in BASE.glob("*.md"):
        for repo, revision, target, start, stop in LINK.findall(path.read_text(encoding="utf8")):
            key = repo, revision, target
            cited.add(key)
            need(
                key in pins and (not start or 0 < int(start) <= int(stop or start) <= pins[key]),
                (path.name, key, start, stop),
            )
    need(cited == set(pins), "missing or orphaned file")
    projects = {k[0].lower() for k in pins}
    need(set(heads) <= projects, "unrepresented project")
    other = projects - set(heads) - {"caydengu/pika-studio"}
    return dict(
        posts=len(posts),
        mentions=sum(map(len, seen.values())),
        spellings=len(spellings),
        requested=len(entries),
        additional=len(other),
        cited_files=len(pins),
        decisions=dict(Counter(r["decision"] for r in entries)),
        across_heads=across,
        changed_blobs=changed,
    )


if __name__ == "__main__":
    print(json.dumps(validate(**inputs()), indent=2))
