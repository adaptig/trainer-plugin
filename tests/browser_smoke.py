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

    def deck(path, text, rows=None, foot=None, words=None):
        source = deck_source.read_text(encoding="utf-8")
        if rows is not None:
            source = source.replace("{{PROGRAMME_ROWS}}", rows)
        if foot is not None:
            source = source.replace("{{FOOT}}", foot)
        words = dict(words or {}, LANG="en")
        source = re.sub(r"\{\{(\w+)\}\}", lambda match: words.get(match[1], text), source)
        path.write_text(source, encoding="utf-8")
        return path

    def refused(topic, src, flags, because):
        result = subprocess.run(
            [sys.executable, str(PUBLISHER), *flags, "--topic", topic, "--out", str(output), str(src)],
            capture_output=True, encoding="utf-8", timeout=80,
        )
        print(result.stdout, end="")
        assert result.returncode == 3 and "REJECTED" in result.stdout, (result.returncode, result.stdout, result.stderr)
        assert because in result.stdout, result.stdout
        assert not list(output.glob(topic.replace(" ", "-") + "-*")), "a refused file reached the folder"

    # A word that is also a draft marker passes in two marked places only: the client's
    # own words in the quote, and a client name the trainer has confirmed.
    good = deck(draft / "Client deck.html", "Check the facts", words={
        "CLIENT": "<span data-confirmed-name>TBD Logistics</span>",
        "HEARD_QUOTE": "It finally cleared my TODO.", "HEARD_QUOTE_WHO": "Head of operations"})
    export("Example client", good, ("--deck",))
    saved = max(output.glob("Example-client-Deck*.pdf"), key=lambda p: p.stat().st_mtime_ns)
    assert PUB["page_count"](saved) == PUB["slide_count"](good) == 6

    # Anywhere else the word is refused, before any browser runs: a title is reworded.
    refused("Marker title", deck(draft / "Marker title.html", "Check the facts",
                                 words={"HEARD_TITLE": "From TODO list to done"}),
            ("--deck",), "still carries TODO")
    refused("Unresolved venue", deck(draft / "Unresolved venue.html", "Check the facts",
                                     words={"NEXT_STEP": "Workshop venue: TBD with the client"}),
            ("--deck",), "still carries TBD")

    # A slide that holds too much is taller than one page, and the deck reaches nobody.
    full = deck(draft / "Full deck.html", "Too many words for one slide. " * 40)
    result = subprocess.run(
        [sys.executable, str(PUBLISHER), "--deck", "--topic", "Full deck", "--out", str(output),
         str(full)], capture_output=True, encoding="utf-8", timeout=80,
    )
    print(result.stdout, end="")
    assert result.returncode == 3 and "REJECTED" in result.stdout, (result.returncode, result.stderr)
    assert not list(output.glob("Full-deck-Deck*"))

    # The same session in two time zones, four rows: the long labels stay inside the
    # slide, one zone on each line.
    zones = "".join(
        f"<tr><td>{here} Copenhagen<br>{there} Hong Kong</td><td>Guided practice on a real task</td>"
        "<td>Everyone works through one task from their own week</td></tr>"
        for here, there in (("09:00", "16:00"), ("09:45", "16:45"), ("11:00", "18:00"), ("12:30", "19:30")))
    both = deck(draft / "Two zones.html", "Check the facts", rows=zones)
    export("Two zones", both, ("--deck",))
    assert PUB["page_count"](max(output.glob("Two-zones-Deck*.pdf"), key=lambda p: p.stat().st_mtime_ns)) == 6

    # Something wider than the slide is refused. The browser would otherwise shrink the
    # whole deck to fit and print the rest on white.
    held = ('<tr><td style="white-space:nowrap">' + "09:00 Copenhagen / 16:00 Hong Kong / 04:00 New York " * 3
            + "</td><td>Block</td><td>What happens in it</td></tr>")
    refused("Wide deck", deck(draft / "Wide deck.html", "Check the facts", rows=held), ("--deck",),
            "wider than the slide")
    # Every slide is checked on its own. Here one slide is hidden by a class and the
    # schedule runs onto a second page: five slides shown, six pages, six slide tags.
    # The totals agree and the deck is still refused.
    nine = "".join(f"<tr><td>{9 + hour}:00</td><td>Guided practice on a real task</td>"
                   "<td>Everyone works through one task from their own week</td></tr>" for hour in range(9))
    spill = deck(draft / "Hidden spill.html", "Check the facts", rows=nine)
    parts = re.split(r"(?=<section\b)", spill.read_text(encoding="utf-8"))
    parts[5] = parts[5].replace('<section class="slide', '<section class="off slide', 1)
    spill.write_text("".join(parts).replace("</head>", "<style>.off{display:none}</style></head>", 1),
                     encoding="utf-8")
    refused("Hidden spill", spill, ("--deck",), "every slide must be exactly one page")
    # A slide hidden in its own tag is named at once, before any browser runs.
    plain = deck(draft / "Hidden slide.html", "Check the facts").read_text(encoding="utf-8")
    parts = re.split(r"(?=<section\b)", plain)
    parts[5] = parts[5].replace("<section ", "<section hidden ", 1)
    hidden = draft / "Hidden slide.html"
    hidden.write_text("".join(parts), encoding="utf-8")
    refused("Hidden slide", hidden, ("--deck",), "slide 5 is hidden")

    # The footer is a fixed strip: one that holds too much is refused too.
    long_foot = deck(draft / "Long footer.html", "Check the facts",
                     foot="A footer with far too many words in it for one line. " * 8)
    refused("Long footer", long_foot, ("--deck",), "wider than the slide")

    # The client report is the one-pager layout with its own page: one A4 page, or nothing.
    report_source = PUBLISHER.parents[2] / "survey-report/assets/report.html"
    def report_page(path, **words):
        words = dict(words, LANG="en")
        path.write_text(re.sub(r"\{\{(\w+)\}\}", lambda match: words.get(match[1], "Check the facts"),
                               report_source.read_text(encoding="utf-8")), encoding="utf-8")
        return path

    # A participant's own words are published as written, a marker word included.
    report = report_page(draft / "Client report.html", QUOTE_1="I used AI to write a TODO list",
                         QUOTE_2="No more lorem ipsum in my mock-ups")
    export("Example client results", report, ("--labels", "report"))
    assert PUB["page_count"](max(output.glob("Example-client-results-Report*.pdf"),
                                 key=lambda p: p.stat().st_mtime_ns)) == 1

    # A quote that was never filled in is still refused, before any browser runs.
    refused("Empty quote", report_page(draft / "Empty quote.html", QUOTE_1="TBD"),
            ("--labels", "report"), "still carries TBD")

    # A result too long for its cell wraps and the page is refused. It is never held on
    # one line and cut off at the edge of the page.
    long_rows = ('<tr><td>How useful was the workshop for your work?</td><td class="result">'
                 + "4.4 of 5 before and after " * 150 + '</td><td class="answers">14 answers</td></tr>')
    long_report = draft / "Long report.html"
    long_report.write_text(re.sub(
        r"\{\{(\w+)\}\}", lambda match: "en" if match[1] == "LANG" else "Check the facts",
        report_source.read_text(encoding="utf-8").replace("{{SCORE_ROWS}}", long_rows)), encoding="utf-8")
    refused("Long report", long_report, ("--labels", "report"), "REJECTED")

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
