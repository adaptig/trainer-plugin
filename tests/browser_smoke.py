"""Exercise the CLI against a real Chromium browser. No model or network required."""
import argparse
import re
import runpy
import subprocess
import sys
import tempfile
import time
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

    def deck(path, text, rows=None, foot=None, words=None, style=None, change=None):
        source = deck_source.read_text(encoding="utf-8")
        # The rows slot takes table rows, as the skill fills it; loose text there is refused.
        source = source.replace("{{PROGRAMME_ROWS}}", rows if rows is not None else
                                "<tr><td>09:00</td><td>{{ROW_TEXT}}</td><td>{{ROW_TEXT}}</td></tr>")
        if foot is not None:
            source = source.replace("{{FOOT}}", foot)
        if style is not None:
            source = source.replace("</head>", f"<style>{style}</style></head>", 1)
        words = dict(words or {}, LANG="en")
        source = re.sub(r"\{\{(\w+)\}\}", lambda match: words.get(match[1], text), source)
        if change is not None:
            changed = change(source)
            assert changed != source, "the change did not touch the deck"
            source = changed
        path.write_text(source, encoding="utf-8")
        return path

    def refused(topic, src, flags, because):
        result = subprocess.run(
            [sys.executable, str(PUBLISHER), *flags, "--topic", topic, "--out", str(output), str(src)],
            capture_output=True, encoding="utf-8", timeout=80,
        )
        print(result.stdout, end="")
        assert result.returncode == 3 and "REJECTED" in result.stdout, (result.returncode, result.stdout, result.stderr)
        for reason in ([because] if isinstance(because, str) else because):
            assert reason in result.stdout, (reason, result.stdout)
        assert not list(output.glob(topic.replace(" ", "-") + "-*")), "a refused file reached the folder"

    def slide_check(src, cut_the_check=False):
        """What the slide check itself says about a deck in this browser, and its pages.

        The publisher stops a deck with a style of its own before any browser runs, so
        the check is the second line. This drives it directly, on the copy the publisher
        writes, to show what it still catches when it is reached.
        """
        own = PUB["own_title"](src)
        copy = PUB["render_copy"](PUB["Page"].read(src), src, (), own)
        if cut_the_check:
            copy = copy[:copy.rindex("<script>")]
        printed, pdf = src.with_suffix(".copy.html"), src.with_suffix(".copy.pdf")
        printed.write_text(copy, encoding="utf-8")
        PUB["render_any"](PUB["find_browsers"](), printed, pdf,
                          time.monotonic() + PUB["TOTAL_SECONDS"], settle=True)
        said = " ".join(PUB["slide_verdict"](pdf, own))
        print(f"SLIDE CHECK {src.name}: {said or 'nothing found'}")
        return said, PUB["page_count"](pdf)

    # A word that is also a draft marker passes in two marked places only: the client's
    # own words in the quote, brackets and all, and a client name the trainer has
    # confirmed. The title and the file name take that name as plain text. The slide
    # check ran under print and found nothing: the PDF carries the deck's own title again.
    name = "<span data-confirmed-name>TBD Logistics</span>"
    good = deck(draft / "Client deck.html", "Check the facts", words={
        "CLIENT": name, "TITLE": "TBD Logistics — AI workshop",
        "HEARD_QUOTE": "I learned to put [TODO] in a prompt.", "HEARD_QUOTE_WHO": "Head of operations"})
    export("TBD Logistics", good, ("--deck",))
    saved = max(output.glob("TBD-Logistics-Deck*.pdf"), key=lambda p: p.stat().st_mtime_ns)
    assert PUB["page_count"](saved) == PUB["slide_count"](good) == 6
    assert PUB["pdf_title"](saved) == "TBD Logistics — AI workshop", PUB["pdf_title"](saved)
    assert slide_check(good) == ("", 6)

    # A comment that mentions the end of the body moves nothing: the check still runs, as
    # the last thing in the copy, and the PDF carries the deck's own title.
    noted = deck(draft / "Noted deck.html", "Check the facts", words={"TITLE": "Noted deck — AI workshop"},
                 change=lambda text: text.replace("</body>", "<!-- the page ends with </body> -->\n</body>")
                 + "\n<!-- nothing comes after </body> and </html> -->\n")
    export("Noted deck", noted, ("--deck",))
    saved = max(output.glob("Noted-deck-Deck*.pdf"), key=lambda p: p.stat().st_mtime_ns)
    assert PUB["page_count"](saved) == 6 and PUB["pdf_title"](saved) == "Noted deck — AI workshop"
    # A copy whose check never starts is refused by the title it was written with.
    said, pages = slide_check(noted, cut_the_check=True)
    assert "did not run under the print styles" in said and pages == 6, (said, pages)

    # The marks work on the element made for each, and nowhere else: a heading marked as
    # a quote is read as the deck's own text, and a marked name that is only "TBD" names nobody.
    refused("Marked heading", deck(draft / "Marked heading.html", "Check the facts", change=lambda text: text.replace(
        "<h2>Check the facts</h2>", "<h2 data-quote>Workshop venue: TBD with the client</h2>", 1)),
            ("--deck",), ("data-quote on <h2>", "TBD"))
    refused("Marker name", deck(draft / "Marker name.html", "Check the facts",
                                words={"CLIENT": "<span data-confirmed-name>TBD</span>",
                                       "TITLE": "TBD — AI workshop"}),
            ("--deck",), "still carries TBD")

    # The mark is markup, and a title shows markup letter for letter: refused.
    refused("Marked title", deck(draft / "Marked title.html", "Check the facts",
                                 words={"CLIENT": name, "TITLE": f"{name} — AI workshop"}),
            ("--deck",), "markup in the title")

    # Anywhere else the word is refused, before any browser runs: a title is reworded.
    refused("Marker title", deck(draft / "Marker title.html", "Check the facts",
                                 words={"HEARD_TITLE": "From TODO list to done"}),
            ("--deck",), "still carries TODO")
    refused("Unresolved venue", deck(draft / "Unresolved venue.html", "Check the facts",
                                     words={"NEXT_STEP": "Workshop venue: TBD with the client"}),
            ("--deck",), "still carries TBD")

    # A slide that holds too much is taller than one page, and the deck reaches nobody.
    full = deck(draft / "Full deck.html", "Too many words for one slide. " * 40,
                words={"HEARD_QUOTE": "Check the facts"})  # the quote box takes one quote, not forty
    result = subprocess.run(
        [sys.executable, str(PUBLISHER), "--deck", "--topic", "Full deck", "--out", str(output),
         str(full)], capture_output=True, encoding="utf-8", timeout=80,
    )
    print(result.stdout, end="")
    assert result.returncode == 3 and "REJECTED" in result.stdout, (result.returncode, result.stderr)
    assert "holds too much: it is taller than one page" in result.stdout, result.stdout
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
    # whole deck to fit and print the rest on white. Here it is one of the brand's own
    # shapes, thousands of pixels wide, in a programme cell: the table keeps its three
    # columns (a row with more cells than the header is refused before any browser opens),
    # and the picture runs out of its cell and off the page. The check's own width verdict
    # is asserted, not the advice every refusal carries.
    wide = ('<tr><td>09:00</td><td><img src="../adaptig-brand/shapes/light-blue/quatrefoil.png" alt=""></td>'
            "<td>Check the facts</td></tr>")
    refused("Wide deck", deck(draft / "Wide deck.html", "Check the facts", rows=wide), ("--deck",),
            "Something is wider than the page, so every slide is shrunk to fit")
    # Sixty cells under three headers never reach a browser.
    refused("Many cells", deck(draft / "Many cells.html", "Check the facts", rows="<tr>" + "<td>x</td>" * 60 + "</tr>"),
            ("--deck",), "a row with more cells than the table has columns")

    # The look is the template's. A deck with a style of its own is refused before any
    # browser runs, whatever the style does: here one that would clip the fifth slide's
    # content in print only, and one that holds a cell on one line.
    fifth = "section.slide:nth-of-type(5)"
    refused("Print clipped", deck(draft / "Print clipped.html", "Check the facts",
                                  style=f"@media print {{ {fifth} > * {{ clip-path: inset(50%) }} }}"),
            ("--deck",), ("differs from the shipped template", "a style element the template does not have"))
    held = ('<tr><td style="white-space:nowrap">' + "09:00 Copenhagen / 16:00 Hong Kong / 04:00 New York " * 3
            + "</td><td>Block</td><td>What happens in it</td></tr>")
    refused("Held deck", deck(draft / "Held deck.html", "Check the facts", rows=held), ("--deck",),
            ("differs from the shipped template", "a style attribute the template does not have there: <td style="))
    refused("Hidden list", deck(draft / "Hidden list.html", "Check the facts", change=lambda text: text.replace(
        '<ul class="points">', '<ul class="points" hidden>', 1)), ("--deck",), "<ul hidden>")

    # The slide check is the second line, and it still judges the deck as it is printed.
    # Driven directly, on decks the first line stops: each of these is six pages for six
    # slides and looks whole on screen (or, the last, only on screen), and a style hides,
    # fades or moves one slide in print.
    for topic, style, because in (
            ("Print hidden", f"@media print {{ {fifth} {{ visibility: hidden }} }}", "Slide 5 is hidden"),
            ("Print faded", f"@media print {{ {fifth} {{ opacity: 0 }} }}", "Slide 5 is hidden"),
            ("Print pushed", f"@media print {{ {fifth} {{ margin-left: -3000px }} }}", "Slide 5 is not in its place"),
            ("Print blanked", f"@media print {{ {fifth} > * {{ visibility: hidden }} }}",
             "Slide 5 has something hidden on it"),
            ("Screen only", f"{fifth} {{ visibility: hidden }} @media screen {{ {fifth} {{ visibility: visible }} }}",
             "Slide 5 is hidden")):
        said, pages = slide_check(deck(draft / f"{topic}.html", "Check the facts", style=style))
        assert because in said and pages == 6, (topic, said, pages)
    # Every slide is checked on its own. Here one slide is hidden by a class and the
    # schedule runs onto a second page: five slides shown, six pages, six slide tags.
    # The totals agree and the check still refuses both.
    nine = "".join(f"<tr><td>{9 + hour}:00</td><td>Guided practice on a real task</td>"
                   "<td>Everyone works through one task from their own week</td></tr>" for hour in range(9))

    def hide_the_fifth(text):
        parts = re.split(r"(?=<section\b)", text)
        parts[5] = parts[5].replace('<section class="slide', '<section class="off slide', 1)
        return "".join(parts)
    said, pages = slide_check(deck(draft / "Hidden spill.html", "Check the facts", rows=nine,
                                   style=".off{display:none}", change=hide_the_fifth))
    assert "Slide 4 holds too much: it is taller than one page" in said and "Slide 5 is hidden" in said, said
    assert pages == 6, pages

    # A deck is plain HTML and CSS: a script could change a slide after the check.
    scripted = deck(draft / "Scripted deck.html", "Check the facts")
    scripted.write_text(scripted.read_text(encoding="utf-8").replace(
        "</body>", "<script>window.onbeforeprint = function () {}</script></body>"), encoding="utf-8")
    refused("Scripted deck", scripted, ("--deck",), "script")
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
    refused("Long footer", long_foot, ("--deck",), "the footer holds too much")

    # The client report is the one-pager layout with its own page: one A4 page, or nothing.
    report_source = PUBLISHER.parents[2] / "survey-report/assets/report.html"
    def report_page(path, **words):
        words = dict({"SCORE_ROWS": '<tr><td>How useful was the workshop for your work?</td>'
                                    '<td class="result">4.4 of 5</td><td class="answers">14 answers</td></tr>'},
                     **words, LANG="en")
        path.write_text(re.sub(r"\{\{(\w+)\}\}", lambda match: words.get(match[1], "Check the facts"),
                               report_source.read_text(encoding="utf-8")), encoding="utf-8")
        return path

    # A participant's own words are published as written, a marker word included, in
    # brackets or not.
    report = report_page(draft / "Client report.html", QUOTE_1="I learned to put [TODO] in a prompt",
                         QUOTE_2="We swapped the lorem ipsum dolor in our mock-ups for real copy",
                         QUOTE_3="I used AI to write a TODO list")
    export("Example client results", report, ("--report",))
    assert PUB["page_count"](max(output.glob("Example-client-results-Report*.pdf"),
                                 key=lambda p: p.stat().st_mtime_ns)) == 1

    # A quote that was never filled in is still refused, before any browser runs.
    refused("Empty quote", report_page(draft / "Empty quote.html", QUOTE_1="TBD"),
            ("--report",), "still carries TBD")
    refused("Bracket quote", report_page(draft / "Bracket quote.html", QUOTE_2="[TODO]"),
            ("--report",), "still carries TODO")
    # A slot is refused inside a quote too, and a marked name that is only "TBD" names nobody.
    refused("Slot quote", report_page(draft / "Slot quote.html", QUOTE_1="My template says {{name}} and it fills in"),
            ("--report",), "{{name}}")
    refused("TBD results", report_page(draft / "Marker client.html", CLIENT="<span data-confirmed-name>TBD</span>",
                                       TITLE="TBD — workshop results"),
            ("--report",), "still carries TBD")
    # The report keeps to its template as the deck does: a style of its own, here one that
    # would drop the quotes in print only, is refused before any browser runs.
    styled = report_page(draft / "Styled report.html")
    styled.write_text(styled.read_text(encoding="utf-8").replace(
        "</head>", "<style>@media print { .said { display: none } }</style></head>", 1), encoding="utf-8")
    refused("Styled report", styled, ("--report",),
            ("differs from the shipped template", "a style element the template does not have"))

    # A result too long for its cell wraps and the page is refused. It is never held on
    # one line and cut off at the edge of the page.
    long_rows = ('<tr><td>How useful was the workshop for your work?</td><td class="result">'
                 + "4.4 of 5 before and after " * 150 + '</td><td class="answers">14 answers</td></tr>')
    long_report = draft / "Long report.html"
    long_report.write_text(re.sub(
        r"\{\{(\w+)\}\}", lambda match: "en" if match[1] == "LANG" else "Check the facts",
        report_source.read_text(encoding="utf-8").replace("{{SCORE_ROWS}}", long_rows)), encoding="utf-8")
    refused("Long report", long_report, ("--report",), "REJECTED")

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
