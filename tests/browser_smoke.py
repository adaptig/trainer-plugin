"""Exercise the CLI against a real Chromium browser. No model or network required."""
import argparse
import re
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

PUBLISHER = (Path(__file__).resolve().parents[1] /
             "plugins/adaptig-trainer/skills/explainer-one-pager/tools/publish.py")
PUB = runpy.run_path(str(PUBLISHER))


def filled(path, name, slots):
    source = (PUB["BRAND_DIR"] / "layout" / name).read_text(encoding="utf-8")
    source = re.sub(r"\{\{(\w+)\}\}", lambda match: slots.get(match[1], ""), source)
    path.write_text(source, encoding="utf-8")
    return path


def run(draft, output):
    output.mkdir(parents=True, exist_ok=True)

    def export(topic, src, flags=()):
        result = subprocess.run(
            [sys.executable, str(PUBLISHER), "--topic", topic, "--out", str(output),
             *flags, str(src)], capture_output=True, encoding="utf-8", timeout=80,
        )
        print(result.stdout, end="")
        assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)

    agenda = filled(draft / "Agenda Montréal.html", "template.html", {
        "LANG": "en",
        "TITLE": "Spark workshop agenda",
        "DOC_KIND": "Workshop agenda",
        "DATE_LONG": "30 November 2026",
        "SUBTITLE": "A practical session for the operations team",
        "EYEBROW": "Before the workshop",
        "HEADLINE": "Check AI output",
        "HEADLINE_ACCENT": "before sending",
        "STANDFIRST": "Practise with an anonymised task from your own work.",
        "SECTION_1_TITLE": "The day at a glance",
        "SECTION_1_BODY": "10:00 Review a sample. 10:30 Practise the checks. 11:30 Share what changed.",
        "CALLOUT_1_TITLE": "Bring with you",
        "CALLOUT_1_BODY": "A laptop and one anonymised task.",
        "MATRIX_TITLE": "What you will be able to do",
        "COL_1": "Check", "COL_2": "How", "COL_3": "When",
        "MATRIX_ROWS": "<tr><td>Sources</td><td>Check the original</td><td>Before sharing</td></tr>",
    })
    export("Spark Workshop Montréal", agenda, ("--labels", "Agenda"))
    assert PUB["page_count"](max(output.glob("Spark-Workshop-*-Agenda*.pdf"), key=lambda p: p.stat().st_mtime_ns)) == 1

    deck_source = PUBLISHER.parents[2] / "client-presentation/assets/deck.html"

    def deck(path, text):
        source = re.sub(r"\{\{(\w+)\}\}", lambda match: "en" if match[1] == "LANG" else text,
                        deck_source.read_text(encoding="utf-8"))
        path.write_text(source, encoding="utf-8")
        return path

    good = deck(draft / "Client deck.html", "Check the facts")
    export("Example client", good, ("--deck",))
    saved = max(output.glob("Example-client-Deck*.pdf"), key=lambda p: p.stat().st_mtime_ns)
    assert PUB["page_count"](saved) == PUB["slide_count"](good) == 6

    # A slide that holds too much runs onto a second page, and the deck reaches nobody.
    full = deck(draft / "Full deck.html", "Too many words for one slide. " * 40)
    result = subprocess.run(
        [sys.executable, str(PUBLISHER), "--deck", "--topic", "Full deck", "--out", str(output),
         str(full)], capture_output=True, encoding="utf-8", timeout=80,
    )
    print(result.stdout, end="")
    assert result.returncode == 3 and "REJECTED" in result.stdout, (result.returncode, result.stderr)
    assert not list(output.glob("Full-deck-Deck*"))

    # The client report is the one-pager layout with its own page: one A4 page, or nothing.
    report_source = PUBLISHER.parents[2] / "survey-report/assets/report.html"
    report = draft / "Client report.html"
    report.write_text(re.sub(r"\{\{(\w+)\}\}", lambda match: "en" if match[1] == "LANG" else "Check the facts",
                             report_source.read_text(encoding="utf-8")), encoding="utf-8")
    export("Example client results", report, ("--labels", "report"))
    assert PUB["page_count"](max(output.glob("Example-client-results-Report*.pdf"),
                                 key=lambda p: p.stat().st_mtime_ns)) == 1

    slots = {
        "LANG": "en", "TITLE": "Check AI output", "KICKER": "From the workshop",
        "HEADLINE": "Check before you share", "SUBLINE": "One habit from a Spark workshop.",
        "ITEM_1": "Look for claims", "ITEM_2": "Find the source", "ITEM_3": "Verify the details",
    }
    for kind, width, height in (("portrait", 1080, 1350), ("square", 1080, 1080)):
        post = filled(draft / f"{kind} post.html", "social/takeaways.html",
                      dict(slots, SIZE_CLASS="square" if kind == "square" else ""))
        export(kind, post, ("--png",))
        assert PUB["png_size"](max(output.glob(f"{kind}-Post*.png"), key=lambda p: p.stat().st_mtime_ns)) == (width, height)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="adaptig smoke ") as temp:
        root = Path(temp)
        run(root, args.out or root / "exports")
