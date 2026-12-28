"""Convert saved Claude Conjectures HTML to bibliographic metadata on stdout."""

import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re


class Page(HTMLParser):
    """Read only the public catalogue's headings, paragraphs and links."""

    def __init__(self, path):
        super().__init__()
        self.links = set()
        self.blocks = []
        self.canonical = None
        self.tag = None
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs["href"]
        if tag == "a":
            match = re.fullmatch(r"/genome-gazing/([0-9]+)", attrs.get("href", ""))
            if match:
                self.links.add(match[1])
        if tag in ("h1", "h2", "h3", "p"):
            self.tag, self.text = tag, []

    def handle_data(self, data):
        if self.tag:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == self.tag:
            self.blocks.append((tag, " ".join("".join(self.text).split())))
            self.tag = None


def catalogue(folder, captured):
    index = Page(folder / "index.html")
    if not index.links:
        raise ValueError("No conjecture links in index.html")
    project = "genome-gazing-" + captured
    yield {"type": "Project", "data": {"slug": project, "title": "Genome Gazing"}}
    for number in sorted(index.links, key=int):
        page = Page(folder / "pages" / (number + ".html"))
        url = "https://conjectures.claude.com/genome-gazing/" + number
        if page.canonical != url:
            raise ValueError(f"Wrong canonical URL for {number}")
        title, = [text for tag, text in page.blocks if tag == "h1"]
        sections = {}
        current = []
        for tag, text in page.blocks:
            if tag == "h2":
                current = sections.setdefault(text, [])
            else:
                current.append((tag, text))
        evidence = sections["Supporting evidence"]
        outcome = next((t for tag, t in sections.get("Outcome", []) if tag == "p"), None)
        slug = f"{project}-{number}"
        yield {"type": "Publication", "data": {
            "slug": slug, "url": url, "captured": captured, "title": title,
            "outcome": outcome or None,
            "evidence_sections": sum(tag == "h3" for tag, _ in evidence),
            "limitation_notes": sum(tag == "p" and text.startswith("Limitations")
                                    for tag, text in evidence),
        }}
        yield {"edge": "CollectedIn", "from": slug, "to": project, "data": {}}
        for tag, text in sections["References"]:
            match = re.match(r"(\d+)\. ", text)
            if tag != "p" or not match:
                raise ValueError(f"Unexpected reference layout in {number}")
            position = int(match[1])
            ref = f"{slug}-ref-{position}"
            quoted = re.search(r"“([^”]+)”", text)
            yield {"type": "Reference", "data": {
                "slug": ref, "title": quoted[1] if quoted else None,
            }}
            yield {"edge": "ListedIn", "from": ref, "to": slug, "data": {"position": position}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--captured", required=True, type=datetime.fromisoformat)
    args = parser.parse_args()
    if args.captured.tzinfo is None:
        parser.error("include the time zone of capture")
    rows = list(catalogue(args.folder, args.captured.astimezone(timezone.utc).isoformat()))
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))
