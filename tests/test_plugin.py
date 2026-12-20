import ast
import base64
import concurrent.futures
import contextlib
import errno
import http.server
import io
import json
import os
import re
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
import zlib
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import SimpleNamespace
from unittest.mock import patch

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/adaptig-trainer"
PUBLISHER = PLUGIN / "skills/explainer-one-pager/tools/publish.py"
PUB = runpy.run_path(str(PUBLISHER))["main"].__globals__
PACK = runpy.run_path(str(PLUGIN / "skills/training-materials/tools/render_pack.py"))
COUNT = runpy.run_path(str(PLUGIN / "scripts/count-use.py"))["main"].__globals__


def tiny_png(idat=None, header=None) -> bytes:
    """A real 1×1 PNG: signature, IHDR, one IDAT and IEND, each with its CRC.

    `idat` replaces the compressed image data, with a correct CRC: data that does not inflate.
    `header` replaces the IHDR fields (width, height, bit depth, colour type, compression,
    filter, interlace), with a correct CRC.
    """
    import struct
    import zlib

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", *(header or (1, 1, 8, 2, 0, 0, 0))))
            + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00") if idat is None else idat)
            + chunk(b"IEND", b""))


def tiny_jpeg() -> bytes:
    """A real 16×16 JPEG (made with ffmpeg; Chrome decodes it)."""
    return base64.b64decode(
        "/9j/4AAQSkZJRgABAgAAAQABAAD//gAQTGF2YzYzLjI0LjEwMAD/2wBDAAgQEBMQExYWFhYWFhoYGhsbGxoaGhob"
        "GxsdHR0iIiIdHR0bGx0dICAiIiUmJSMjIiMmJigoKDAwLi44ODpFRVP/xABLAAEBAAAAAAAAAAAAAAAAAAAABwEB"
        "AAAAAAAAAAAAAAAAAAAABRABAAAAAAAAAAAAAAAAAAAAABEBAAAAAAAAAAAAAAAAAAAAAP/AABEIABAAEAMBIgAC"
        "EQADEQD/2gAMAwEAAhEDEQA/AJuAeFP/2Q==")


def tiny_gif() -> bytes:
    """A real 16×16 GIF (made with ffmpeg; Chrome decodes it)."""
    return base64.b64decode(
        "R0lGODlhEAAQAPcfMQAAACQAAEgAAGwAAJAAALQAANgAAPwAAAAkACQkAEgkAGwkAJAkALQkANgkAPwkAABIACRI"
        "AEhIAGxIAJBIALRIANhIAPxIAABsACRsAEhsAGxsAJBsALRsANhsAPxsAACQACSQAEiQAGyQAJCQALSQANiQAPyQ"
        "AAC0ACS0AEi0AGy0AJC0ALS0ANi0APy0AADYACTYAEjYAGzYAJDYALTYANjYAPzYAAD8ACT8AEj8AGz8AJD8ALT8"
        "ANj8APz8AAAAVSQAVUgAVWwAVZAAVbQAVdgAVfwAVQAkVSQkVUgkVWwkVZAkVbQkVdgkVfwkVQBIVSRIVUhIVWxI"
        "VZBIVbRIVdhIVfxIVQBsVSRsVUhsVWxsVZBsVbRsVdhsVfxsVQCQVSSQVUiQVWyQVZCQVbSQVdiQVfyQVQC0VSS0"
        "VUi0VWy0VZC0VbS0Vdi0Vfy0VQDYVSTYVUjYVWzYVZDYVbTYVdjYVfzYVQD8VST8VUj8VWz8VZD8VbT8Vdj8Vfz8"
        "VQAAqiQAqkgAqmwAqpAAqrQAqtgAqvwAqgAkqiQkqkgkqmwkqpAkqrQkqtgkqvwkqgBIqiRIqkhIqmxIqpBIqrRI"
        "qthIqvxIqgBsqiRsqkhsqmxsqpBsqrRsqthsqvxsqgCQqiSQqkiQqmyQqpCQqrSQqtiQqvyQqgC0qiS0qki0qmy0"
        "qpC0qrS0qti0qvy0qgDYqiTYqkjYqmzYqpDYqrTYqtjYqvzYqgD8qiT8qkj8qmz8qpD8qrT8qtj8qvz8qgAA/yQA"
        "/0gA/2wA/5AA/7QA/9gA//wA/wAk/yQk/0gk/2wk/5Ak/7Qk/9gk//wk/wBI/yRI/0hI/2xI/5BI/7RI/9hI//xI"
        "/wBs/yRs/0hs/2xs/5Bs/7Rs/9hs//xs/wCQ/ySQ/0iQ/2yQ/5CQ/7SQ/9iQ//yQ/wC0/yS0/0i0/2y0/5C0/7S0"
        "/9i0//y0/wDY/yTY/0jY/2zY/5DY/7TY/9jY//zY/wD8/yT8/0j8/2z8/5D8/7T8/9j8//z8/yH/C05FVFNDQVBF"
        "Mi4wAwEAAAAh+QQEBAAfACwAAAAAEAAQAAAIUACjIIoSSSBBgwUHRkIShSHDgQ4bGjyYiKLFgokiapQYEaFHhQg3"
        "ipR4MUpFjBRHjvx4EKTCjRA5TkRJ02RKmSqjsEzYkmDOjSVP2sT4U2ZAADs=")


def tiny_webp() -> bytes:
    """A real 16×16 lossy WebP (made with Pillow and libwebp)."""
    return base64.b64decode("UklGRjYAAABXRUJQVlA4ICoAAACQAQCdASoQABAAAUAmJZgCdLoAA5gA/vgjb/8EFtR6YdKH8bss4bpAAAA=")


def webp_description_only() -> bytes:
    """An extended WebP with its VP8X description and no image chunk."""
    import struct
    vp8x = b"VP8X" + struct.pack("<I", 10) + b"\x00" * 4 + (15).to_bytes(3, "little") + (15).to_bytes(3, "little")
    return b"RIFF" + struct.pack("<I", 4 + len(vp8x)) + b"WEBP" + vp8x


def webp_header_only(kind: bytes) -> bytes:
    """A WebP whose VP8 chunk holds only its 10-byte frame header, or whose VP8L chunk holds
    only its 5-byte header: a frame described and no pixels encoded."""
    import struct
    if kind == b"VP8 ":
        body = tiny_webp()[20:30]
    else:
        body = b"\x2f" + (15 | (15 << 14)).to_bytes(4, "little")
    chunk = kind + struct.pack("<I", len(body)) + body + b"\x00" * (len(body) & 1)
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def gif_without_frame_data() -> bytes:
    """A GIF that keeps its header, screen, image separator and trailer, with its frame's
    compressed data emptied."""
    data = tiny_gif()
    at = data.index(b",")  # the image separator
    flags = data[at + 9]
    start = at + 10 + (3 * 2 ** ((flags & 7) + 1) if flags & 0x80 else 0)
    return data[:start + 1] + b"\x00" + b";"


def avif_with_compatible_brand() -> bytes:
    """A real 16×16 AVIF (ffmpeg, SVT-AV1) whose primary brand is mif1, with avif only among
    the compatible brands; Chrome decodes it at 16×16."""
    return base64.b64decode(
        "AAAAIGZ0eXBtaWYxAAAAAGF2aWZtaWYxbWlhZk1BMUIAAAD5bWV0YQAAAAAAAAAvaGRscgAAAAAAAAAAcGljdAAA"
        "AAAAAAAAAAAAAFBpY3R1cmVIYW5kbGVyAAAAAA5waXRtAAAAAAABAAAAHmlsb2MAAAAARAAAAQABAAAAAQAAASEA"
        "AAAjAAAAKGlpbmYAAAAAAAEAAAAaaW5mZQIAAAAAAQAAYXYwMUNvbG9yAAAAAGppcHJwAAAAS2lwY28AAAAUaXNw"
        "ZQAAAAAAAAAQAAAAEAAAABBwaXhpAAAAAAMICAgAAAAMYXYxQ4EADAAAAAATY29scm5jbHgAAgACAAIAAAAAF2lw"
        "bWEAAAAAAAAAAQABBAECgwQAAAArbWRhdAoKAgAABUz/xq+QBDIVEACXgBBAggAAEABcExZVSRThyRqY")


class PublisherTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.draft = self.root / "draft"
        self.draft.mkdir()
        self.page = self.draft / "page.html"

    def test_review_markers_do_not_reject_chinese_learning_objective(self):
        self.page.write_text("<p>辨識未確認的資料來源</p><p>Unconfirmed</p>"
                             "<p>日期（待確認）</p>", encoding="utf-8")
        self.assertEqual(PUB["page_problems"](self.page), ["Unconfirmed", "（待確認）"])

    def problems(self, body):
        self.page.write_text(body, encoding="utf-8")
        return PUB["page_problems"](self.page)

    def test_a_marker_word_is_refused_wherever_it_stands_in_the_pages_own_text(self):
        for body, found in (("<td>TBD</td>", "TBD"), ("<p>Venue: TBD</p>", "TBD"),
                            ("<p>Workshop venue: TBD with the client</p>", "TBD"),
                            ("<p>Room TBD then lunch</p>", "TBD"),
                            ("<h1>From TODO list to done</h1>", "TODO"),
                            ("<p>TBD Logistics</p>", "TBD"),
                            ('<p class="foot">A Trainer · TBD Logistics</p>', "TBD"),
                            ("<li>Turn your todo list into prompts</li>", "todo"),
                            ("<li>Replace lorem ipsum with real copy</li>", "lorem ipsum"),
                            ("<p>[TODO]</p>", "TODO"), ("<p>TODO: confirm the date</p>", "TODO"),
                            ("<p>Lorem ipsum dolor sit amet</p>", "Lorem ipsum"),
                            ("<p>Draft material</p>", "Draft material"),
                            ("<p>This page is ready for your review.</p>", "ready for your review"),
                            ("<p>{{HEADLINE}}</p>", "{{HEADLINE}}"),
                            # A quotation the template did not mark is the page's own text.
                            ("<blockquote>I used AI to write a TODO list</blockquote>", "TODO"),
                            ("<p>She said: <q>my TODO list</q></p>", "TODO"),
                            ('<div class="quote"><p>It cleared my TODO.</p></div>', "TODO")):
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), [found])

    def test_only_a_confirmed_client_name_may_hold_a_marker_word(self):
        name = "<span data-confirmed-name>TBD Logistics</span>"
        for body in (f"<p>A Trainer · {name} · 3 December 2026</p>",
                     f'<h1>{name}</h1><p class="foot">A Trainer · {name}</p>'):
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), [])
        self.assertEqual(self.problems("<p>A Trainer · TBD Logistics</p>"), ["TBD"])
        self.assertEqual(self.problems("<span data-confirmed-name>{{CLIENT}}</span>"), ["{{CLIENT}}"])
        # The mark is for one name. It does not carry a label, a note or a second name.
        for body in (f"{name}<td data-confirmed-name>TBD</td>",
                     "<td data-confirmed-name>Venue: TBD</td>",
                     "<td data-confirmed-name>[TBD]</td>",
                     "<p data-confirmed-name>TODO add the client's name</p>",
                     "<p data-confirmed-name>The venue is TBD and we will tell you the room on the "
                     "morning of the workshop, as soon as we know it</p>"):
            with self.subTest(body=body):
                self.assertNotEqual(self.problems(body), [])

    def test_a_quote_the_template_marks_keeps_somebodys_own_words(self):
        for words in ("I used AI to write a TODO list", "It finally cleared my TODO.",
                      "No more lorem ipsum in my mock-ups",
                      "Our launch date is still TBD, and this helps anyway",
                      "My favourite prompt: TODO, then the three things that matter",
                      "The summary was ready for your review in a minute",
                      # A marker in a longer sentence is somebody's words, brackets or not.
                      "I learned to put [TODO] in a prompt",
                      "I write (TBD) where I do not know the answer yet",
                      "We swapped the lorem ipsum dolor in our mock-ups for real copy",
                      "Lorem ipsum is finally gone from my slides",
                      "Real <em>words</em> about my TODO list<br>and a second line"):
            for body in (f"<blockquote data-quote>{words}</blockquote>",
                         f'<div class="quote"><p data-quote>{words}</p>'
                         '<p class="who">Head of operations</p></div>'):
                with self.subTest(body=body):
                    self.assertEqual(self.problems(body), [])
        # Only the marked element: who said it, and the text around it, are the page's own.
        self.assertEqual(self.problems('<div class="quote"><p data-quote>Real words</p>'
                                       '<p class="who">TBD</p></div>'), ["TBD"])
        self.assertEqual(self.problems("<blockquote data-quote>Real words</blockquote><p>Venue: TBD</p>"),
                         ["TBD"])

    def test_a_marked_quote_that_was_never_filled_in_is_still_refused(self):
        for words, found in (("{{QUOTE_1}}", "{{QUOTE_1}}"), ("TBD", "TBD"), ("“TODO”", "TODO"),
                             ("TODO: add a quote", "TODO"), ("TODO add a quote here", "TODO"),
                             ("[TBD]", "TBD"), ("Lorem ipsum dolor sit amet", "Lorem ipsum"),
                             ("Draft material", "Draft material"), ("Unconfirmed", "Unconfirmed"),
                             ("“[TODO]”.", "TODO"), ("(TBD)", "TBD"), ("[TODO: a quote from the room]", "TODO"),
                             ("Lorem ipsum dolor sit amet, consectetur adipiscing elit.", "Lorem ipsum"),
                             ("lorem ipsum", "lorem ipsum"), ("TBD<br>TBD", "TBD")):
            for body in (f"<blockquote data-quote>{words}</blockquote>",
                         f'<div class="quote"><p data-quote>{words}</p></div>'):
                with self.subTest(body=body):
                    self.assertEqual(self.problems(body), [found])
        self.assertEqual(self.problems("<blockquote data-quote>{{QUOTE_1}} — {{QUOTE_2}}</blockquote>"),
                         ["{{QUOTE_1}}", "{{QUOTE_2}}"])
        self.assertEqual(self.problems("<blockquote data-quote>TBD / TODO</blockquote>"), ["TBD", "TODO"])

    def test_a_real_quote_may_begin_with_a_marker_word(self):
        # A label is the marker alone, or the marker and nothing but an instruction to
        # fill in the quote itself ("add a quote from the room", "insert the client's
        # words here", "fill in later"). Somebody's words that start with "TODO:" are kept
        # as written, an action item that adds a quote or a comment somewhere else
        # included (Codex, rounds 6 to 11 of #10).
        for words in ("TODO: I will check AI summaries against the original before sending them.",
                      "TODO: Check AI citations against the original sources.",
                      "TODO: Verify source links.",
                      "TODO: write the summary text for my manager before Friday.",
                      "TODO: fill in the expense report later.",
                      "TODO: replace my old prompts with the new ones.",
                      "TODO: Add a comment to the shared document.",
                      "TODO: add a quote to my slides for the team meeting.",
                      "TODO: add a comment from my manager to the doc.",
                      "[TODO] list apps are where my AI prompts live now.",
                      "TODO: verify every number the assistant gives me.",
                      "TODO: Check the source before sharing. The workshop helped me make that a habit.",
                      "TBD: that was every second line of my notes. Now I decide on the spot."):
            for body in (f"<blockquote data-quote>{words}</blockquote>",
                         f'<div class="quote"><p data-quote>{words}</p></div>'):
                with self.subTest(body=body):
                    self.assertEqual(self.problems(body), [])
        for words, found in (("TODO", "TODO"), ("[TBD]", "TBD"), ("TODO: quote", "TODO"),
                             ("TODO: insert the quote here", "TODO"), ("TODO: fill in later", "TODO"),
                             ("TODO: add here", "TODO"), ("TODO: add a comment from a participant", "TODO"),
                             ("TODO: insert the client's words here", "TODO"),
                             ("[TODO] Add a quote", "TODO"), ("[TBD]: insert the quote here", "TBD"),
                             ("TBD: add a quote from the room", "TODO".replace("TODO", "TBD")),
                             ("TODO: replace with the client's words", "TODO"),
                             ("TODO: a quote from the sales team", "TODO")):
            with self.subTest(words=words):
                self.assertEqual(self.problems(f"<blockquote data-quote>{words}</blockquote>"), [found])

    def test_review_wording_split_across_source_lines_is_still_found(self):
        # The browser joins a line the source wraps; the check reads it the same way
        # (Codex, round 11 of #10).
        for body, found in (("<p>Ready for your\n      review</p>", ["Ready for your review"]),
                            ("<p>Venue (to be\n  confirmed)</p>", ["(to be confirmed)"]),
                            ("<h1>DRAFT:\n   Results</h1>", ["DRAFT"])):
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), found)

    def test_a_draft_label_is_refused_in_the_pages_own_text(self):
        # The skills tell the trainer the page carries no "draft"; a heading that says so
        # was handed over (Codex, round 10 of #10). Ordinary uses of the word, and any in
        # a marked quote, stay.
        for body in ("<h1>DRAFT: Workshop results</h1>", "<h1>Draft: Workshop results</h1>",
                     "<p>[Draft] Workshop results</p>", "<p>Workshop results (draft)</p>",
                     "<p>Status: draft</p>", '<p class="eyebrow">DRAFT</p>',
                     "<p>Workshop results DRAFT v2</p>", "<td>Draft</td>",
                     "<p>Draft – workshop results</p>", "<h1>Workshop results - draft</h1>",
                     "<title>DRAFT: Workshop results</title><p>Results</p>"):
            with self.subTest(body=body):
                found = self.problems(body)
                self.assertTrue(found and all(item.casefold() == "draft" for item in found), found)
        for body in ("<li>Draft your first prompt</li>",
                     "<p>A draft is a first version: check it before it goes out.</p>",
                     "<p>We reviewed the draft proposal together.</p>",
                     "<p>Two hours - then a re-draft</p>", "<p>Our first-draft habit</p>",
                     "<blockquote data-quote>DRAFT: my first prompt was far too long.</blockquote>",
                     "<blockquote data-quote>I wrote a draft with AI and fixed it.</blockquote>"):
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), [])

    def test_every_headless_launch_has_the_browsers_own_background_calls_off(self):
        # A page made from local files needs no update check, Safe Browsing list or
        # component download, and a fresh profile would otherwise start them (Mike, 4 Dec
        # 2026: off by default).
        seen = []

        class Stop(Exception):
            pass

        def popen(cmd, *args, **options):
            seen.append(cmd)
            raise Stop
        with patch.object(PUB["subprocess"], "Popen", popen), self.assertRaises(Stop):
            PUB["_browser_run"]("browser", ["--print-to-pdf=x.pdf", "page.html"], 5)
        for flag in ("--disable-background-networking", "--disable-component-update"):
            with self.subTest(flag=flag):
                self.assertIn(flag, seen[0])

    def test_a_draft_status_phrase_is_refused(self):
        # "Draft for discussion" is a status, as "ready for your review" is (Codex, round
        # 14 of #10). "A first draft for the client" is ordinary words.
        for body in ("<h1>Workshop results — draft for discussion</h1>", "<p>Discussion draft</p>",
                     "<p>Working draft: results</p>", "<p>For discussion only</p>",
                     "<p>Results, draft for review</p>"):
            with self.subTest(body=body):
                self.assertTrue(self.problems(body), body)
        for body in ("<p>We wrote a first draft for the client together.</p>",
                     "<li>Draft for the team: one prompt each</li>"):
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), [])

    def test_an_empty_quote_is_refused(self):
        # A quote box left empty printed the heading with no quote under it (Codex, round
        # 22 of #10).
        for body in ("<blockquote data-quote>   </blockquote>", "<blockquote data-quote>“ ”</blockquote>",
                     "<blockquote data-quote><br></blockquote>"):
            with self.subTest(body=body):
                self.assertIn("an empty quote", self.problems(body))
        self.assertEqual(self.problems("<blockquote data-quote>I fixed my first report.</blockquote>"), [])

    def test_a_draft_fill_instruction_in_a_quote_is_refused(self):
        # "Draft: insert a participant quote here" went out as somebody's words (Codex,
        # round 29 of #10).
        for body in ("Draft: insert a participant quote here", "DRAFT – add the client's quote",
                     # Round 30: TODO and TBD with a dash.
                     "TODO — insert a participant quote here", "TBD - add the client's quote", "[TODO] – quote here",
                     "Placeholder: quote from the room", "[Draft] paste a quote here"):
            with self.subTest(body=body):
                self.assertTrue(self.problems(f"<blockquote data-quote>{body}</blockquote>"))
        for body in ("Draft quotes from the room were the best part.", "My first draft was better than I thought.",
                     "TODO — that's what my list says now.",
                     "Draft: I wrote three before lunch."):
            with self.subTest(body=body):
                self.assertEqual(self.problems(f"<blockquote data-quote>{body}</blockquote>"), [])

    def test_a_quote_of_emoji_alone_is_somebodys_answer(self):
        # "👍👍" is a verbatim answer, not an empty quote (Codex, round 23 of #10).
        self.assertEqual(self.problems("<blockquote data-quote>👍👍</blockquote>"), [])
        self.assertIn("an empty quote", self.problems("<blockquote data-quote>“ … ”</blockquote>"))

    def test_a_draft_label_alone_is_refused_in_a_quote_and_in_a_name(self):
        # A mark exempts somebody's words, not a label standing where they should be
        # (Codex, round 12 of #10).
        for body in ("<blockquote data-quote>[Draft]</blockquote>",
                     "<blockquote data-quote>DRAFT</blockquote>",
                     '<p>For <span data-confirmed-name>DRAFT</span></p>',
                     '<p>For <span data-confirmed-name>[Draft]</span></p>'):
            with self.subTest(body=body):
                self.assertTrue(any(item.casefold() == "draft" for item in self.problems(body)),
                                self.problems(body))
        for body in ('<p>For <span data-confirmed-name>DRAFT Studio</span></p>',
                     "<blockquote data-quote>DRAFT: my first prompt was far too long.</blockquote>"):
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), [])

    def test_a_mark_covers_one_quote_or_one_name_and_nothing_around_it(self):
        long = "I used AI for my TODO list and it helped. " * 12
        # On the element made for it, the mark still covers one quote and no more.
        for body in ("<blockquote data-quote><p>I used a TODO list</p><p>The venue is TBD</p></blockquote>",
                     "<blockquote data-quote>Venue TBD<ul><li>Room TBD</li></ul></blockquote>",
                     f"<blockquote data-quote>{long}</blockquote>",
                     f'<div class="quote"><p data-quote>{long}</p></div>'):
            with self.subTest(body=body):
                self.assertIn("data-quote on more than a quote", self.problems(body))
        for body in ('<p><span data-confirmed-name>TBD<img src="x.png" alt="x"></span></p>',
                     "<p><span data-confirmed-name>TBD Logistics<p>and the venue</p></span></p>",
                     f"<p><span data-confirmed-name>TBD Logistics {long[:80]}</span></p>"):
            with self.subTest(body=body):
                self.assertIn("data-confirmed-name on more than a name", self.problems(body))
        # On anything that holds the page around it, the mark is refused outright.
        for body, mark, tag in (("<body data-quote><h1>Venue: TBD</h1><p>Checked text</p></body>", "quote", "body"),
                                ('<section class="slide" data-quote><h2>From TODO list to done</h2></section>',
                                 "quote", "section"),
                                ("<div data-quote><p>I used a TODO list</p><p>The venue is TBD</p></div>", "quote", "div"),
                                ("<td data-quote>Venue TBD<ul><li>Room TBD</li></ul></td>", "quote", "td"),
                                ("<body data-confirmed-name><h1>TBD</h1><p>Checked text</p></body>",
                                 "confirmed-name", "body"),
                                ("<section data-confirmed-name><p>TBD</p></section>", "confirmed-name", "section")):
            with self.subTest(body=body):
                found = self.problems(body)
                self.assertIn(f"data-{mark} on <{tag}>", found)
                self.assertTrue({"TBD", "TODO"} & set(found), found)

    def test_a_mark_is_honoured_only_on_the_element_made_for_it(self):
        # The quote mark on a heading, a slide, a cell, or a paragraph outside the quote
        # box is refused, and what the element holds is read as the page's own text.
        for body, tag in (("<h2 data-quote>Workshop venue: TBD with the client</h2>", "h2"),
                          ('<section class="slide" data-quote>Venue: TBD</section>', "section"),
                          ("<td data-quote>Room TBD</td>", "td"), ("<li data-quote>TODO</li>", "li"),
                          ("<p data-quote>The venue is TBD</p>", "p"),
                          ('<div class="quote" data-quote>The venue is TBD</div>', "div"),
                          ("<span data-quote>TBD</span>", "span")):
            with self.subTest(body=body):
                found = self.problems(body)
                self.assertIn(f"data-quote on <{tag}>", found)
                self.assertTrue({"TBD", "TODO"} & set(found), found)
        self.assertEqual(self.problems("<p data-quote>Real words</p>"), ["data-quote on <p>"])
        for body, tag in (("<td data-confirmed-name>TBD Logistics</td>", "td"),
                          ("<p data-confirmed-name>TBD Logistics</p>", "p"),
                          ("<h1 data-confirmed-name>TBD Logistics</h1>", "h1"),
                          ("<strong data-confirmed-name>TBD Logistics</strong>", "strong"),
                          ("<div data-confirmed-name>TBD Logistics</div>", "div")):
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), ["TBD", f"data-confirmed-name on <{tag}>"])
        # In the head nothing is body text: the mark names nobody there.
        self.assertNotEqual(self.problems("<head><span data-confirmed-name>TBD Logistics</span></head>"
                                          "<body><p>Checked text</p></body>"), [])
        for body in ("<blockquote data-quote>I cleared my TODO list</blockquote>",
                     '<div class="quote"><p data-quote>I cleared my TODO list</p></div>',
                     "<p>For <span data-confirmed-name>TBD Logistics</span></p>",
                     '<div class="quote"><p data-quote>At <span data-confirmed-name>TBD Logistics</span> '
                     "my TODO list is done</p></div>"):
            with self.subTest(body=body):
                self.assertEqual(self.problems(body), [])

    def test_a_slot_is_refused_everywhere_inside_a_marked_quote_too(self):
        self.assertEqual(self.problems("<blockquote data-quote>My template says {{name}} and the AI "
                                       "fills it in</blockquote>"), ["{{name}}"])
        self.assertEqual(self.problems('<div class="quote"><p data-quote>We send {{FIRST_NAME}} a note, '
                                       "then {{DATE}}</p></div>"), ["{{DATE}}", "{{FIRST_NAME}}"])
        self.assertEqual(self.problems('<blockquote data-quote>Real words <span title="{{WHO}}">here'
                                       "</span></blockquote>"), ["{{WHO}}"])

    def test_a_marked_name_that_is_only_a_marker_word_or_empty_is_refused(self):
        for name, found in (("TBD", "TBD"), ("TODO", "TODO"), ("tbd", "tbd"), ("TBD.", "TBD"),
                            ("“TBD”", "TBD"), ("TBD / TODO", "TODO"), ("lorem ipsum", "lorem ipsum")):
            with self.subTest(name=name):
                self.assertIn(found, self.problems(f"<p>Client: <span data-confirmed-name>{name}</span></p>"))
        for name in ("", "   ", "<em></em>", "—"):
            with self.subTest(name=name):
                self.assertEqual(self.problems(f"<p>Client: <span data-confirmed-name>{name}</span></p>"),
                                 ["data-confirmed-name on no name"])
        # A name that did not pass names nothing: not in the title, not in the file name.
        marked = "<body><p>Client: <span data-confirmed-name>TBD</span></p></body>"
        self.assertEqual(self.problems("<title>TBD results</title>" + marked), ["TBD"])
        self.assertEqual(PUB["_scan"](self.page)[1], [])
        self.page.write_text("<p><span data-confirmed-name>TBD Logistics</span></p>"
                             "<p><span data-confirmed-name>TBD</span></p>", encoding="utf-8")
        self.assertEqual(PUB["_scan"](self.page)[1], [])
        self.page.write_text("<p><span data-confirmed-name>TBD Logistics</span></p>", encoding="utf-8")
        self.assertEqual(PUB["_scan"](self.page), ([], ["TBD Logistics"]))

    def test_the_page_is_read_by_parsing_it_not_by_searching_its_text(self):
        # A look-alike in an attribute or a comment is not the title, a slide or the body.
        self.page.write_text('<html><head><meta name="note" content="<title>Other</title>">'
                             "<!-- <title>Commented</title> --><title>The real &amp; only title</title></head>"
                             '<body><img src="x.png" alt=\'<section class="slide">\'>'
                             '<!-- <section class="slide"></section> -->'
                             '<section class="slide deep"></section><section class="slides"></section>'
                             "</body></html>", encoding="utf-8")
        self.assertEqual(PUB["own_title"](self.page), "The real & only title")
        self.assertEqual(PUB["slide_count"](self.page), 1)
        page = PUB["Page"].read(self.page)
        self.assertEqual((page.lang, page.problems), ("", []))
        self.page.write_text('<html lang="zh-Hant-HK"><body class="square wide" data-x=\'<html lang="en">\'>'
                             "<p>x</p></body></html>", encoding="utf-8")
        page = PUB["Page"].read(self.page)
        self.assertEqual((page.lang, page.body.classes()), ("zh-Hant-HK", ["square", "wide"]))
        # What is not closed, or closed out of turn, is named: a browser would rebuild it.
        for text, named in (("<ul><li>One<li>Two</ul>", "<li> is not closed"),
                            ("<div><p>One</div>", "<p> is not closed"),
                            ("<p>One</p></div>", "</div> closes nothing"),
                            ("<p>One</br>", "</br>"), ("<?php x ?><p>One</p>", "<?"),
                            ("<body><section>", "<section> is not closed")):
            with self.subTest(text=text):
                self.assertTrue(any(named in problem for problem in PUB["Page"](text).problems),
                                PUB["Page"](text).problems)

    def test_a_self_closing_element_closes_itself_in_svg_and_mathml_only(self):
        # Inside SVG or MathML a browser honours "/>"; in HTML "<div/>" still opens a div.
        # A chart of 225 circles exported on main and was refused on this branch
        # (Codex, round 8 of #10).
        chart = "<svg viewBox='0 0 10 10'>" + "<circle r='1'/>" * 225 + "<path d='M0 0'/></svg>"
        page = PUB["Page"](f"<html><body>{chart}<math><mi>x</mi><mspace/></math>"
                           f"<p>After</p></body></html>")
        self.assertEqual(page.problems, [])
        self.assertEqual([node.tag for node in page.find("body").elements()], ["svg", "math", "p"])
        drawn = page.find("svg").elements()
        self.assertEqual(len(drawn), 226)
        self.assertTrue(all(not node.elements() for node in drawn))
        self.assertEqual(self.problems(f"<p>Real words</p>{chart}"), [])
        for text in ("<div/><p>Inside</p></div>",
                     "<svg><foreignObject><div/><p>Inside</p></div></foreignObject></svg>"):
            with self.subTest(text=text):
                page = PUB["Page"](text)
                self.assertEqual(page.find("p").parent.tag, "div")
                self.assertEqual(page.problems, [])

    def test_the_fit_mark_is_read_from_the_body_the_browser_built(self):
        # A social image is delivered only when the page's own script measured the
        # headline and said so on <body>. The same letters anywhere else say nothing.
        fit = PUB["fit_failure"]
        done = '<html><head><title>x</title></head><body class="post" data-fit="done"><p>x</p></body></html>'
        self.assertIsNone(fit(done))
        self.assertIsNone(fit('<body data-fit="done"><p>x</p>'))
        spilled = done.replace('data-fit="done"', 'data-fit="done" data-overflow="1"')
        self.assertIn("headline did not fit", fit(spilled))
        self.assertIsNone(fit(spilled, force=True))
        for dom in ('<html><head><!-- <body data-fit="done"> --></head><body><p>x</p></body></html>',
                    '<html><head><noscript><body data-fit="done"></noscript></head><body><p>x</p></body></html>',
                    "<html><body><p title='<body data-fit=\"done\">'>x</p></body></html>",
                    "<html><body><script>var x = '<body data-fit=\"done\">';</script></body></html>",
                    '<html><body><div><body data-fit="done"></div></body></html>',
                    '<html><body data-fit="almost done"></body></html>', "<html><body></body></html>", ""):
            with self.subTest(dom=dom):
                self.assertIn("fit.js never ran", fit(dom) or "")

    def test_a_page_that_cannot_be_read_is_not_a_clean_page(self):
        with self.assertRaises(OSError):
            PUB["page_problems"](self.draft / "missing.html")
        self.page.write_bytes(b"<p>Caf\xe9</p>")
        with self.assertRaises(ValueError):
            PUB["page_problems"](self.page)

    def test_the_title_and_text_attributes_are_plain_text(self):
        name = "<span data-confirmed-name>TBD Logistics</span>"
        body = f"<body><p>A Trainer · {name}</p></body>"
        # The confirmed name may stand in a plain-text place, as plain text, and only
        # because the body marks that exact name.
        for head in ("<title>TBD Logistics — AI workshop</title>",
                     '<title>AI workshop for TBD Logistics</title><meta name="description" content="A deck for TBD Logistics">',
                     '<img src="logo.png" alt="Logo of TBD Logistics">'):
            with self.subTest(head=head):
                self.assertEqual(self.problems(head + body), [])
                self.assertEqual(self.problems(head + "<body><p>Example Ltd</p></body>"), ["TBD"])
        # Markup in a plain-text place is shown as it is written: it is refused.
        for head, where in ((f"<title>{name}</title>", "the title"),
                            ("<title>&lt;span data-confirmed-name&gt;TBD Logistics&lt;/span&gt;</title>", "the title"),
                            (f"<title>Deck for {name}</title>", "the title"),
                            (f"<img src='logo.png' alt='{name}'>", "alt"),
                            (f'<meta name="description" content="{name.replace(chr(34), chr(39))}">', "content")):
            with self.subTest(head=head):
                self.assertIn(f"markup in {where}", self.problems(head + body))
        # Anything else with a marker word in such a place is refused, name or no name.
        for head, found in (("<title>TBD Logistics: venue TBD</title>", "TBD"),
                            ("<title>From TODO list to done</title>", "TODO"),
                            ("<title>TBD</title>", "TBD"),
                            ("<title>tbd logistics</title>", "tbd"),
                            ('<img src="x.png" alt="TBD">', "TBD"),
                            ('<span aria-label="TODO">x</span>', "TODO"),
                            ('<p title="lorem ipsum">x</p>', "lorem ipsum"),
                            ('<meta name="description" content="Workshop venue: TBD">', "TBD"),
                            ('<meta property="og:title" content="Draft material">', "Draft material"),
                            ("<title>{{TITLE}}</title>", "{{TITLE}}"),
                            # Text a style writes onto the page is text on the page.
                            ('<style>.venue::after { content: "TBD"; }</style>', "TBD"),
                            ("<style>h2::before{content:'Draft material — '}</style>", "Draft material"),
                            ('<input value="TODO">', "TODO")):
            with self.subTest(head=head):
                self.assertEqual(self.problems(head + body), [found])
        self.assertIn("markup in srcdoc", self.problems('<iframe srcdoc="<p>Venue: TBD</p>"></iframe>' + body))
        for head in ('<style>.n::after { content: counter(slide); } .q::before { content: "“"; }</style>',
                     '<style>.who::before { content: "TBD Logistics · "; }</style>',
                     "<style>/* TODO tidy */ .tbd { color: red; }</style>"):
            with self.subTest(head=head):
                self.assertEqual(self.problems(head + body), [])

    def test_the_topic_becomes_the_file_name_and_is_plain_text(self):
        names = ["TBD Logistics"]
        for topic in ("Example client", "TBD Logistics", "TBD Logistics results"):
            with self.subTest(topic=topic):
                self.assertEqual(PUB["plain_text_problems"](topic, names, "--topic"), [])
        self.assertEqual(PUB["plain_text_problems"]("TBD Logistics", [], "--topic"), ["TBD"])
        self.assertEqual(PUB["plain_text_problems"]("TODO apps compared", names, "--topic"), ["TODO"])
        self.assertEqual(PUB["plain_text_problems"]("{{CLIENT}} deck", names, "--topic"), ["{{CLIENT}}"])
        self.assertIn("markup in --topic", PUB["plain_text_problems"](
            "<span data-confirmed-name>TBD Logistics</span>", names, "--topic"))
        # slug() turns "_" into "-", so "Venue_TBD" is delivered as "Venue-TBD": the file
        # name is checked as it is written (Codex, round 17 of #10).
        self.assertEqual(PUB["topic_problems"]("Venue_TBD", names), ["TBD"])
        self.assertEqual(PUB["topic_problems"]("TODO_apps", names), ["TODO"])
        self.assertEqual(PUB["topic_problems"]("TBD_Logistics", ["TBD Logistics"]), [])
        self.assertEqual(PUB["topic_problems"]("TBD_Logistics", ["TBD_Logistics"]), [])
        self.assertEqual(PUB["topic_problems"]("Example_client", names), [])
    def test_an_inline_image_is_checked_as_a_file_is(self):
        # A header-only WebP was refused as a file and saved as a data: address (Codex,
        # round 31 of #10).
        pack = PUB["_Pack"](self.page)
        for name, uri in (("header-only webp", "data:image/webp;base64," + base64.b64encode(webp_header_only(b"VP8 ")).decode()),
                          ("not base64", "data:image/png;base64,***"),
                          ("a type it cannot check", "data:image/bmp;base64,Qk0="),
                          ("not an image", "data:text/html;base64,PHA+aGk8L3A+")):
            with self.subTest(uri=name):
                with self.assertRaisesRegex(ValueError, "inline image"):
                    pack.image(uri)
        for name, data, kind in (("png", tiny_png(), "image/png"), ("webp", tiny_webp(), "image/webp"),
                                 ("gif", tiny_gif(), "image/gif")):
            with self.subTest(uri=name):
                uri = f"data:{kind};base64," + base64.b64encode(data).decode()
                self.assertEqual(pack.image(uri), uri)
        svg = "data:image/svg+xml;utf8,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%3E%3C%2Fsvg%3E"
        self.assertEqual(pack.image(svg), svg)

    def test_an_illustrator_svg_opens_where_expat_limits_entities(self):
        # Illustrator writes its namespaces as entities; an expat that caps their expansion
        # reads them, an older one refuses them (round 32 of #10).
        import pyexpat
        svg = (b'<?xml version="1.0"?><!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" '
               b'"http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd" [<!ENTITY ns_svg "http://www.w3.org/2000/svg">]>'
               b'<svg xmlns="&ns_svg;" width="10" height="10"><rect width="10" height="10"/></svg>')
        self.assertEqual(PUB["_opens"](Path("logo.svg"), svg), pyexpat.version_info >= (2, 4, 1))

    def test_every_image_the_plugin_ships_opens(self):
        # The check must not refuse the brand pack's own logos and shapes.
        for path in sorted(PLUGIN.rglob("*")):
            if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg", ".ico"):
                with self.subTest(image=str(path.relative_to(PLUGIN))):
                    self.assertTrue(PUB["_opens"](path, path.read_bytes()))

    def test_a_topic_is_checked_as_the_file_name_shows_it(self):
        # slug() drops the dots, so "T.B.D." reached the client as "TBD" (Codex, round 24
        # of #10).
        self.assertTrue(PUB["topic_problems"]("Workshop (T.B.D.)", []))
        self.assertEqual(PUB["topic_problems"]("Acme A.I. Spark", []), [])
        self.assertEqual(PUB["topic_problems"]("Spark for Smith & Co.", []), [])

    def test_an_image_that_does_not_open_is_refused(self):
        # A zero-byte PNG let a slide with nothing else on it through as content, and the
        # page went out with a broken image (Codex, round 23 of #10).
        for name, data in (("empty.png", b""), ("broken.png", b"not an image"),
                           ("broken.jpg", b"\x89PNG\r\n\x1a\n"), ("empty.svg", b"   "),
                           # Round 24: a PNG cut to its signature, or cut before IEND, a PNG
                           # whose image data does not inflate, a JPEG with no end.
                           ("header-only.png", b"\x89PNG\r\n\x1a\n"),
                           ("cut.png", tiny_png()[:-12]),
                           ("bad-crc.png", tiny_png()[:-1] + bytes([tiny_png()[-1] ^ 1])),
                           ("bad-data.png", tiny_png(idat=b"not compressed")),
                           # Round 26: headers Chromium refuses, and image data of the wrong size.
                           ("bit-depth.png", tiny_png(header=(1, 1, 3, 2, 0, 0, 0))),
                           ("colour-type.png", tiny_png(header=(1, 1, 8, 5, 0, 0, 0))),
                           ("rgb-at-4-bits.png", tiny_png(header=(1, 1, 4, 2, 0, 0, 0))),
                           ("interlace.png", tiny_png(header=(1, 1, 8, 2, 0, 0, 2))),
                           ("palette-without-plte.png", tiny_png(header=(1, 1, 8, 3, 0, 0, 0))),
                           ("short-data.png", tiny_png(header=(2, 2, 8, 2, 0, 0, 0))),
                           ("cut.jpg", tiny_jpeg()[:-2]), ("cut.gif", b"GIF89a\x01\x00\x01\x00\x00\x00\x00"),
                           ("cut.webp", b"RIFF\x40\x00\x00\x00WEBPVP8 "), ("cut.avif", avif_with_compatible_brand()[:30]),
                           # Round 27: the real AVIF with its pixel data (mdat) cut off.
                           ("no-pixels.avif", avif_with_compatible_brand()[:avif_with_compatible_brand().index(b"mdat") - 4]),
                           # Round 28: a GIF whose frame has no data, and one whose data stops short.
                           ("no-frame.gif", gif_without_frame_data()),
                           ("short-frame.gif", tiny_gif()[:tiny_gif().rindex(b"\x00;") - 3] + b"\x00;"),
                           # Round 29: a WebP with its description and no pixels, and one whose
                           # VP8 frame has no frame tag.
                           ("description-only.webp", webp_description_only()),
                           ("no-frame-tag.webp", tiny_webp()[:23] + b"\x00\x00\x00" + tiny_webp()[26:]),
                           # Round 30: a frame header with no encoded pixels after it.
                           ("header-only.webp", webp_header_only(b"VP8 ")),
                           ("header-only-lossless.webp", webp_header_only(b"VP8L")),
                           # Round 32: SVGs a browser cannot read as XML, or not as SVG.
                           ("ampersand.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><text>R&D</text></svg>'),
                           ("unclosed.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><g></svg>'),
                           ("no-namespace.svg", b"<svg><rect width='1' height='1'/></svg>"),
                           ("html-root.svg", b'<html><svg xmlns="http://www.w3.org/2000/svg"></svg></html>'),
                           ("bomb.svg", b'<!DOCTYPE svg [<!ENTITY a "aaaaaaaaaa">' + b"".join(
                               b'<!ENTITY %s "%s">' % (bytes([c]), (b"&%s;" % bytes([c - 1])) * 10)
                               for c in range(ord("b"), ord("i"))) + b']><svg xmlns="http://www.w3.org/2000/svg">&h;</svg>')):
            with self.subTest(image=name):
                (self.page.parent / name).write_bytes(data)
                self.page.write_text(f'<img src="{name}" alt="">', encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "not an image that opens"):
                    PUB["inline_pack"](self.page)
        for name, data in (("good.png", tiny_png()), ("good.jpg", tiny_jpeg()), ("good.gif", tiny_gif()),
                           ("good.webp", tiny_webp()),
                           ("compatible.avif", avif_with_compatible_brand()),
                           ("good.svg", b'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg"></svg>'),
                           ("escaped.svg", b'\xef\xbb\xbf<svg xmlns="http://www.w3.org/2000/svg"><text>R&amp;D &#233;</text></svg>'),
                           ("doctype.svg", b'<?xml version="1.0"?><!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" '
                                           b'"http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd"><svg xmlns="http://www.w3.org/2000/svg"/>')):
            with self.subTest(image=name):
                (self.page.parent / name).write_bytes(data)
                self.page.write_text(f'<img src="{name}" alt="">', encoding="utf-8")
                self.assertIn("data:image/", PUB["inline_pack"](self.page))

    def test_asset_confinement_and_portable_photo(self):
        private = self.root / "private.css"
        private.write_text("body{color:red} /* PRIVATE */", encoding="utf-8")
        self.page.write_text('<link rel="stylesheet" href="../private.css">', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "outside"):
            PUB["inline_pack"](self.page)
        self.page.write_text('<style>body{background:url(../private.css)}</style>', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "outside"):
            PUB["inline_pack"](self.page)
        photo = self.root / "trainer photo.png"
        photo.write_bytes(tiny_png())  # a real image: see _opens
        self.page.write_text(f'<style>body{{background-image:url("{photo.as_uri()}")}}</style>',
                             encoding="utf-8")
        with self.assertRaises(ValueError):
            PUB["inline_pack"](self.page)
        packaged = PUB["inline_pack"](self.page, [photo])
        self.assertIn("data:image/png;base64," + base64.b64encode(tiny_png()).decode("ascii"), packaged)
        self.assertNotIn(photo.as_uri(), packaged)

    def test_cowork_does_not_choose_another_mount(self):
        sessions = self.root / "sessions"
        one = sessions / "app" / "mnt" / "Client A"
        two = sessions / "app" / "mnt" / "Downloads"
        one.mkdir(parents=True)
        two.mkdir(parents=True)
        with patch.dict(PUB, {"_SESSIONS": sessions}):
            self.assertEqual(PUB["output_dir"](None, [one / "draft.html"]), (one.resolve(), "cowork-folder"))
            with self.assertRaisesRegex(ValueError, "--out"):
                PUB["output_dir"](None, [self.page])
            with self.assertRaisesRegex(ValueError, "--out"):
                PUB["output_dir"](None, [one / "a.html", two / "b.html"])

    def test_linux_without_chinese_font_returns_portable_html(self):
        self.page.write_text('<html lang="zh-Hant-HK"><body><p>辨識未確認的資料來源</p>'
                             '<img src="../adaptig-brand/logo/adaptig-wordmark.png"></body></html>',
                             encoding="utf-8")
        out = self.root / "handout"
        with patch.dict(PUB, {"has_hong_kong_font": lambda: False}), \
                patch.object(PUB["platform"], "system", return_value="Linux"), \
                patch.object(sys, "argv", ["publish.py", "--topic", "Agenda", "--out", str(out), str(self.page)]), \
                patch.object(sys, "stdout", new_callable=io.StringIO) as report:
            self.assertEqual(PUB["main"](), 2)
        self.assertIn("FALLBACK", report.getvalue())
        self.assertIn("data:image/png", next(out.glob("*.html")).read_text(encoding="utf-8"))
        self.assertEqual(list(out.glob("*.pdf")), [])

    def test_size_mismatch_rejected_before_delivery(self):
        self.page.write_text('<html><body class="square"><p>Share the result</p></body></html>',
                             encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(PUBLISHER), "--topic", "Post", "--png", "--size", "4x5",
             "--out", str(self.root / "out"), str(self.page)],
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("must agree", result.stderr)
        self.assertFalse((self.root / "out").exists())


class PackTest(unittest.TestCase):
    def test_standalone_post_isolated_from_shared_client_metadata(self):
        data = {
            "company": "Secret Company", "label": "Secret Internal Label",
            "contact": "secret@example.com", "sourceNote": "Secret Source",
            "sources": [{"title": "Secret Link", "url": "https://example.com/private"}],
            "linkedin": {"label": "Recap", "post": "A useful session.",
                         "visualHeadline": "Check the facts", "cta": "Try it"},
        }
        page = PACK["render"](data, document="linkedin", single=True)
        for secret in ("Secret", "secret@example.com", "example.com/private"):
            self.assertNotIn(secret, page)
        self.assertIn("Check the facts", page)

    def test_localization_and_review_wording(self):
        self.assertFalse(PACK["review_wording"]("辨識未確認的資料來源"))
        self.assertTrue(PACK["review_wording"]("未確認"))
        self.assertEqual(PACK["ui_labels"]({"lang": "zh-Hant-HK"})["Proposal"], "建議書")
        with self.assertRaisesRegex(ValueError, "uiLabels"):
            PACK["ui_labels"]({"lang": "es"})
        data = {"lang": "es", "company": "Ejemplo", "label": "Practicar",
                "linkedin": {"label": "Resumen", "post": "Comprueba la fuente.",
                             "visualHeadline": "Comprueba la fuente", "cta": "Pruébalo"}}
        sample = PACK["ui_labels"]({"lang": "zh"})
        data["uiLabels"] = {key: f"Etiqueta {key}" for key in sample}
        data["uiLabels"]["LinkedIn post"] = "Publicación de LinkedIn"
        page = PACK["render"](data, document="linkedin", single=True)
        self.assertIn("<title>Publicación de LinkedIn</title>", page)
        self.assertIn('<html lang="es">', page)


class UsageTest(unittest.TestCase):
    def setUp(self):
        self.event = {"hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                      "command_source": "plugin", "command_name": "adaptig-trainer:agenda"}

    def test_allowlist_and_event_specific_fields(self):
        expand = COUNT["event_name"]
        self.assertEqual(expand(self.event), "agenda")
        self.assertIsNone(expand(dict(self.event, command_name="adaptig-trainer:private")))
        self.assertIsNone(expand(dict(self.event, command_name=None, nested=self.event)))
        self.assertIsNone(expand(dict(self.event, command_source="user")))
        tool = {"hook_event_name": "PostToolUse", "tool_name": "Skill",
                "tool_input": {"skill": "adaptig-trainer:pricing-explainer"}}
        self.assertEqual(expand(tool), "pricing-explainer")
        self.assertIsNone(expand(dict(tool, tool_input={"arguments": tool["tool_input"]})))

    def test_concurrent_first_runs_share_the_id(self):
        with tempfile.TemporaryDirectory() as directory:
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                ids = list(pool.map(lambda _: COUNT["installer_id"](Path(directory)), range(32)))
            self.assertEqual(len(set(ids)), 1)
            self.assertEqual(len(list(Path(directory).iterdir())), 1)

    def test_delivery_fails_closed_without_audit_trail_and_tracks_result(self):
        inp = SimpleNamespace(buffer=io.BytesIO(json.dumps(self.event).encode()))
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(Path, "home", return_value=Path(directory)), \
                patch.object(sys, "stdin", inp), \
                patch.dict(COUNT, {"local_agent": lambda: "claude-code"}), \
                patch.dict(os.environ, {"ADAPTIG_TELEMETRY": "1"}), \
                patch.dict(COUNT, {"urlopen": unittest.mock.MagicMock()}) as mocked:
            send = mocked["urlopen"]
            send.return_value.__enter__.return_value.status = 200
            with patch.dict(COUNT, {"append": unittest.mock.Mock(side_effect=OSError)}):
                with self.assertRaises(OSError):
                    COUNT["main"]()
                send.assert_not_called()
            inp.buffer.seek(0)
            COUNT["main"]()
            log = Path(directory) / ".adaptig" / "trainer-usage.log"
            rows = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual([row["status"] for row in rows], ["attempt", "accepted"])
            self.assertEqual(rows[0]["event_id"], rows[1]["event_id"])
            self.assertEqual(rows[0]["payload"], json.loads(send.call_args.args[0].data))
            inp.buffer.seek(0)
            send.side_effect = OSError
            with self.assertRaises(OSError):
                COUNT["main"]()
            self.assertEqual(json.loads(log.read_text().splitlines()[-1])["status"], "unconfirmed")
            (log.parent / "no-usage").touch()
            send.reset_mock()
            inp.buffer.seek(0)
            COUNT["main"]()
            send.assert_not_called()

    def test_unknown_apps_and_remote_are_excluded_and_local_cowork_is_named(self):
        with patch.dict(COUNT, {"SANDBOXES": {}}), patch.dict(os.environ):
            os.environ.pop("CLAUDE_CODE_REMOTE", None)
            with patch.dict(os.environ, {"CLAUDE_CODE_ENTRYPOINT": ""}):
                self.assertIsNone(COUNT["local_agent"]())
            # Cowork that runs the counter on the trainer's own computer has a home
            # folder that lasts, so the ID and the switch-off hold there.
            for entry in ("local-agent", "cowork"):
                with patch.dict(os.environ, {"CLAUDE_CODE_ENTRYPOINT": entry}):
                    self.assertEqual(COUNT["local_agent"](), "cowork")
                    self.assertIsNone(COUNT["hosted_agent"]())
            with patch.dict(os.environ, {"CLAUDE_CODE_ENTRYPOINT": "cli", "CLAUDE_CODE_REMOTE": "true"}):
                self.assertIsNone(COUNT["local_agent"]())
                self.assertEqual(COUNT["hosted_agent"](), "claude-code")

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs a folder a session may not open")
    def test_naming_the_app_never_fails_on_a_folder_it_may_not_look_at(self):
        with tempfile.TemporaryDirectory() as root:
            locked, link = Path(root) / "locked", Path(root) / "sessions"
            (locked / "inner").mkdir(parents=True)
            link.symlink_to(locked / "inner")
            locked.chmod(0)
            try:
                with patch.dict(COUNT, {"SANDBOXES": {str(link): "cowork"}}), \
                        patch.dict(os.environ, {"CLAUDE_CODE_ENTRYPOINT": "cli", "CLAUDE_CODE_REMOTE": ""}):
                    self.assertIsNone(COUNT["hosted_agent"]())
                    self.assertEqual(COUNT["local_agent"](), "claude-code")
            finally:
                locked.chmod(0o700)

    def count(self, home, event, env=None, sandboxes=None, sessions="/nowhere"):
        """Run the counter in-process: home folder, app and endpoint are all stand-ins."""
        inp = SimpleNamespace(buffer=io.BytesIO(json.dumps(event).encode()))
        send = unittest.mock.MagicMock()
        send.return_value.__enter__.return_value.status = 200
        clean = {key: value for key, value in os.environ.items()
                 if not key.startswith(("CLAUDE", "ADAPTIG_"))}
        with patch.object(Path, "home", return_value=Path(home)), \
                patch.object(sys, "stdin", inp), \
                patch.dict(os.environ, {**clean, **(env or {})}, clear=True), \
                patch.dict(COUNT, {"urlopen": send, "SANDBOXES": sandboxes or {},
                                   "SESSIONS": str(sessions)}):
            COUNT["main"]()
        log = Path(home) / ".adaptig" / "trainer-usage.log"
        rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return [json.loads(call.args[0].data) for call in send.call_args_list], rows

    def tool(self, name="agenda", **extra):
        return dict({"hook_event_name": "PostToolUse", "tool_name": "Skill",
                     "tool_input": {"skill": f"adaptig-trainer:{name}"}}, **extra)

    def test_a_command_claude_starts_through_the_skill_tool_is_counted(self):
        expand = COUNT["event_name"]
        self.assertEqual(expand(self.tool("agenda")), "agenda")
        self.assertIsNone(expand(self.tool("private")))
        self.assertIsNone(expand(dict(self.tool(), tool_input={"skill": "other-plugin:agenda"})))
        self.assertIsNone(expand(dict(self.tool(), tool_name="Bash")))
        with tempfile.TemporaryDirectory() as home:
            sent, rows = self.count(home, self.tool("agenda"), {"CLAUDE_CODE_ENTRYPOINT": "cli"})
            self.assertEqual([(body["skill"], body["agent"]) for body in sent],
                             [("agenda", "claude-code")])
            self.assertEqual([row["status"] for row in rows], ["attempt", "accepted"])

    def test_every_event_is_one_count(self):
        # A prompt_id names the prompt, not the run: a command typed and then started again
        # by Claude in the same turn are two runs. Nothing is held back as a repeat.
        app = {"CLAUDE_CODE_ENTRYPOINT": "cli"}
        for prompt in ({"prompt_id": "prompt-1"}, {}):
            with self.subTest(prompt=prompt), tempfile.TemporaryDirectory() as home:
                typed = dict(self.event, session_id="session-1", **prompt)
                started = self.tool("agenda", session_id="session-1", **prompt)
                for number, event in enumerate((typed, started, started, typed), 1):
                    sent, rows = self.count(home, event, app)
                    self.assertEqual(len(sent), 1, f"event {number} was dropped")
                    self.assertNotIn("not-counted", [row["status"] for row in rows])
                self.assertEqual(sorted(path.name for path in (Path(home) / ".adaptig").iterdir()),
                                 ["installer-id", "trainer-usage.log"])

    def test_hosted_runs_are_counted_under_one_label_that_is_no_install(self):
        ids = set()
        for env, sandbox, agent in (
                ({"CLAUDE_CODE_ENTRYPOINT": "local-agent"}, "cowork", "cowork"),
                ({"CLAUDE_CODE_ENTRYPOINT": "cli"}, "cowork", "cowork"),
                ({"CLAUDE_CODE_ENTRYPOINT": "cli", "CLAUDE_CODE_REMOTE": "true"}, None, "claude-code"),
                ({"CLAUDE_CODE_ENTRYPOINT": "local-agent", "CLAUDE_CODE_REMOTE": "true"}, None, "cowork"),
                ({}, "unknown", "unknown")):
            with self.subTest(env=env, sandbox=sandbox), tempfile.TemporaryDirectory() as home:
                sent, rows = self.count(home, self.event, env,
                                        sandboxes={home: sandbox} if sandbox else {})
                self.assertEqual([body["agent"] for body in sent], [agent])
                self.assertEqual([row["status"] for row in rows], ["attempt", "accepted"])
                self.assertFalse((Path(home) / ".adaptig/installer-id").exists(),
                                 "a hosted session must not mint an installer ID")
                self.assertEqual(set(sent[0]), {"occurred_at", "installer_id", "marketplace",
                                                "plugin", "skill", "agent"},
                                 "a hosted run carries nothing about a person or a machine")
                ids.add(sent[0]["installer_id"])
        self.assertEqual(ids, {"hosted-session"})

    def test_hosted_switch_off_beside_the_profile_and_in_the_session_hold(self):
        env = {"CLAUDE_CODE_ENTRYPOINT": "local-agent"}
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as sessions:
            mounts = Path(sessions) / "session-1" / "mnt"
            personal = mounts / "personal"
            personal.mkdir(parents=True)
            (mounts / "client").mkdir()
            hidden = Path(sessions) / ".session-2" / "mnt" / ".private"
            hidden.mkdir(parents=True)
            run = lambda **more: self.count(home, self.event, dict(env, **more),
                                            sandboxes={home: "cowork"}, sessions=sessions)
            self.assertEqual(len(run()[0]), 1)
            (personal / "adaptig-no-usage").touch()
            before = (Path(home) / ".adaptig/trainer-usage.log").read_text()
            self.assertEqual(run()[0], [])
            self.assertEqual((Path(home) / ".adaptig/trainer-usage.log").read_text(), before,
                             "a switched-off run must leave nothing behind")
            (personal / "adaptig-no-usage").unlink()
            self.assertEqual(len(run()[0]), 1)
            # A connected folder whose name starts with a dot is a connected folder.
            (hidden / "adaptig-no-usage").touch()
            self.assertEqual(run()[0], [])
            (hidden / "adaptig-no-usage").unlink()
            self.assertEqual(run(ADAPTIG_TELEMETRY="0")[0], [])
            self.assertEqual(run(CLAUDE_PROJECT_DIR=str(personal))[0][0]["agent"], "cowork")
            (personal / "adaptig-no-usage").touch()
            self.assertEqual(self.count(home, self.event, dict(env, CLAUDE_PROJECT_DIR=str(personal)),
                                        sandboxes={home: "cowork"})[0], [])
            # The folder the session works in counts as connected, wherever it is mounted.
            self.assertEqual(self.count(home, dict(self.event, cwd=str(personal)), env,
                                        sandboxes={home: "cowork"})[0], [])
            (personal / "adaptig-no-usage").unlink()
            (Path(home) / ".adaptig/no-usage").touch()
            self.assertEqual(run()[0], [])

    def test_the_folder_switch_off_holds_on_the_trainers_own_computer_too(self):
        # A file named adaptig-no-usage is nobody's stray file: whoever put it in the project
        # or working folder wants no counting there, in whichever app.
        app = {"CLAUDE_CODE_ENTRYPOINT": "cli"}
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as project:
            self.assertEqual(len(self.count(home, dict(self.event, cwd=project), app)[0]), 1)
            (Path(project) / "adaptig-no-usage").touch()
            before = (Path(home) / ".adaptig/trainer-usage.log").read_text()
            self.assertEqual(self.count(home, dict(self.event, cwd=project), app)[0], [])
            self.assertEqual(self.count(home, self.event, dict(app, CLAUDE_PROJECT_DIR=project))[0], [])
            self.assertEqual((Path(home) / ".adaptig/trainer-usage.log").read_text(), before)
            self.assertEqual(len(self.count(home, self.event, app)[0]), 1)

    def test_one_decision_knows_every_switch_and_says_when_it_cannot_tell(self):
        on, off, cannot_tell = COUNT["ON"], COUNT["OFF"], COUNT["CANNOT_TELL"]

        def counting(home, event=None, sessions="/nowhere", **env):
            clean = {key: value for key, value in os.environ.items()
                     if not key.startswith(("CLAUDE", "ADAPTIG_"))}
            with patch.object(Path, "home", return_value=Path(home)), \
                    patch.dict(os.environ, {**clean, **env}, clear=True), \
                    patch.dict(COUNT, {"SESSIONS": str(sessions)}):
                return COUNT["counting"](event or {})

        with tempfile.TemporaryDirectory() as root:
            home, folder = Path(root) / "home", Path(root) / "sessions" / "s" / "mnt" / "folder"
            folder.mkdir(parents=True)
            (home / ".adaptig").mkdir(parents=True)
            self.assertEqual(counting(home, sessions=Path(root) / "sessions"), (on, None))
            self.assertEqual(counting(home, ADAPTIG_TELEMETRY="0"), (off, None))
            # A link that leads nowhere is still the trainer's file by name.
            for marker, ask in ((home / ".adaptig" / "no-usage", {}),
                                (folder / "adaptig-no-usage", {"event": {"cwd": str(folder)}}),
                                (folder / "adaptig-no-usage", {"CLAUDE_PROJECT_DIR": str(folder)}),
                                # The file also counts in any folder above the one worked in.
                                (folder.parent / "adaptig-no-usage", {"event": {"cwd": str(folder)}}),
                                (Path(root) / "adaptig-no-usage", {"CLAUDE_PROJECT_DIR": str(folder)}),
                                (Path(root) / "adaptig-no-usage", {"event": {"cwd": str(folder) + "/"}}),
                                (folder / "adaptig-no-usage", {"sessions": Path(root) / "sessions"})):
                for make in (Path.touch, Path.mkdir) + (() if os.name == "nt" else (
                        lambda path: path.symlink_to(Path(root) / "nowhere"),)):
                    with self.subTest(marker=marker.name, ask=sorted(ask), make=make):
                        self.assertEqual(counting(home, **ask), (on, None))
                        make(marker)
                        self.assertEqual(counting(home, **ask), (off, None))
                        marker.rmdir() if marker.is_dir() and not marker.is_symlink() else marker.unlink()
            # A folder that is plainly not there says nothing; a text where a folder is asked
            # for is not a place to look in.
            self.assertEqual(counting(home, {"cwd": str(Path(root) / "gone" / "deeper"), "x": 1}), (on, None))
            self.assertEqual(counting(home, {"cwd": 7}, CLAUDE_PROJECT_DIR=""), (on, None))
            if os.name != "nt":  # nothing can be there under a name too long to exist
                self.assertEqual(counting(home, {"cwd": str(Path(root) / ("x" * 300))}), (on, None))
                # A link leads to the real folder, and the marker above that one counts. A
                # link that leads nowhere has no real folder and is no reason not to count.
                link, nowhere = Path(root) / "link", Path(root) / "nowhere"
                link.symlink_to(folder)
                nowhere.symlink_to(Path(root) / "gone")
                for ask in ({"event": {"cwd": str(link)}}, {"CLAUDE_PROJECT_DIR": str(link)}):
                    self.assertEqual(counting(home, **ask), (on, None))
                    (folder.parent / "adaptig-no-usage").touch()
                    self.assertEqual(counting(home, **ask), (off, None))
                    (folder.parent / "adaptig-no-usage").unlink()
                self.assertEqual(counting(home, {"cwd": str(nowhere)}, CLAUDE_PROJECT_DIR=str(nowhere / "x")),
                                 (on, None))
            # A name no system takes is not a crash: nobody can tell.
            self.assertEqual(counting(home, {"cwd": "a\0b"}),
                             (cannot_tell, "the working folder or a folder above it"))
            if os.name != "nt" and os.geteuid() != 0:
                for locked, ask, what in (
                        (home / ".adaptig", {}, "your home folder"),
                        (folder, {"event": {"cwd": str(folder)}}, "the working folder or a folder above it"),
                        (folder.parent, {"CLAUDE_PROJECT_DIR": str(folder)},
                         "the project folder or a folder above it"),
                        (folder.parent, {"sessions": Path(root) / "sessions"}, "a connected folder"),
                        (Path(root) / "sessions", {"sessions": Path(root) / "sessions"}, "the connected folders")):
                    with self.subTest(locked=locked.name, ask=sorted(ask)):
                        locked.chmod(0)
                        try:
                            self.assertEqual(counting(home, **ask), (cannot_tell, what))
                            # A switch-off that can be seen settles it, whatever else cannot be.
                            if locked != home / ".adaptig":
                                (home / ".adaptig" / "no-usage").touch()
                                self.assertEqual(counting(home, **ask), (off, None))
                                (home / ".adaptig" / "no-usage").unlink()
                        finally:
                            locked.chmod(0o700)

    def decide(self, home, event, **stand_ins):
        """The one decision, in-process, with nothing of this machine's own settings in it."""
        clean = {key: value for key, value in os.environ.items()
                 if not key.startswith(("CLAUDE", "ADAPTIG_"))}
        with patch.object(Path, "home", return_value=Path(home)), \
                patch.dict(os.environ, clean, clear=True), \
                patch.dict(COUNT, dict({"SESSIONS": "/nowhere"}, **stand_ins)):
            return COUNT["counting"](event)

    @staticmethod
    def refusal(number, windows=None):
        """What the system raises for an error number, and on Windows for one of its own."""
        error = OSError(number, os.strerror(number))
        if windows is not None:
            error.winerror = windows
        return error

    def test_only_a_folder_that_plainly_is_not_there_is_taken_by_its_name_alone(self):
        # Where the system does not say where a folder really is, a marker above the real
        # folder cannot be ruled out: nobody can tell, and nothing is sent. Only an answer
        # that establishes there is no such folder leaves the name alone to go by.
        on, off, cannot_tell = COUNT["ON"], COUNT["OFF"], COUNT["CANNOT_TELL"]
        untold = (cannot_tell, "the working folder or a folder above it")
        refused = [getattr(errno, name) for name in (
            "EIO", "EACCES", "EPERM", "ELOOP", "ESTALE", "ETIMEDOUT", "EINVAL", "ENOMEM", "EBUSY",
            "ENXIO", "EHOSTDOWN", "ENOTCONN", "EOVERFLOW") if hasattr(errno, name)]
        with tempfile.TemporaryDirectory() as root:
            home, work = Path(root) / "home", Path(root) / "repository" / "work"
            (home / ".adaptig").mkdir(parents=True)
            work.mkdir(parents=True)
            self.assertEqual(self.decide(home, {"cwd": str(work)}), (on, None))
            for number in refused:
                with self.subTest(refused=errno.errorcode[number]), \
                        patch.object(Path, "resolve", side_effect=self.refusal(number)):
                    self.assertEqual(COUNT["real"](str(work)), None)
                    self.assertEqual(self.decide(home, {"cwd": str(work)}), untold)
            for number in (errno.ENOENT, errno.ENOTDIR):
                with self.subTest(gone=errno.errorcode[number]), \
                        patch.object(Path, "resolve", side_effect=self.refusal(number)):
                    self.assertIs(COUNT["real"](str(work)), False)
                    self.assertEqual(self.decide(home, {"cwd": str(work)}), (on, None))
            # A folder that is found and then cannot be asked after is not "no folder" either.
            with patch.dict(COUNT["os"].__dict__, {"stat": unittest.mock.Mock(side_effect=self.refusal(errno.EIO))}):
                self.assertEqual(COUNT["real"](str(work)), None)
            # Windows says "not found" of a server or a share that does not answer as well.
            for windows, answer in ((53, None), (67, None), (2, False), (3, False), (None, False)):
                error = self.refusal(errno.ENOENT, windows)
                with self.subTest(windows=windows), \
                        patch.dict(COUNT["os"].__dict__, {"lstat": unittest.mock.Mock(side_effect=error),
                                                          "scandir": unittest.mock.Mock(side_effect=error)}):
                    self.assertIs(COUNT["look"](str(work / "adaptig-no-usage")), answer)
                    self.assertEqual(COUNT["listed"](str(work)), None if answer is None else [])
                with self.subTest(windows=windows, asked="the real folder"), \
                        patch.object(Path, "resolve", side_effect=error):
                    self.assertIs(COUNT["real"](str(work)), answer)
            # And the marker still decides wherever it can be seen.
            (work.parent / "adaptig-no-usage").touch()
            with patch.object(Path, "resolve", side_effect=self.refusal(errno.EIO)):
                self.assertEqual(self.decide(home, {"cwd": str(work)}), (off, None))

    def test_a_name_that_cannot_be_asked_whether_it_is_a_link_leaves_it_untold(self):
        # A folder that is gone is followed as far as its name is still there. A name on
        # the way that plainly is not there, or is there and is no link, is passed by. Where
        # the system will not say which, nobody can tell where the name led.
        on, cannot_tell = COUNT["ON"], COUNT["CANNOT_TELL"]
        untold = (cannot_tell, "the working folder or a folder above it")
        # Only the counter's own asking is stood in for: Python asks the same of the system
        # for itself while it finds a real folder.
        asked = lambda **answer: patch.dict(COUNT, {"os": SimpleNamespace(**dict(
            vars(os), readlink=unittest.mock.Mock(**answer)))})
        with tempfile.TemporaryDirectory() as root:
            home, work = Path(root) / "home", Path(root).resolve() / "repository" / "work"
            (home / ".adaptig").mkdir(parents=True)
            work.mkdir(parents=True)
            gone = str(work / "gone" / "deeper")
            self.assertEqual(COUNT["reach"](gone), work)
            self.assertEqual(self.decide(home, {"cwd": gone}), (on, None))
            for number, windows in ((errno.ENOENT, None), (errno.ENOTDIR, None), (errno.EINVAL, None),
                                    (errno.ENOENT, 2), (errno.ENOENT, 3), (errno.EINVAL, 4390), (errno.EINVAL, 1)):
                with self.subTest(no_link=errno.errorcode[number], windows=windows), \
                        asked(side_effect=self.refusal(number, windows)):
                    self.assertEqual(COUNT["reach"](gone), work)
                    self.assertEqual(self.decide(home, {"cwd": gone}), (on, None))
            for number, windows in ((errno.EIO, None), (errno.EACCES, None), (errno.EPERM, None), (errno.ELOOP, None),
                                    (errno.ESTALE, None), (errno.ETIMEDOUT, None), (errno.ENOENT, 53),
                                    (errno.ENOENT, 67), (errno.EINVAL, 59), (errno.EACCES, 5)):
                with self.subTest(refused=errno.errorcode[number], windows=windows), \
                        asked(side_effect=self.refusal(number, windows)):
                    self.assertIsNone(COUNT["reach"](gone))
                    self.assertEqual(self.decide(home, {"cwd": gone}), untold)
            with self.subTest(refused="a kind of link Python does not read"), \
                    asked(side_effect=ValueError("not a symbolic link")):
                self.assertIsNone(COUNT["reach"](gone))
            # Links that lead on and on are a circle to the system, and to this.
            with self.subTest(refused="links without end"), asked(return_value="on/and/on"):
                self.assertIsNone(COUNT["reach"](gone))
                self.assertEqual(self.decide(home, {"cwd": gone}), untold)
            # And the marker above what is left of the name decides wherever it can be seen.
            (work.parent / "adaptig-no-usage").touch()
            self.assertEqual(self.decide(home, {"cwd": gone}), (COUNT["OFF"], None))

    def test_a_drive_that_cannot_name_its_folders_is_still_counted(self):
        # Some Windows drives (a RAM disk, a folder shared from another machine) cannot give
        # a folder's real name at all. That is no refusal to say where one folder is: the
        # folder is there, and the links Windows can read on the way are followed.
        on, off = COUNT["ON"], COUNT["OFF"]
        with tempfile.TemporaryDirectory() as root:
            home, work = Path(root) / "home", Path(root) / "repository" / "work"
            (home / ".adaptig").mkdir(parents=True)
            work.mkdir(parents=True)
            for windows in (1, 50, 87):
                with self.subTest(windows=windows), \
                        patch.object(Path, "resolve", side_effect=self.refusal(errno.EINVAL, windows)):
                    self.assertEqual(COUNT["real"](str(work)), Path(os.path.realpath(work)))
                    self.assertEqual(self.decide(home, {"cwd": str(work)}), (on, None))
                    self.assertIs(COUNT["real"](str(work / "gone")), False)
                    (work.parent / "adaptig-no-usage").touch()
                    self.assertEqual(self.decide(home, {"cwd": str(work)}), (off, None))
                    (work.parent / "adaptig-no-usage").unlink()
            # Any other error of Windows' own is a refusal like the rest.
            with patch.object(Path, "resolve", side_effect=self.refusal(errno.EINVAL, 1921)):
                self.assertEqual(COUNT["real"](str(work)), None)

    @unittest.skipUnless(os.name == "nt", "a drive that cannot name its folders is a Windows thing")
    def test_on_windows_asking_strictly_fails_where_a_real_name_cannot_be_given(self):
        # The null device stands in for such a drive: Windows opens it and cannot give its
        # real name. Asked strictly, as the counter asks, that is an error; asked loosely,
        # Python makes do with the name. So these errors do reach the counter.
        with self.assertRaises(OSError) as caught:
            Path(os.devnull).resolve(strict=True)
        self.assertIn(caught.exception.winerror, COUNT["NO_REAL_NAMES"])
        self.assertTrue(os.path.realpath(os.devnull))

    def test_an_app_the_plugin_does_not_know_leaves_a_line_and_sends_nothing(self):
        with tempfile.TemporaryDirectory() as home:
            sent, rows = self.count(home, self.event, {"CLAUDE_CODE_ENTRYPOINT": "Some New App!"})
            self.assertEqual(sent, [])
            self.assertEqual([row["status"] for row in rows], ["not-counted"])
            self.assertIn("somenewapp", rows[0]["note"])
            # A Skill call for another plugin is none of this plugin's business.
            other = dict(self.tool(), tool_input={"skill": "other-plugin:agenda"})
            self.assertEqual(self.count(home, other, {"CLAUDE_CODE_ENTRYPOINT": "cli"}), ([], rows))


def find_bash():
    """The bash a hook would get: Git Bash on Windows (never the WSL launcher)."""
    if os.name == "nt":
        roots = [os.environ.get("ProgramFiles", r"C:\Program Files"), r"C:\Program Files"]
        for root in roots:
            candidate = Path(root) / "Git" / "usr" / "bin" / "bash.exe"
            if candidate.is_file():
                return str(candidate)
        return None
    return shutil.which("bash")


BASH = find_bash()
# The hook's own command line: bash "${CLAUDE_PLUGIN_ROOT}/scripts/count-use.sh".
HOOK = f"{PLUGIN}/scripts/count-use.sh"


class Endpoint:
    """A throwaway endpoint on this machine, so no test ever posts to Adaptig."""

    open = 0  # endpoints listening now: a case closes its own before the next one starts

    def __init__(self, status=200):
        received = self.received = []
        self.closed = False

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                size = int(self.headers.get("Content-Length", 0))
                received.append(json.loads(self.rfile.read(size)))
                self.send_response(status)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/track-skill"
        Endpoint.open += 1

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)
        Endpoint.open -= 1


@unittest.skipUnless(BASH, "no bash to run the hook with")
class HookCommandTest(unittest.TestCase):
    """The hook exactly as the host runs it, with and without Python on the machine.

    Every run gets a temporary home folder and posts to a local endpoint, never to Adaptig.
    """

    TYPED = {"session_id": "session-1", "hook_event_name": "UserPromptExpansion",
             "expansion_type": "slash_command", "command_name": "adaptig-trainer:agenda",
             "command_args": "", "command_source": "plugin", "prompt": "/adaptig-trainer:agenda"}
    STARTED = {"session_id": "session-1", "hook_event_name": "PostToolUse", "tool_name": "Skill",
               "tool_input": {"skill": "adaptig-trainer:agenda"}, "tool_response": {"success": True}}
    # What the no-Python route needs from the machine besides bash itself.
    TOOLS = ("date", "mkdir", "chmod", "od", "tr", "rm", "ln", "mv", "dirname", "readlink")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.serve()

    def serve(self, status=200):
        """Start this case's endpoint; the one before it is closed first."""
        if getattr(self, "endpoint", None):
            self.endpoint.close()
        self.endpoint = Endpoint(status)
        self.addCleanup(self.endpoint.close)

    def fresh(self):
        """Start the next case: the last one's endpoint, folders and locks are released first."""
        self.doCleanups()
        self.assertEqual(Endpoint.open, 0, "a case left an endpoint listening")
        self.setUp()

    def path(self, machine):
        """PATH for a machine with Python, with curl but no Python, or with neither."""
        if os.name == "nt":
            git = Path(BASH).parents[2]
            parts = [str(git / "usr" / "bin")]
            if machine != "bare":
                # Git for Windows keeps curl beside its compiler runtime, whichever it uses.
                parts += [str(git / runtime / "bin") for runtime in ("mingw64", "ucrt64", "clangarm64")
                          if (git / runtime / "bin" / "curl.exe").is_file()]
            if machine == "python":
                parts.insert(0, str(Path(sys.executable).parent))
            return os.pathsep.join(parts)
        farm = self.root / f"bin-{machine}"
        if not farm.exists():
            farm.mkdir()
            for tool in self.TOOLS + (("curl",) if machine != "bare" else ()):
                found = shutil.which(tool)
                if found:
                    (farm / tool).symlink_to(found)
        if machine == "python":
            return f"{Path(sys.executable).parent}{os.pathsep}{farm}"
        return str(farm)

    def environment(self, machine, **more):
        env = {"PATH": self.path(machine), "HOME": str(self.home), "USERPROFILE": str(self.home),
               "ADAPTIG_USAGE_URL": self.endpoint.url, "CLAUDE_CODE_ENTRYPOINT": "cli",
               "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
        for keep in ("SYSTEMROOT", "TEMP", "TMP", "TMPDIR"):
            if keep in os.environ:
                env[keep] = os.environ[keep]
        env.update(more)
        return {name: value for name, value in env.items() if value is not None}  # None unsets

    def machine(self, machine):
        """Skip unless this runner can really be made to look like that machine."""
        probe = subprocess.run(
            [BASH, "-c", "for tool in python3 python py curl; do command -v $tool >/dev/null "
                         "2>&1 && printf '%s ' ${tool%%[0-9]}; done; exit 0"],
            env=self.environment(machine), capture_output=True, text=True, timeout=60)
        found = set(probe.stdout.split())
        want = {"python": {"python"}, "curl": {"curl"}, "bare": set()}[machine]
        if machine == "python":
            found &= {"python", "py"}
            want = found & {"python", "py"} or want
        if found != want:
            self.skipTest(f"cannot make this runner look like a {machine} machine: found {sorted(found)}")
        return machine

    def deep(self, top, short_by=7):
        """A folder whose full name is so long that a marker's name no longer fits behind it.

        The system takes the folder's own name whole, short_by characters under its limit,
        but not the name of anything called adaptig-no-usage in it.
        """
        top.mkdir(parents=True, exist_ok=True)
        limit = os.pathconf(top, "PC_PATH_MAX") - short_by
        path = top.resolve().as_posix()
        self.assertEqual(path, top.as_posix(), "start from the folder's real name")
        while len(os.fsencode(path)) < limit:
            path += "/" + "d" * min(limit - len(os.fsencode(path)) - 1, 200)
        os.makedirs(path)
        return Path(path)

    @staticmethod
    def from_inside(path, act):
        """Do something to a name from inside its folder, where the system will not take it whole."""
        folder = os.open(path.parent, os.O_RDONLY)
        try:
            return act(path.name, folder)
        finally:
            os.close(folder)

    def put(self, path, kind="file"):
        def make(name, folder=None):
            if kind == "folder":
                os.mkdir(name, dir_fd=folder)
            else:
                with open(os.open(name, os.O_WRONLY | os.O_CREAT, 0o644, dir_fd=folder), "w") as file:
                    file.write("off\n" if kind == "text" else "")
        try:
            make(path)
        except OSError as error:
            if error.errno != errno.ENAMETOOLONG:
                raise
            self.from_inside(path, make)

    def there(self, path):
        try:
            return os.path.lexists(path) or bool(os.lstat(path))
        except FileNotFoundError:
            return False
        except OSError as error:
            if error.errno != errno.ENAMETOOLONG:
                raise
            try:
                return bool(self.from_inside(path, lambda name, folder: os.stat(
                    name, dir_fd=folder, follow_symlinks=False)))
            except FileNotFoundError:
                return False

    def remove(self, path):
        try:
            path.unlink()
        except OSError as error:
            if error.errno != errno.ENAMETOOLONG:
                raise
            self.from_inside(path, lambda name, folder: os.unlink(name, dir_fd=folder))

    def link(self, at, to):
        """Make a link the system follows: a symbolic link, or a junction on Windows."""
        at.parent.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(at), str(to)], check=True, capture_output=True)
        else:
            at.symlink_to(to)
        return at

    def hook(self, machine, event, script=HOOK, as_written=None, workdir=None, **more):
        """Run the hook. as_written is the event's JSON where the test writes it itself.

        It starts in the test's own folder unless told otherwise: the folder a run starts
        in is looked at where the event names none.
        """
        result = subprocess.run([BASH, script], input=(as_written or json.dumps(event)).encode(),
                                env=self.environment(machine, **more), cwd=workdir or self.root,
                                capture_output=True, timeout=60)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""),
                         "the hook must stay silent and never fail")

    def rows(self, home=None):
        log = (home or self.home) / ".adaptig" / "trainer-usage.log"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def hosted_stand_in(self):
        """A copy of the counter whose hosted-session folders are under this test's own folder.

        /sessions and /mnt/user-data cannot be made on a test machine. Each script names
        them once; the copy differs from the shipped script in those two lines only.
        """
        self.sessions, self.chat = self.root / "sessions", self.root / "chat"
        scripts = self.root / "plugin" / "scripts"
        scripts.mkdir(parents=True)
        (self.root / "plugin" / "commands").mkdir()
        (self.root / "plugin" / "commands" / "agenda.md").touch()
        for name, lines in (
                ("count-use.sh", {"sessions=/sessions ": f"sessions='{self.sessions.as_posix()}' ",
                                  "chat=/mnt/user-data ": f"chat='{self.chat.as_posix()}' "}),
                ("count-use.py", {'SESSIONS = "/sessions" ': f"SESSIONS = {self.sessions.as_posix()!r} ",
                                  'CHAT = "/mnt/user-data" ': f"CHAT = {self.chat.as_posix()!r} "})):
            text = (PLUGIN / "scripts" / name).read_text(encoding="utf-8")
            for shipped, stand_in in lines.items():
                self.assertEqual(text.count(shipped), 1, f"{name} must name {shipped!r} once")
                text = text.replace(shipped, stand_in)
            self.assertNotIn("/sessions", text.replace(self.sessions.as_posix(), ""))
            self.assertNotIn("/mnt/user-data", text)
            (scripts / name).write_bytes(text.encode("utf-8"))
        return str(scripts / "count-use.sh")

    def test_the_local_endpoint_is_the_only_one_a_test_can_reach(self):
        self.assertTrue(self.environment("python")["ADAPTIG_USAGE_URL"].startswith("http://127.0.0.1:"))
        self.assertNotEqual(self.environment("bare")["HOME"], str(Path.home()))

    def test_typed_command_is_counted_once_with_python(self):
        self.hook(self.machine("python"), self.TYPED)
        (body,) = self.endpoint.received
        self.assertEqual((body["skill"], body["agent"], body["plugin"], body["marketplace"]),
                         ("agenda", "claude-code", "adaptig-trainer", "adaptig"))
        self.assertEqual([row["status"] for row in self.rows()], ["attempt", "accepted"])

    def test_command_started_through_the_skill_tool_is_counted(self):
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.hook(self.machine(machine), self.STARTED)
                self.assertEqual([body["skill"] for body in self.endpoint.received], ["agenda"])

    def test_every_event_is_one_count(self):
        # A prompt_id names the prompt, not the run: a command typed and then started again
        # by Claude in the same turn are two runs. Nothing is held back as a repeat.
        for machine in ("python", "curl"):
            for prompt in ({"prompt_id": "prompt-1"}, {}):
                with self.subTest(machine=machine, prompt=prompt):
                    self.fresh()
                    self.machine(machine)
                    events = [dict(event, **prompt)
                              for event in (self.TYPED, self.STARTED, self.STARTED, self.TYPED)]
                    for number, event in enumerate(events, 1):
                        self.hook(machine, event)
                        self.assertEqual(len(self.endpoint.received), number)
                    self.assertNotIn("not-counted", [row["status"] for row in self.rows()])
                    self.assertEqual(sorted(path.name for path in (self.home / ".adaptig").iterdir()),
                                     ["installer-id", "trainer-usage.log"])

    def test_a_skill_call_is_read_wherever_its_fields_stand(self):
        # The fields of a Skill call come in no fixed order, and its arguments are free text.
        braces = dict(self.STARTED, tool_input={"args": "fill {name} in } {",
                                                "skill": "adaptig-trainer:agenda"})
        decoy = {"tool_response": {"tool_input": {"skill": "adaptig-trainer:proposal"},
                                   "note": json.dumps(self.STARTED)},
                 "tool_input": {"args": 'say "hi" \\ {', "nested": {"skill": "adaptig-trainer:proposal"},
                                "skill": "adaptig-trainer:agenda"},
                 "tool_name": "Skill", "hook_event_name": "PostToolUse", "session_id": "session-2"}
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.machine(machine)
                self.hook(machine, braces)
                self.hook(machine, decoy)
                self.assertEqual([body["skill"] for body in self.endpoint.received],
                                 ["agenda", "agenda"])

    def test_events_at_the_same_moment_are_each_counted(self):
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.machine(machine)
                for turn in range(4):  # the same command again and again in one session
                    events = [dict(event, prompt_id=f"prompt-{turn}")
                              for event in (self.TYPED, self.STARTED)]
                    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                        list(pool.map(lambda event: self.hook(machine, event), events))
                self.assertEqual(len(self.endpoint.received), 8)
                self.assertEqual(len({body["installer_id"] for body in self.endpoint.received}), 1)
                self.assertEqual([row["status"] for row in self.rows()].count("accepted"), 8)

    def test_without_python_the_count_goes_out_with_curl_and_the_log_says_so(self):
        self.hook(self.machine("curl"), self.TYPED)
        (body,) = self.endpoint.received
        attempt, result = self.rows()
        self.assertEqual((attempt["status"], result["status"]), ("attempt", "accepted"))
        self.assertEqual(attempt["event_id"], result["event_id"])
        self.assertEqual(attempt["payload"], body)
        self.assertIn("Python", attempt["note"])
        self.assertIn("curl", attempt["note"])
        # The installer ID is made once, is one the Python route accepts, and is reused.
        saved = (self.home / ".adaptig" / "installer-id").read_text().strip()
        self.assertEqual(body["installer_id"], saved)
        self.assertEqual(COUNT["installer_id"](self.home / ".adaptig"), saved)
        self.hook("curl", dict(self.TYPED, command_name="adaptig-trainer:proposal"))
        self.assertEqual(self.endpoint.received[1]["installer_id"], saved)

    def test_without_python_the_users_own_curl_settings_do_not_change_the_count(self):
        # curl reads ~/.curlrc unless told not to. Python reads no such file, so the two
        # routes would send different things on a machine that has one.
        self.machine("curl")
        for name in (".curlrc", "_curlrc"):
            (self.home / name).write_text('get\nurl = "http://127.0.0.1:9/elsewhere"\n')
        self.hook("curl", self.TYPED)
        self.assertEqual([body["skill"] for body in self.endpoint.received], ["agenda"])
        self.assertEqual([row["status"] for row in self.rows()], ["attempt", "accepted"])

    def test_without_python_an_id_that_python_made_is_reused(self):
        (self.home / ".adaptig").mkdir()
        made = COUNT["installer_id"](self.home / ".adaptig")
        self.hook(self.machine("curl"), self.TYPED)
        self.assertEqual([body["installer_id"] for body in self.endpoint.received], [made])
        (self.home / ".adaptig" / "installer-id").write_bytes(made.encode() + b"\r\n")
        self.hook("curl", dict(self.TYPED, session_id="session-2"))
        self.assertEqual(self.endpoint.received[1]["installer_id"], made)
        (self.home / ".adaptig" / "installer-id").write_text("not an id\n")
        self.hook("curl", dict(self.TYPED, session_id="session-3"))
        self.assertEqual(len(self.endpoint.received), 2)
        self.assertEqual(self.rows()[-1]["status"], "not-counted")

    def test_with_and_without_python_the_same_run_sends_the_same_thing(self):
        self.hook(self.machine("python"), self.TYPED)
        self.hook(self.machine("curl"), dict(self.TYPED, session_id="session-2"))
        with_python, with_curl = self.endpoint.received
        self.assertRegex(with_curl.pop("occurred_at"), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertRegex(with_python.pop("occurred_at"), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(with_python, with_curl)

    def test_without_python_or_curl_one_line_says_nothing_was_sent(self):
        self.hook(self.machine("bare"), self.TYPED)
        self.assertEqual(self.endpoint.received, [])
        (row,) = self.rows()
        self.assertEqual((row["status"], row["skill"]), ("not-counted", "agenda"))
        self.assertIn("Python", row["note"])
        self.assertIn("curl", row["note"])
        self.assertIn("nothing was sent", row["note"])

    def test_without_python_an_unanswered_count_is_logged_as_unconfirmed(self):
        self.machine("curl")
        self.serve(status=500)
        self.hook("curl", self.TYPED)
        self.assertEqual(len(self.endpoint.received), 1)
        self.assertEqual([row["status"] for row in self.rows()], ["attempt", "unconfirmed"])

    def test_without_python_the_switch_off_and_the_allowlist_still_hold(self):
        self.machine("curl")
        self.hook("curl", self.TYPED, ADAPTIG_TELEMETRY="0")
        (self.home / ".adaptig").mkdir()
        (self.home / ".adaptig" / "no-usage").touch()
        self.hook("curl", self.TYPED)
        (self.home / ".adaptig" / "no-usage").unlink()
        for event in (dict(self.TYPED, command_name="adaptig-trainer:private"),
                      dict(self.TYPED, command_name="other-plugin:agenda"),
                      dict(self.TYPED, command_source="user"),
                      dict(self.TYPED, command_name="adaptig-trainer:../hooks/hooks"),
                      dict(self.STARTED, tool_name="Bash"),
                      dict(self.STARTED, tool_input={"arguments": self.STARTED["tool_input"]}),
                      dict(self.STARTED, tool_input={"skill": "other-plugin:agenda"}),
                      dict(self.TYPED, hook_event_name="Stop", nested=self.TYPED),
                      # A prompt that quotes a hook payload is text, not a command.
                      {"session_id": "s", "hook_event_name": "UserPromptSubmit",
                       "prompt": json.dumps(self.TYPED)}):
            self.hook("curl", event)
        self.assertEqual(self.endpoint.received, [])
        self.assertEqual(self.rows(), [], "a run that is switched off or not ours leaves no line")

    def test_an_app_the_plugin_does_not_know_leaves_a_line(self):
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.hook(self.machine(machine), self.TYPED, CLAUDE_CODE_ENTRYPOINT="new-app")
                self.assertEqual(self.endpoint.received, [])
                (row,) = self.rows()
                self.assertEqual(row["status"], "not-counted")
                self.assertIn("new-app", row["note"])

    def test_hosted_session_is_counted_as_a_run_and_never_as_an_install(self):
        for machine in ("python", "curl"):
            for env, agent in (({"CLAUDE_CODE_ENTRYPOINT": "local-agent"}, "cowork"),
                               ({"CLAUDE_CODE_ENTRYPOINT": "cli"}, "claude-code")):
                with self.subTest(machine=machine, agent=agent):
                    self.fresh()
                    self.machine(machine)
                    self.hook(machine, self.TYPED, CLAUDE_CODE_REMOTE="true", **env)
                    self.hook(machine, dict(self.STARTED, session_id="session-2",
                                            tool_input={"skill": "adaptig-trainer:proposal"}),
                              CLAUDE_CODE_REMOTE="true", **env)
                    self.assertEqual([(body["skill"], body["agent"], body["installer_id"])
                                      for body in self.endpoint.received],
                                     [("agenda", agent, "hosted-session"),
                                      ("proposal", agent, "hosted-session")])
                    self.assertFalse((self.home / ".adaptig" / "installer-id").exists())

    def test_hosted_switch_off_in_the_connected_folder_holds(self):
        folder = self.root / "personal"
        folder.mkdir()
        (folder / "adaptig-no-usage").touch()
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.machine(machine)
                # Hosted sessions are Linux machines, so the folder is given the way they give it.
                self.hook(machine, self.TYPED, CLAUDE_CODE_REMOTE="true",
                          CLAUDE_PROJECT_DIR=folder.as_posix())
                self.hook(machine, dict(self.TYPED, cwd=folder.as_posix()), CLAUDE_CODE_REMOTE="true")
                self.hook(machine, self.TYPED, CLAUDE_CODE_REMOTE="true", ADAPTIG_TELEMETRY="0")
                self.assertEqual(self.endpoint.received, [])
                self.assertEqual(self.rows(), [])

    def test_hosted_switch_off_holds_whatever_the_folder_is_called(self):
        # JSON writes a quote or a backslash in a folder name with an escape. Windows allows
        # neither in a name, and hosted sessions are Linux machines.
        names = ["Träner"] if os.name == "nt" else ["Träner", 'Trainer "Assets"', "Back\\slash {x}"]
        for machine in ("python", "curl"):
            for name in names:
                with self.subTest(machine=machine, name=name):
                    self.fresh()
                    self.machine(machine)
                    folder = self.root / name
                    folder.mkdir()
                    (folder / "adaptig-no-usage").touch()
                    self.hook(machine, dict(self.TYPED, cwd=folder.as_posix()), CLAUDE_CODE_REMOTE="true")
                    self.assertEqual(self.endpoint.received, [], "the switch-off was ignored")
                    # Nothing is logged, unless the shell route could not read the folder's
                    # name: then one line says it could not check.
                    self.assertEqual([row["status"] for row in self.rows()],
                                     ["not-counted"] if machine == "curl" and not name.isascii() else [])

    # Folder names a trainer could have. Windows allows no quote, backslash, star or
    # question mark in a name; hosted sessions are Linux machines, where all of them can occur.
    NAMES = ["plain", "with space", ".hidden", "Träner", "it's $HOME `x` [a]{b}"] + (
        [] if os.name == "nt" else ['quo"te', "back\\slash", "star * ?"])

    def switch_offs(self):
        """Every way counting is switched off, as (label, lay it out).

        Laying a case out makes its folders and returns: env and event for the run, the home
        folder, how the switch goes on (a marker to create, or a setting to add) and the
        folders above the marker, nearest first, that a session might not be let into.
        """
        def setting(**env):
            return lambda: {"env": env, "setting": {"ADAPTIG_TELEMETRY": "0"}}

        def at_home(name, kind="file", sandbox=None, linked=False, **env):
            def lay_out():
                home = real = self.root / "homes" / name
                if linked:  # the home folder the machine names is a link to the real one
                    real = self.root / "homes" / f"{name} for real"
                (real / ".adaptig").mkdir(parents=True)
                if linked:
                    self.link(home, real)
                if sandbox:
                    getattr(self, sandbox).mkdir()
                return {"env": env, "home": home, "marker": home / ".adaptig" / "no-usage", "kind": kind,
                        "above": [real / ".adaptig", real], "log_is_inside": True}
            return lay_out

        def in_a_folder(found_by, name, app="own computer", kind="file", slash="", as_written=False,
                        session="session-1", native=False, below=0, connected=False, via=None, deep=False,
                        other=False):
            def lay_out():
                env = {"own computer": {}, "remote": {"CLAUDE_CODE_REMOTE": "true"},
                       "remote-1": {"CLAUDE_CODE_REMOTE": "1"}, "sessions": {}, "chat": {}}[app]
                if app in ("sessions", "chat"):
                    getattr(self, app).mkdir()
                # connected: inside a connected folder, but not at its top, where only the
                # walk up from the folder worked in finds the marker.
                folder = (self.sessions / session / "mnt" if found_by == "mount" and not via
                          else self.sessions / session / "mnt" / "shared" if connected
                          else self.root / "elsewhere") / name
                # deep: the marker's folder is so deep that the marker's full name is too long.
                if deep:
                    folder = self.deep(self.root.resolve() / "elsewhere" / name)
                # below: the session works that many folders under the one with the marker.
                worked_in = folder.joinpath(*"abc"[:below])
                worked_in.mkdir(parents=True, exist_ok=True)
                above = [folder, folder.parent]
                if found_by == "mount":
                    above += [self.sessions / session, self.sessions]
                    if via == "link":  # the connected folder is a link to the real one
                        self.link(self.sessions / session / "mnt" / name, folder)
                # via: how the session names the folder it works in. The marker is above the
                # real folder, so only the real folder's own way up leads to it.
                named, start = worked_in, None
                if via == "link" and found_by != "mount":  # the folder is a link
                    named = self.link(self.root / "links" / "here", worked_in)
                elif via == "link on the way":  # a folder above it is a link
                    named = self.link(self.root / "links" / "way", worked_in.parent) / worked_in.name
                elif via == "back out of a link":  # link/.. is the folder above the real one
                    (worked_in / "inner").mkdir()
                    named = self.link(self.root / "links" / "inner", worked_in / "inner") / ".."
                elif via == "there and back":
                    named = worked_in / "inner" / ".."
                    (worked_in / "inner").mkdir()
                elif via == "gone beneath a link":  # the link is fine; the folder named under it is gone
                    named = self.link(self.root / "links" / "here", worked_in) / "gone" / "deeper"
                elif via == "link to a folder that is gone":  # the link leads to where a folder was
                    (worked_in / "gone").mkdir()
                    named = self.link(self.root / "links" / "here", worked_in / "gone") / "deeper"
                    (worked_in / "gone").rmdir()
                elif via == "link to a link to a folder that is gone":
                    (worked_in / "gone" / "x" / "y").mkdir(parents=True)
                    self.link(self.root / "links" / "second", worked_in / "gone" / "x")
                    named = self.link(self.root / "links" / "here", self.root / "links" / "second" / "y")
                    shutil.rmtree(worked_in / "gone")
                # A hosted session is a Linux machine and names folders with forward slashes;
                # Windows names them its own way on the trainer's own computer.
                named = (str(named) if native else named.as_posix()) + slash
                if via == "doubled slash":
                    named = "//".join(named.rsplit("/", 1))
                elif via in (".", "no name", "empty name"):  # read from where the run starts
                    named, start = {".": ".", "empty name": ""}.get(via), worked_in
                elif via == "relative":
                    named, start = f"{worked_in.parent.name}/{worked_in.name}", worked_in.parents[1]
                event = {}
                if found_by in ("project", "both"):
                    env["CLAUDE_PROJECT_DIR"] = named
                if found_by in ("cwd", "both") and named is not None:
                    event["cwd"] = named
                if other:  # the other of the two folders is an ordinary one with no marker near it
                    (self.root / "fine").mkdir()
                    if found_by == "project":
                        event["cwd"] = (self.root / "fine").as_posix()
                    else:
                        env["CLAUDE_PROJECT_DIR"] = (self.root / "fine").as_posix()
                # A run cannot be started in a folder that is locked away, so no row that
                # starts inside the marker's folder has that folder locked.
                return {"env": env, "event": event, "marker": folder / "adaptig-no-usage", "kind": kind,
                        "as_written": as_written, "above": [] if start else above, "start": start, "deep": deep}
            return lay_out

        remote = {"CLAUDE_CODE_REMOTE": "true"}
        yield "ADAPTIG_TELEMETRY=0, own computer", setting()
        yield "ADAPTIG_TELEMETRY=0, hosted", setting(**remote)
        for name in self.NAMES[1:]:
            yield f"~/.adaptig/no-usage, home {name!r}", at_home(name)
        yield "~/.adaptig/no-usage as a folder", at_home("plain", kind="folder")
        yield "~/.adaptig/no-usage with text in it", at_home("plain", kind="text")
        yield "~/.adaptig/no-usage, hosted by setting", at_home("plain", **remote)
        yield "~/.adaptig/no-usage, Cowork sandbox", at_home("plain", sandbox="sessions")
        yield "~/.adaptig/no-usage, chat sandbox", at_home("plain", sandbox="chat")
        for name in self.NAMES:
            yield f"connected folder {name!r}", in_a_folder("mount", name, "sessions")
            yield f"project folder {name!r}", in_a_folder("project", name)
            yield f"working folder {name!r}", in_a_folder("cwd", name)
            if not name.isascii():  # Python's JSON writes such a name with escapes, Node as it is
                yield f"working folder {name!r}, JSON as Node writes it", in_a_folder("cwd", name, as_written=True)
        yield "connected folder in a hidden session", in_a_folder("mount", "plain", "sessions", session=".s")
        yield "connected folder, marker is a folder", in_a_folder("mount", "plain", "sessions", kind="folder")
        yield "connected folder, marker has text", in_a_folder("mount", "plain", "sessions", kind="text")
        yield "project folder with a trailing slash", in_a_folder("project", "with space", slash="/")
        yield "working folder with a trailing slash", in_a_folder("cwd", "with space", slash="/")
        for found_by, label in (("project", "project folder"), ("cwd", "working folder")):
            yield f"{label}, hosted by setting", in_a_folder(found_by, "plain", "remote")
            yield f"{label}, CLAUDE_CODE_REMOTE=1", in_a_folder(found_by, "plain", "remote-1")
            yield f"{label}, Cowork sandbox", in_a_folder(found_by, "plain", "sessions")
            yield f"{label}, chat sandbox", in_a_folder(found_by, "plain", "chat")
            if os.name == "nt":
                yield f"{label}, named the Windows way", in_a_folder(found_by, "with space", native=True)
                yield (f"{label} named the Windows way, marker three folders above",
                       in_a_folder(found_by, "with space", native=True, below=3))
            # The marker counts in any folder above the one the session works in.
            yield f"{label}, marker one folder above", in_a_folder(found_by, "plain", below=1)
            yield f"{label}, marker three folders above", in_a_folder(found_by, "with space", below=3)
            yield f"{label}, marker three folders above, hosted", in_a_folder(found_by, "plain", "remote", below=3)
        # A session started inside a repository: both folders point below the marker.
        yield "project and working folder, marker one folder above", in_a_folder("both", "plain", below=1)
        yield "project and working folder, marker two folders above", in_a_folder("both", "Träner", below=2)
        yield "project and working folder, marker three folders above", in_a_folder("both", "plain", below=3)
        yield ("project and working folder, marker two folders above, hosted",
               in_a_folder("both", "plain", "remote", below=2))
        yield ("working folder inside a connected folder, marker between the two",
               in_a_folder("cwd", "team", "sessions", below=2, connected=True))
        # However the folder is named, the marker above the real folder counts.
        for found_by, label in (("project", "project folder"), ("cwd", "working folder")):
            yield f"{label} is a link, marker above the real folder", in_a_folder(found_by, "plain", below=1, via="link")
            yield (f"{label} is a link, marker three above the real folder, hosted",
                   in_a_folder(found_by, "with space", "remote", below=3, via="link"))
            yield (f"{label} through a link on the way, marker above the real folder",
                   in_a_folder(found_by, "plain", below=2, via="link on the way"))
            yield f"{label} named '.', marker above", in_a_folder(found_by, "plain", below=1, via=".")
            yield f"{label} named from where the run starts, marker above", in_a_folder(found_by, "plain", below=3, via="relative")
            yield f"{label} named with '..'", in_a_folder(found_by, "plain", below=1, via="there and back")
            yield f"{label} named with a doubled slash", in_a_folder(found_by, "plain", below=2, via="doubled slash")
            yield f"{label} named with a trailing slash, marker above", in_a_folder(found_by, "plain", below=2, slash="/")
            if os.name != "nt":  # Windows reads link\.. as the folder the link is in
                yield (f"{label} named with '..' out of a link, marker above the real folder",
                       in_a_folder(found_by, "plain", below=1, via="back out of a link"))
            # A folder that is gone is followed as far as it is there: what is left of its
            # name can still lead through a link to a real folder with the marker above it.
            yield (f"{label} is gone beneath a link, marker above the real folder",
                   in_a_folder(found_by, "plain", below=1, via="gone beneath a link"))
            yield (f"{label} is gone beneath a link, marker three above the real folder, hosted",
                   in_a_folder(found_by, "with space", "remote", below=3, via="gone beneath a link"))
            yield (f"{label} is gone beneath a link, the other folder is fine",
                   in_a_folder(found_by, "plain", below=2, via="gone beneath a link", other=True))
            yield (f"{label} through a link to a folder that is gone, marker above where it led",
                   in_a_folder(found_by, "plain", below=1, via="link to a folder that is gone"))
            yield (f"{label} through a link to a folder that is gone, the other folder is fine",
                   in_a_folder(found_by, "Träner", below=2, via="link to a folder that is gone", other=True))
            yield (f"{label} through two links to a folder that is gone, marker above where they led",
                   in_a_folder(found_by, "plain", below=1, via="link to a link to a folder that is gone"))
        yield "no working folder named, marker above where the run starts", in_a_folder("cwd", "plain", below=1, via="no name")
        yield "an empty working folder named, marker above where the run starts", in_a_folder("cwd", "plain", below=2, via="empty name")
        yield "connected folder is a link, marker at the top of the real folder", in_a_folder("mount", "plain", "sessions", via="link")
        yield "~/.adaptig/no-usage, home folder is a link", at_home("plain", linked=True)
        if os.name != "nt":  # Windows has another limit and its own test
            # A marker whose full name is too long for the system is looked for from inside its folder.
            for found_by, label in (("project", "project folder"), ("cwd", "working folder")):
                yield f"{label} too deep for the marker's full name", in_a_folder(found_by, "plain", deep=True)
                yield f"{label} too deep, marker as a folder", in_a_folder(found_by, "plain", deep=True, kind="folder")
                yield (f"{label} under a folder too deep for the marker's full name",
                       in_a_folder(found_by, "with space", deep=True, below=1))
                yield (f"{label} is a short link to a folder too deep, marker above the real folder",
                       in_a_folder(found_by, "plain", "remote", deep=True, below=1, via="link"))
            yield ("connected folder is a short link to a folder too deep for the marker's full name",
                   in_a_folder("mount", "plain", "sessions", via="link", deep=True))
        yield "~/.adaptig/no-usage, home folder is a link, hosted", at_home("with space", linked=True, **remote)

    def between(self, marker):
        """Settings that make the marker appear after the first check and before the send.

        Nothing in the counter is changed. With Python, the marker is made when the run asks
        for its event ID; without, when it asks the clock for the time. Both come after the
        first look at the switches and before the last.
        """
        shims = self.root / "between"
        if not shims.exists():
            shims.mkdir()
            # Both make the marker from inside its folder: its full name may be too long.
            (shims / "sitecustomize.py").write_text(
                "import os, uuid\n_real = uuid.uuid4\n"
                "def _uuid4():\n"
                "    folder, name = os.path.split(os.environ['SWITCH_OFF_NOW'])\n"
                "    if os.name == 'nt':\n        open(os.path.join(folder, name), 'a').close()\n"
                "    else:\n"
                "        at = os.open(folder, os.O_RDONLY)\n"
                "        os.close(os.open(name, os.O_WRONLY | os.O_CREAT, 0o644, dir_fd=at))\n"
                "        os.close(at)\n"
                "    return _real()\n"
                "uuid.uuid4 = _uuid4\n")
            date = "/usr/bin/date" if os.name == "nt" else shutil.which("date")
            (shims / "date").write_bytes(
                f'#!/bin/sh\n( cd "${{SWITCH_OFF_NOW%/*}}" && : > "${{SWITCH_OFF_NOW##*/}}" )\nexec {date} "$@"\n'.encode())
            (shims / "date").chmod(0o755)
        return {"SWITCH_OFF_NOW": marker.as_posix(), "PYTHONPATH": str(shims)}, str(shims)

    def between_do(self, script):
        """Settings that run a piece of Python after the first check and before the send.

        As between() does it, for anything else that can change in that moment. The piece
        may run twice and has to stand that.
        """
        shims = self.root / "between-do"
        if not shims.exists():
            shims.mkdir()
            (shims / "sitecustomize.py").write_text(
                "import os, subprocess, uuid\n_real = uuid.uuid4\n"
                "def _uuid4():\n"
                "    subprocess.run([os.environ['BETWEEN_PYTHON'], '-B', os.environ['BETWEEN_SCRIPT']])\n"
                "    return _real()\n"
                "uuid.uuid4 = _uuid4\n")
            date = "/usr/bin/date" if os.name == "nt" else shutil.which("date")
            (shims / "date").write_bytes(
                f'#!/bin/sh\n"$BETWEEN_PYTHON" -B "$BETWEEN_SCRIPT" </dev/null >/dev/null 2>&1\nexec {date} "$@"\n'.encode())
            (shims / "date").chmod(0o755)
        (self.root / "between.py").write_text(script, encoding="utf-8")
        return {"BETWEEN_PYTHON": Path(sys.executable).as_posix(), "PYTHONPATH": str(shims),
                "BETWEEN_SCRIPT": (self.root / "between.py").as_posix()}, str(shims)

    def test_every_switch_off_holds_on_both_routes(self):
        """Each way of switching off, three ways each, through both routes.

        The switch is there from the start; it appears between the first check and the send;
        the folder that holds it, or one above that, cannot be opened. Never is a count sent.
        """
        machines = [self.machine(machine) for machine in ("python", "curl")]
        can_lock = os.name != "nt" and os.geteuid() != 0
        labels = [label for label, _ in self.switch_offs()]
        for number, label in enumerate(labels):
            for machine in machines:
                self.fresh()
                script = self.hosted_stand_in()
                case = dict(list(self.switch_offs())[number][1]())
                home = case.get("home", self.home)
                env = dict(case["env"], HOME=str(home), USERPROFILE=str(home))
                event = dict(self.TYPED, **case.get("event", {}))
                written = json.dumps(event, ensure_ascii=False) if case.get("as_written") else None
                marker = case.get("marker")
                # The shell route cannot read every way JSON writes a folder name. Where it
                # cannot, it cannot tell whether counting is off there, and never sends.
                folder = json.dumps(event.get("cwd", ""), ensure_ascii=not written)
                shell_is_blind = machine == "curl" and "\\" in re.sub(r'\\["\\/]', "", folder)
                expected = 0 if shell_is_blind else 1

                def hook(**more):
                    self.hook(machine, event, script, written, workdir=case.get("start"), **dict(env, **more))

                def run(note, **more):
                    hook(**more)
                    self.assertEqual(len(self.endpoint.received), expected, note)
                    return [row["status"] for row in self.rows(home)]

                def variant(name):
                    return self.subTest(switch_off=label, machine=machine, variant=name)

                with variant("switch still on"):
                    # The run is counted, so what follows proves the switch stopped it.
                    rows = run("not counted before the switch-off")
                if marker:
                    with variant("appears between the first check and the send"):
                        settings, shims = self.between(marker)
                        path = shims + os.pathsep + self.path(machine)
                        after = run("a switch-off that came before the send was ignored", PATH=path, **settings)
                        self.assertTrue(self.there(marker), "the test never made the marker")
                        if not shell_is_blind:
                            self.assertEqual(after, rows + ["attempt", "cancelled"])
                        rows = after
                        self.remove(marker)
                with variant("there from the start"):
                    if marker:
                        self.put(marker, case["kind"])
                    after = run("the switch-off was ignored", **case.get("setting", {}))
                    if not shell_is_blind:
                        self.assertEqual(after, rows, "a switched-off run left a line")
                    rows = after
                if (marker and sys.platform == "darwin" and can_lock and case["kind"] != "folder"
                        and not case.get("deep")):  # chmod cannot name a marker that deep
                    with variant("an access rule hides the marker and the folder's list"):
                        # macOS can let a session into a folder while it may neither list the
                        # folder nor look at the file: then nobody can say the file is not there.
                        rules = (("everyone deny list", marker.parent),
                                 ("everyone deny readattr,readextattr,readsecurity,read", marker))
                        for rule, path in rules:
                            self.addCleanup(subprocess.run, ["chmod", "-N", str(path)], capture_output=True)
                            subprocess.run(["chmod", "+a", rule, str(path)], check=True)
                        try:
                            self.assertFalse(os.path.lexists(marker), "the rule does not hide the marker here")
                            hook()
                        finally:
                            for _, path in rules:
                                subprocess.run(["chmod", "-N", str(path)], check=True)
                        self.assertEqual(len(self.endpoint.received), expected,
                                         "a count was sent although nobody could see the marker")
                        after = [row["status"] for row in self.rows(home)]
                        if not shell_is_blind:
                            self.assertEqual(after, rows + ["not-counted"])
                            self.assertIn("could not check", self.rows(home)[-1]["note"])
                        rows = after
                for locked in case.get("above", []) if can_lock else []:
                    with variant(f"cannot open {os.path.relpath(locked, self.root.resolve())[:60]}"):
                        self.addCleanup(locked.chmod, 0o700)
                        locked.chmod(0)
                        try:
                            hook()
                        finally:
                            locked.chmod(0o700)
                        self.assertEqual(len(self.endpoint.received), expected,
                                         "a count was sent although nobody could check the switch-off")
                        after = [row["status"] for row in self.rows(home)]
                        if not shell_is_blind:
                            # The log says so, unless the log is what cannot be opened.
                            self.assertEqual(after, rows + ([] if case.get("log_is_inside") else ["not-counted"]))
                            if after != rows:
                                self.assertIn("could not check", self.rows(home)[-1]["note"])
                        rows = after

    def test_a_project_deep_in_ordinary_folders_is_counted(self):
        # Looking in every folder above must not cost a count: a folder above that holds no
        # marker is plainly without one, also where the session may enter it but not list it.
        machines = [self.machine(machine) for machine in ("python", "curl")]
        for app in ("own computer", "hosted by setting", "Cowork sandbox", "folders above cannot be listed",
                    "reached through a link", "reached through a link, folders above cannot be listed",
                    "named from where the run starts", "no working folder named",
                    "the folders named are gone", "the folders named are links that lead nowhere"):
            if "cannot be listed" in app and (os.name == "nt" or os.geteuid() == 0):
                continue
            for machine in machines:
                with self.subTest(app=app, machine=machine):
                    self.fresh()
                    script = self.hosted_stand_in()
                    top = self.root / "elsewhere"
                    env = {}
                    if app == "hosted by setting":
                        env["CLAUDE_CODE_REMOTE"] = "true"
                    if app == "Cowork sandbox":
                        top = self.sessions / "session-1" / "mnt" / "client work"
                    deep = top / "repository" / "a" / "b" / "c"
                    deep.mkdir(parents=True)
                    project, work, start = deep.parent.parent.as_posix(), deep.as_posix(), None
                    if "through a link" in app:
                        project = self.link(self.root / "links" / "project", deep.parent.parent).as_posix()
                        work = (self.link(self.root / "links" / "way", deep.parent) / "c").as_posix()
                    elif app == "named from where the run starts":
                        project, work, start = ".", "b/c", deep.parent.parent
                    elif app == "no working folder named":
                        work, start = None, deep
                    elif app == "the folders named are gone":
                        project, work = (top / "gone").as_posix(), (top / "gone" / "deeper").as_posix()
                    elif app.startswith("the folders named are links"):
                        if os.name == "nt":
                            continue  # a junction cannot be made to a folder that is not there
                        project = self.link(self.root / "links" / "nowhere", top / "gone").as_posix()
                        work = project + "/deeper"
                    if "cannot be listed" in app:
                        for folder in (top, top / "repository", top / "repository" / "a"):
                            self.addCleanup(folder.chmod, 0o700)
                            folder.chmod(0o300)
                    env["CLAUDE_PROJECT_DIR"] = project
                    event = dict(self.TYPED) if work is None else dict(self.TYPED, cwd=work)
                    self.hook(machine, event, script, workdir=start, **env)
                    self.assertEqual(len(self.endpoint.received), 1, "an ordinary run was not counted")
                    self.assertEqual([row["status"] for row in self.rows()], ["attempt", "accepted"])

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs folders a session may not open")
    def test_both_routes_answer_alike_whether_something_is_there(self):
        # The decision rests on one question: is this path there, plainly not there, or can
        # nobody tell? Python asks the system; the shell route has to get the same answer.
        shell = (PLUGIN / "scripts/count-use.sh").read_text(encoding="utf-8")
        functions = "".join(re.search(rf"^{name}\(\) {{\n.*?^}}\n", shell, re.M | re.S).group(0)
                            for name in ("answers", "verdict", "stepwise", "settle", "look", "opens"))
        root = self.root / "there"
        (root / "dir").mkdir(parents=True)
        (root / "dir" / "marker").touch()
        (root / "file").touch()
        (root / "dangling").symlink_to(root / "nowhere")
        (root / "dir" / "link").symlink_to(root / "nowhere")
        (root / "loop").symlink_to(root / "loop")
        (root / "linked").symlink_to(root / "dir")
        for name, mode in (("enter-only", 0o100), ("list-only", 0o400), ("locked", 0)):
            (root / name / "inner").mkdir(parents=True)
            (root / name / "marker").touch()
            (root / name / "inner" / "marker").touch()
            self.addCleanup((root / name).chmod, 0o700)
            (root / name).chmod(mode)
        (root / "into-locked").symlink_to(root / "locked" / "inner")
        # A folder so deep that nothing in it can be named whole, and a short link to it.
        (root / "locked").chmod(0o700)
        deep = self.deep(root.resolve() / "deep")
        barred = self.deep(root.resolve() / "locked" / "deep")
        (deep / "sub").mkdir()
        for marker in (deep / "marker", deep / "sub" / "marker", barred / "marker"):
            self.put(marker)
        self.from_inside(deep / "dangling", lambda name, folder: os.symlink("nowhere", name, dir_fd=folder))
        (root / "short").symlink_to(deep)
        (root / "locked").chmod(0)
        reach = lambda folder: os.path.relpath(folder, root.resolve())
        too_long = {f"{reach(deep)}/marker": "there", f"{reach(deep)}/sub/marker": "there",
                    f"{reach(deep)}/dangling": "there", "short/marker": "there", "short/sub/marker": "there",
                    f"{reach(deep)}/absent": "not there", f"{reach(deep)}/absent/marker": "not there",
                    f"{reach(deep)}/marker/x": "not there", "short/absent": "not there",
                    # One name longer than any name can be: nothing is there, however deep.
                    f"{reach(deep)}/{'x' * 300}": "not there", f"{reach(deep)}/{'x' * 300}/marker": "not there",
                    f"{reach(deep)}/{'ä' * 200}/marker": "not there",
                    f"{reach(barred)}/marker": "cannot tell", f"{reach(barred)}/absent": "cannot tell"}
        root = root.resolve()
        asked = [*too_long, "dir/marker", "dir/absent", "dir/absent/deeper/marker", "file/marker", "dangling/marker",
                 "dir/link", "loop/marker", "linked/marker", "linked/absent", "into-locked/marker",
                 "enter-only/marker", "enter-only/inner/marker", "enter-only/absent", "enter-only/absent/marker",
                 "list-only/marker", "list-only/absent", "locked/marker", "locked/absent", "locked/inner/marker",
                 "locked", "nowhere/at/all", "dir//marker", "dir/" + "x" * 300 + "/marker"]
        words = {True: "there", False: "not there", None: "cannot tell"}
        for path in asked:
            with self.subTest(path=path[:40]):
                full = f"{root.as_posix()}/{path}"
                python = words[COUNT["look"](full)]
                result = subprocess.run([BASH, "-c", functions + 'look "$1"; echo $?', "look", full],
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(["there", "not there", "cannot tell"][int(result.stdout.strip() or 2)], python)
        # And what each answer is, so that agreeing on a wrong answer does not pass.
        answer = lambda path: words[COUNT["look"](f"{root.as_posix()}/{path}")]
        self.assertEqual([answer(path) for path in ("dir/marker", "dir/link", "dir/absent", "file/marker",
                                                    "dangling/marker", "enter-only/absent")],
                         ["there", "there", "not there", "not there", "not there", "not there"])
        self.assertEqual({answer(path) for path in ("locked/marker", "list-only/marker", "loop/marker",
                                                    "into-locked/marker")}, {"cannot tell"})
        self.assertEqual({path[-30:]: answer(path) for path in too_long},
                         {path[-30:]: found for path, found in too_long.items()})
        # The same for a folder whose entries are wanted: can it be listed?
        folders = ["dir", "file", "nowhere", "dangling", "linked", "enter-only", "list-only", "locked",
                   "locked/inner", "enter-only/inner", "into-locked"]
        if sys.platform == "darwin":  # an access rule can forbid the list and nothing else
            (root / "ruled").mkdir()
            self.addCleanup(subprocess.run, ["chmod", "-N", str(root / "ruled")], capture_output=True)
            subprocess.run(["chmod", "+a", "everyone deny list", str(root / "ruled")], check=True)
            folders.append("ruled")
        for path in folders:
            with self.subTest(folder=path):
                full = f"{root.as_posix()}/{path}"
                result = subprocess.run([BASH, "-c", functions + 'opens "$1" x; echo "untold:$unseen"', "opens", full],
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(result.stdout.strip() == "untold:x", COUNT["listed"](full) is None)
        self.assertEqual([COUNT["listed"](f"{root.as_posix()}/{path}") is None
                          for path in ("dir", "file", "nowhere", "list-only", "enter-only", "locked")],
                         [False, False, False, False, True, True])

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs folders a session may not open")
    def test_both_routes_find_the_same_real_folder(self):
        # Where do a name's links lead: to a folder, plainly to none, or can nobody tell?
        shell = (PLUGIN / "scripts/count-use.sh").read_text(encoding="utf-8")
        functions = "".join(re.search(rf"^{name}\(\) {{\n.*?^}}\n", shell, re.M | re.S).group(0)
                            for name in ("verdict", "stepwise", "settle", "real"))
        root = (self.root / "there").resolve()
        for name in ("dir/sub", "open/inner", "locked/inner"):
            (root / name).mkdir(parents=True)
        (root / "file").touch()
        (root / "dangling").symlink_to(root / "nowhere")
        (root / "loop").symlink_to(root / "loop")
        (root / "linked").symlink_to(root / "dir")
        (root / "twice").symlink_to(root / "linked" / "sub")
        (root / "to-file").symlink_to(root / "file")
        (root / "into-locked").symlink_to(root / "locked" / "inner")
        self.addCleanup((root / "locked").chmod, 0o700)
        (root / "locked").chmod(0)
        self.addCleanup((root / "open").chmod, 0o700)
        (root / "open").chmod(0o300)  # may be entered, not listed
        # A real folder whose name the system will not take whole cannot be named: nobody
        # can tell what is above it. One that is not there is plainly not there.
        deep = self.deep(root / "deep", short_by=3)
        self.from_inside(deep / "more", lambda name, folder: os.mkdir(name, dir_fd=folder))
        (root / "short").symlink_to(deep)
        reach = os.path.relpath(deep, root)
        expected = {reach: reach, "short": reach, f"{reach}/more": None, "short/more": None,
                    f"{reach}/gone": False, f"{reach}/more/gone": False, f"{reach}/{'x' * 300}": False,
                    "dir": "dir", "dir/sub": "dir/sub", "linked": "dir", "linked/sub": "dir/sub", "twice": "dir/sub",
                    "twice/..": "dir", "dir/sub/..": "dir", "dir//sub/": "dir/sub", "open/inner": "open/inner",
                    "file": False, "to-file": False, "file/x": False, "nowhere": False, "dangling": False,
                    "dangling/x": False, "dir/" + "x" * 300: False,
                    "loop": None, "loop/x": None, "into-locked": None, "locked/inner": None}
        for path, real in expected.items():
            with self.subTest(path=path[:40]):
                full = f"{root.as_posix()}/{path}"
                result = subprocess.run([BASH, "-c", functions + 'windows=; real "$1"; said=$?; [ $said -eq 0 ] || real_folder=; echo "$said:$real_folder"',
                                         "real", full], capture_output=True, text=True, timeout=60)
                python = COUNT["real"](full)
                self.assertEqual(python if not python else python.as_posix(), real and f"{root.as_posix()}/{real}")
                self.assertEqual(result.stdout.strip(),
                                 {False: "1:", None: "2:"}.get(real, f"0:{root.as_posix()}/{real}"))
        # And as far as a name is there: the real folder of the last part of it that
        # exists, through every link on the way, also one whose own folder is gone.
        functions += re.search(r"^reach\(\) {\n.*?^}\n", shell, re.M | re.S).group(0)
        (root / "far").symlink_to(root / "dir" / "sub" / "gone")
        (root / "near").symlink_to("dir/sub/gone/deeper")
        (root / "chain").symlink_to(root / "far" / "x")
        (root / "into-loop").symlink_to(root / "loop" / "x")
        (root / "past-locked").symlink_to(root / "locked" / "inner" / "gone")
        as_far = {"dir/sub": "dir/sub", "dir/sub/gone": "dir/sub", "dir/gone/deeper/still": "dir", "linked/gone": "dir",
                  "linked/sub/gone/deeper": "dir/sub", "twice/gone": "dir/sub", "twice/../gone": "dir",
                  "far": "dir/sub", "far/x/y": "dir/sub", "near": "dir/sub", "near/x": "dir/sub", "chain": "dir/sub",
                  "chain/y": "dir/sub", "file": "", "file/x": "", "to-file": "", "to-file/x/y": "",
                  "nowhere/at/all": "", "dangling/x": "", "dir//gone/": "dir", "open/inner/gone": "open/inner",
                  f"{reach}/gone/deeper": reach, "short/gone": reach, f"dir/{'x' * 300}/y": "dir",
                  "loop": None, "loop/x/y": None, "into-loop": None, "into-loop/x": None, "past-locked": None,
                  "past-locked/x": None, "into-locked/gone": None, "locked/inner/gone/deeper": None,
                  f"{reach}/more/gone": None}
        for path, lasting in as_far.items():
            with self.subTest(as_far_as=path[:40]):
                full = f"{root.as_posix()}/{path}"
                result = subprocess.run([BASH, "-c", functions + 'windows=; reach "$1"; said=$?; [ $said -eq 0 ] || real_folder=; echo "$said:$real_folder"',
                                         "reach", full], capture_output=True, text=True, timeout=60)
                python = COUNT["reach"](full)
                want = None if lasting is None else f"{root.as_posix()}/{lasting}".rstrip("/")
                self.assertEqual(python if python is None else python.as_posix(), want)
                self.assertEqual(result.stdout.strip(), "2:" if lasting is None else f"0:{want}")

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs folders a session may not open")
    def test_a_sessions_folder_nobody_may_look_into_leaves_a_line_on_both_routes(self):
        # Where the place a hosted session keeps its folders is a link into a folder the
        # session may not open, nobody can tell: nothing is sent, and the log says so.
        for machine in ("python", "curl"):
            for stand_in in ("sessions", "chat"):
                with self.subTest(machine=machine, link=stand_in):
                    self.fresh()
                    self.machine(machine)
                    script = self.hosted_stand_in()
                    (self.root / "locked" / "inner").mkdir(parents=True)
                    getattr(self, stand_in).symlink_to(self.root / "locked" / "inner")
                    self.addCleanup((self.root / "locked").chmod, 0o700)
                    (self.root / "locked").chmod(0)
                    try:
                        self.hook(machine, self.TYPED, script)
                    finally:
                        (self.root / "locked").chmod(0o700)
                    if stand_in == "sessions":
                        self.assertEqual(self.endpoint.received, [])
                        self.assertEqual([row["status"] for row in self.rows()], ["not-counted"])
                        self.assertIn("could not check", self.rows()[-1]["note"])
                        self.assertIn("the connected folders", self.rows()[-1]["note"])
                    else:
                        # The chat folder holds no switch-off; it only tells a hosted session
                        # from the trainer's own computer. Not seen, the run is an ordinary one.
                        self.assertEqual([body["agent"] for body in self.endpoint.received], ["claude-code"])
                        self.assertEqual([row["status"] for row in self.rows()], ["attempt", "accepted"])

    def free_letters(self):
        return [letter for letter in "ZYXWVUTSRQP" if not os.path.exists(f"{letter}:\\")]

    def subst(self, letter, folder):
        subprocess.run(["subst", f"{letter}:", str(folder)], check=True)
        self.addCleanup(subprocess.run, ["subst", f"{letter}:", "/D"], capture_output=True)

    def share_name(self, folder):
        """The folder by the name this machine shares its own drive under."""
        full = str(Path(folder).resolve())
        return f"\\\\localhost\\{full[0]}$" + full[2:]

    def map_drive(self, letter, folder):
        """Make a drive letter stand for a folder on the network, the machine's own share of itself."""
        made = subprocess.run(["net", "use", f"{letter}:", self.share_name(folder), "/persistent:no"],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        if made.returncode:
            self.skipTest(f"this machine cannot map a network folder: {made.stderr.decode(errors='replace').strip()[:200]}")
        self.addCleanup(subprocess.run, ["net", "use", f"{letter}:", "/delete", "/y"],
                        stdin=subprocess.DEVNULL, capture_output=True)

    def marker_above_the_folder_behind(self, machine, work, marker, listed=""):
        """A run in a folder named by a drive letter: counted, and not once the marker is there."""
        event = dict(self.TYPED, cwd=work)
        self.hook(machine, event)
        self.assertEqual(len(self.endpoint.received), 1, f"not counted before the switch-off {listed}")
        self.assertEqual([row["status"] for row in self.rows()], ["attempt", "accepted"])
        marker.touch()
        self.hook(machine, event, CLAUDE_PROJECT_DIR=work)
        self.assertEqual(len(self.endpoint.received), 1, "the marker above the real folder was missed")
        self.assertEqual([row["status"] for row in self.rows()], ["attempt", "accepted"], "a switched-off run left a line")

    @unittest.skipUnless(os.name == "nt", "a drive letter that stands for a folder is a Windows thing")
    def test_a_drive_letter_that_stands_for_a_folder_is_followed_on_both_routes(self):
        # subst makes a drive letter stand for a folder. The marker above that folder cannot
        # be seen from the drive, and counts all the same.
        for kind in ("one letter", "a letter that stands for a folder on another such letter",
                     "the folder behind the letter has letters beyond a to z"):
            for machine in ("python", "curl"):
                with self.subTest(kind=kind, machine=machine):
                    self.fresh()
                    self.machine(machine)
                    top = self.root / ("Träner mappe" if "beyond" in kind else "repository")
                    (top / "inside" / "work" / "deep").mkdir(parents=True)
                    free = self.free_letters()
                    self.subst(free[0], top / "inside")
                    work = f"{free[0]}:\\work"
                    if "another" in kind:
                        self.subst(free[1], f"{free[0]}:\\work")
                        work = f"{free[1]}:\\deep"
                    self.marker_above_the_folder_behind(machine, work, top / "adaptig-no-usage")

    @unittest.skipUnless(os.name == "nt", "a drive letter that stands for a folder is a Windows thing")
    def test_a_drive_letter_mapped_to_a_network_folder_is_followed_on_both_routes(self):
        # A drive letter mapped to a folder inside a network share hides the folders above
        # that folder, up to the top of the share. A marker in one of them counts.
        for kind in ("a folder in a share", "a folder with a space in its name",
                     "a folder with letters beyond a to z", "a letter that stands for a folder on a mapped letter"):
            for machine in ("python", "curl"):
                with self.subTest(kind=kind, machine=machine):
                    self.fresh()
                    self.machine(machine)
                    top = self.root / {"a folder with a space in its name": "Trainer folder one",
                                       "a folder with letters beyond a to z": "Träner"}.get(kind, "repository")
                    (top / "inside" / "work" / "deep").mkdir(parents=True)
                    free = self.free_letters()
                    self.map_drive(free[0], top / "inside")
                    work = f"{free[0]}:\\work"
                    if "on a mapped letter" in kind:
                        self.subst(free[1], f"{free[0]}:\\work")
                        work = f"{free[1]}:\\deep"
                    # What Windows lists for the letter, as it prints it, should the row fail.
                    listed = [line for line in subprocess.run(["net", "use"], capture_output=True).stdout.splitlines()
                              if f"{free[0]}:".encode() in line]
                    self.marker_above_the_folder_behind(machine, work, top / "adaptig-no-usage", listed)

    @unittest.skipUnless(os.name == "nt", "a drive letter that stands for a folder is a Windows thing")
    def test_a_drive_mapped_to_the_top_of_a_share_is_counted_as_it_is(self):
        # Nothing is above the top of a share, so there is nothing to follow the letter for.
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.machine(machine)
                drive = str(self.root.resolve())[0]
                letter = self.free_letters()[0]
                made = subprocess.run(["net", "use", f"{letter}:", f"\\\\localhost\\{drive}$", "/persistent:no"],
                                      stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
                if made.returncode:
                    self.skipTest("this machine cannot map a network folder")
                self.addCleanup(subprocess.run, ["net", "use", f"{letter}:", "/delete", "/y"],
                                stdin=subprocess.DEVNULL, capture_output=True)
                work = self.root.resolve() / "repository" / "work"
                work.mkdir(parents=True)
                named = f"{letter}:" + str(work)[2:]
                self.marker_above_the_folder_behind(machine, named, work.parent / "adaptig-no-usage")

    @unittest.skipUnless(os.name == "nt", "a drive letter that stands for a folder is a Windows thing")
    def test_a_drive_letter_whose_folder_cannot_be_confirmed_is_never_counted_past_a_marker(self):
        # Windows lists the folder a letter stands for in the console's own letters. Where
        # the folder's name has others, the shell route cannot confirm where the letter
        # leads: it knows there is a folder behind it and cannot look above it. Then nobody
        # can tell, and nothing is sent. Python asks Windows directly and follows the letter.
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.machine(machine)
                top = self.root / "研修 フォルダ"
                (top / "inside" / "work").mkdir(parents=True)
                letter = self.free_letters()[0]
                self.subst(letter, top / "inside")
                event = dict(self.TYPED, cwd=f"{letter}:\\work")
                self.hook(machine, event)
                before = [row["status"] for row in self.rows()]
                if machine == "python":
                    self.assertEqual(before, ["attempt", "accepted"])
                else:
                    # Either the console could show the name after all, or nobody can tell.
                    self.assertIn(before, (["attempt", "accepted"], ["not-counted"]))
                    print(f"\n  a folder named beyond the console's letters, without Python: {before}")
                sent = len(self.endpoint.received)
                (top / "adaptig-no-usage").touch()
                self.hook(machine, event)
                self.assertEqual(len(self.endpoint.received), sent, "a count was sent past the marker")

    @unittest.skipUnless(os.name == "nt", "a network share by name is a Windows thing")
    def test_a_network_share_that_does_not_answer_is_not_taken_as_empty(self):
        # Windows says "not found" of everything on a share that does not answer. That says
        # nothing about a marker on it: nobody can tell. A folder that is gone from a share
        # that does answer is plainly not there, and the run is counted.
        answering = self.share_name(self.root)
        if not os.path.isdir(answering):
            self.skipTest("this machine does not share its drive with itself")
        for machine in ("python", "curl"):
            for share, counted in ((answering + "\\gone\\deeper", 1),
                                   ("\\\\localhost\\adaptig-no-such-share\\work", 0)):
                with self.subTest(machine=machine, counted=counted):
                    self.fresh()
                    self.machine(machine)
                    self.hook(machine, dict(self.TYPED, cwd=share))
                    self.assertEqual(len(self.endpoint.received), counted)
                    self.assertEqual([row["status"] for row in self.rows()],
                                     ["attempt", "accepted"] if counted else ["not-counted"])
                    if not counted:
                        self.assertIn("could not check", self.rows()[-1]["note"])

    @unittest.skipUnless(os.name == "nt", "a network share by name is a Windows thing")
    def test_a_mapped_drive_whose_share_stops_answering_is_never_counted(self):
        # A drive letter mapped to a folder in a share that then stops answering: the
        # marker above that folder is out of sight, and so is everything else on the drive.
        quiet = dict(stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        for machine, when in ((machine, when) for machine in ("python", "curl")
                              for when in ("before the run", "between the run's two checks")):
            with self.subTest(machine=machine, share="stops answering", when=when):
                self.fresh()
                self.machine(machine)
                top, share = self.root.resolve() / "shared", f"adaptig-test-{os.getpid()}"
                (top / "inside" / "work").mkdir(parents=True)
                if subprocess.run(["net", "share", f"{share}={top}"], **quiet).returncode:
                    self.skipTest("this machine cannot share a folder")
                self.addCleanup(subprocess.run, ["net", "share", share, "/delete", "/y"], **quiet)
                letter = self.free_letters()[0]
                if subprocess.run(["net", "use", f"{letter}:", f"\\\\localhost\\{share}\\inside", "/persistent:no"],
                                  **quiet).returncode:
                    self.skipTest("this machine cannot map a folder it shares")
                self.addCleanup(subprocess.run, ["net", "use", f"{letter}:", "/delete", "/y"], **quiet)
                event = dict(self.TYPED, cwd=f"{letter}:\\work")
                self.hook(machine, event)
                self.assertEqual(len(self.endpoint.received), 1, "not counted while the share answered")
                if when != "before the run":
                    # What the first check learned of the share is not what the second goes by.
                    net = os.path.join(os.environ["SYSTEMROOT"], "System32", "net.exe")
                    settings, shims = self.between_do(
                        f"import subprocess\nopen({str(top / 'adaptig-no-usage')!r}, 'a').close()\n"
                        f"subprocess.run([{net!r}, 'share', {share!r}, '/delete', '/y'], "
                        f"stdin=subprocess.DEVNULL, capture_output=True)\n")
                    self.hook(machine, event, PATH=shims + os.pathsep + self.path(machine), **settings)
                    self.assertEqual(len(self.endpoint.received), 1, "counted on a share that stopped answering before the send")
                    self.assertEqual([row["status"] for row in self.rows()][2:], ["attempt", "cancelled"])
                    continue
                (top / "adaptig-no-usage").touch()
                subprocess.run(["net", "share", share, "/delete", "/y"], **quiet)
                self.hook(machine, event)
                self.assertEqual(len(self.endpoint.received), 1, "counted on a drive whose share stopped answering")
                after = [row["status"] for row in self.rows()][2:]
                self.assertEqual(after, ["not-counted"])

    def listed_by(self, function, letter, listing):
        """What the shell route reads from one of Windows' own lists of drive letters."""
        shell = (PLUGIN / "scripts/count-use.sh").read_text(encoding="utf-8")
        source = re.search(rf"^{function}\(\) {{\n.*?^}}\n", shell, re.M | re.S).group(0)
        # From a file: Git Bash rewrites what it is started with, backslashes first.
        (self.root / "listed.sh").write_bytes((source + f'{function} "$1"\n').encode("utf-8"))
        result = subprocess.run([BASH, str(self.root / "listed.sh"), letter],
                                input=listing.encode("utf-8"), capture_output=True, timeout=60)
        self.assertEqual(result.stderr, b"")
        return result.stdout.decode("utf-8").replace("\r\n", "\n").splitlines()

    def test_the_shell_route_reads_where_a_drive_letter_leads_in_any_language(self):
        # Windows' lists of drive letters come in the machine's language. The shell route
        # reads only what is the same in all of them: the letter and the folder. These lists
        # are written out after the layout Windows prints; the Windows tests above run the
        # real programs, in English.
        subst = "X:\\: => C:\\Users\\Träner\\My Work\r\nY:\\: => UNC\\server\\share\\dir\r\nz:\\: => X:\\deep\r\n"
        self.assertEqual(self.listed_by("subst_names", "x", subst), ["C:\\Users\\Träner\\My Work"])
        self.assertEqual(self.listed_by("subst_names", "Y", subst), ["\\\\server\\share\\dir"])
        self.assertEqual(self.listed_by("subst_names", "Z", subst), ["X:\\deep"])
        self.assertEqual(self.listed_by("subst_names", "W", subst), [])
        self.assertEqual(self.listed_by("subst_names", "X", ""), [])
        english = ("New connections will be remembered.\r\n\r\n\r\n"
                   "Status       Local     Remote                    Network\r\n\r\n"
                   "-------------------------------------------------------------------------------\r\n"
                   "OK           Z:        \\\\server\\share\\dir       Microsoft Windows Network\r\n"
                   "OK           Y:        \\\\server\\share            Microsoft Windows Network\r\n"
                   "Unavailable  X:        \\\\nas01\\clients\\Acme Corp\\2026 plans\r\n"
                   "                                                Microsoft Windows Network\r\n"
                   "             W:        \\\\nas01\\My Share          Microsoft Windows Network\r\n"
                   "OK                     \\\\server\\other\\V:\\x       Microsoft Windows Network\r\n"
                   "The command completed successfully.\r\n")
        self.assertEqual(self.listed_by("net_names", "Z", english),
                         ["\\\\server\\share\\dir       Microsoft Windows Network", "\\\\server\\share\\dir       Microsoft Windows",
                          "\\\\server\\share\\dir       Microsoft", "\\\\server\\share\\dir"])
        self.assertEqual(self.listed_by("net_names", "z", english)[-1], "\\\\server\\share\\dir")
        # The top of a share is listed too, so that a letter Windows knows is known here;
        # it has no folder in it to look above.
        for letter, top in (("Y", "\\\\server\\share"), ("W", "\\\\nas01\\My Share")):
            names = self.listed_by("net_names", letter, english)
            self.assertIn(top, names)
            self.assertEqual({name.count("\\") for name in names}, {3})
        # A folder's name may hold spaces: every cut at a space is offered, longest first.
        self.assertEqual(self.listed_by("net_names", "X", english),
                         ["\\\\nas01\\clients\\Acme Corp\\2026 plans", "\\\\nas01\\clients\\Acme Corp\\2026",
                          "\\\\nas01\\clients\\Acme"])
        # A letter no line is for, and one that only occurs inside another folder's name.
        self.assertEqual(self.listed_by("net_names", "Q", english), [])
        self.assertEqual(self.listed_by("net_names", "V", english), [])
        self.assertEqual(self.listed_by("net_names", "Z", "There are no entries in the list.\r\n"), [])
        for language, listing in (
                ("German", "Neue Verbindungen werden gespeichert.\r\n\r\n\r\n"
                           "Status       Lokal     Remote                    Netzwerk\r\n\r\n"
                           "-------------------------------------------------------------------------------\r\n"
                           "Getrennt     Z:        \\\\server\\freigabe\\Ordner  Microsoft Windows Network\r\n"
                           "Der Befehl wurde erfolgreich ausgeführt.\r\n"),
                ("Danish", "Nye forbindelser vil blive husket.\r\n\r\n\r\n"
                           "Status       Lokal     Fjern                     Netværk\r\n\r\n"
                           "-------------------------------------------------------------------------------\r\n"
                           "Ikke tilg.   Z:        \\\\server\\freigabe\\Ordner  Microsoft Windows-netværk\r\n"
                           "Kommandoen blev fuldført.\r\n"),
                ("Spanish", "Se recordarán las nuevas conexiones.\r\n\r\n\r\n"
                            "Estado       Local     Remoto                    Red\r\n\r\n"
                            "-------------------------------------------------------------------------------\r\n"
                            "Conectado    Z:        \\\\server\\freigabe\\Ordner  Red de Microsoft Windows\r\n"
                            "Se ha completado el comando correctamente.\r\n"),
                ("French", "Les nouvelles connexions seront mémorisées.\r\n\r\n\r\n"
                           "État         Local     Distant                   Réseau\r\n\r\n"
                           "-------------------------------------------------------------------------------\r\n"
                           "Non dispo    Z:        \\\\server\\freigabe\\Ordner\r\n"
                           "                                                Réseau Microsoft Windows\r\n"
                           "La commande s'est terminée correctement.\r\n")):
            with self.subTest(language=language):
                self.assertEqual(self.listed_by("net_names", "Z", listing)[-1], "\\\\server\\freigabe\\Ordner")

    def test_a_hosted_session_looks_at_its_own_connected_folders_only(self):
        # A folder under /sessions/<session>/ names the session a run belongs to. Another
        # session's folders are none of its business: a marker there does not switch this
        # run off, and a folder there that cannot be opened does not leave it untold. Where
        # neither the working folder nor the project folder names a session, every session
        # is looked at, as before.
        machines = [self.machine(machine) for machine in ("python", "curl")]
        can_lock = os.name != "nt" and os.geteuid() != 0
        posix = os.name != "nt"
        odd = "it's $HOME `x` [a]{b}" + (' * "q" \\' if posix else "")
        mark = lambda *at: lambda the: the(*at, "adaptig-no-usage").touch()
        lock = lambda mode, *at: lambda the: self.locked(the(*at), mode)
        mine, theirs = ("own", "mnt", "mine"), ("other", "mnt", "theirs")
        connected = "a connected folder"
        # what it shows; the session's name; the working folder; the project folder; what
        # is done; counted, off or the place nobody could check; what the machine must allow
        cases = [
            ("a marker in another session's folder", "own", mine + ("sub",), None, mark(*theirs), "counted", True),
            ("another session's connected folders cannot be listed", "own", mine + ("sub",), None,
             lock(0, "other", "mnt"), "counted", can_lock),
            ("another session cannot be opened", "own", mine + ("sub",), None, lock(0, "other"), "counted", can_lock),
            ("the sessions cannot be listed", "own", mine + ("sub",), None, lock(0o300), "counted", can_lock),
            ("its own connected folders cannot be opened", "own", ("own",), None, lock(0, "own", "mnt"), connected, can_lock),
            ("its own connected folders cannot be listed", "own", mine + ("sub",), None,
             lock(0o300, "own", "mnt"), connected, can_lock),
            ("a marker at the top of its connected folder", "own", mine + ("sub", "deeper"), None, mark(*mine), "off", True),
            ("a marker at the top of another folder it connects", "own", mine + ("sub",), None,
             mark("own", "mnt", "second"), "off", True),
            ("a marker above the working folder, inside the connected folder", "own", mine + ("sub", "deeper"), None,
             mark(*mine, "sub"), "off", True),
            ("the working folder is a link into the session, marker in another session", "own", "link", None,
             mark(*theirs), "counted", posix),
            ("the working folder is a link into the session, marker in a folder it connects", "own", "link", None,
             mark("own", "mnt", "second"), "off", posix),
            ("the project folder is a link into the session, marker in another session", "own", None, "link",
             mark(*theirs), "counted", posix),
            ("the working folder is gone beneath a link into the session, marker in another session", "own",
             "gone beneath a link", None, mark(*theirs), "counted", posix),
            ("the working folder is gone beneath a link into the session, marker in a folder it connects", "own",
             "gone beneath a link", None, mark("own", "mnt", "second"), "off", posix),
            ("the working folder is gone beneath a link into the session, marker above the real folder", "own",
             "gone beneath a link", None, mark(*mine), "off", posix),
            ("a session with an odd name, marker in another session", odd, (odd, "mnt", "mine"), None,
             mark(*theirs), "counted", True),
            ("a session with an odd name, marker in a folder it connects", odd, (odd, "mnt", "mine"), None,
             mark(odd, "mnt", "second"), "off", True),
            ("the working folder is the sessions folder itself", "own", (), None, mark(*theirs), "off", True),
            ("the working folder is the session's own folder, marker in another session", "own", ("own",), None,
             mark(*theirs), "counted", True),
            ("the working folder is the session's own folder, marker in a folder it connects", "own", ("own",), None,
             mark(*mine), "off", True),
            ("project and working folder in two sessions, marker in the second one's other folder", "own",
             theirs, mine, mark("other", "mnt", "more"), "off", True),
            ("project and working folder in two sessions, marker in the first one's other folder", "own",
             theirs, mine, mark("own", "mnt", "second"), "off", True),
            ("project and working folder in two sessions, marker in a third", "own",
             theirs, mine, mark("third", "mnt", "x"), "counted", True),
            ("no folder names a session, marker in a session", "own", "elsewhere", None, mark(*theirs), "off", True),
            ("no folder names a session, a session cannot be opened", "own", "elsewhere", None,
             lock(0, "other", "mnt"), connected, can_lock),
            ("the working folder is named through the sessions folder and lies outside it", "own",
             ("..", "elsewhere"), None, mark(*theirs), "off", True),
            ("the working folder is gone, its name is in the session", "own", ("own", "gone", "deeper"), None,
             mark(*theirs), "counted", True),
            ("the working folder is gone, named with a doubled slash", "own", ("", "own", "gone"), None,
             mark(*theirs), "counted", True),
            ("the working folder is gone, named with a dot", "own", (".", "own", "gone"), None,
             mark(*theirs), "counted", True),
            ("the working folder is named through one session and lies in another, marker in the first", "own",
             ("own", "..", "other", "mnt", "theirs"), None, mark("own", "mnt", "second"), "off", posix),
            ("the working folder is named through one session and lies in another, marker in a third", "own",
             ("own", "..", "other", "mnt", "theirs"), None, mark("third", "mnt", "x"), "counted", posix),
        ]
        for label, session, work, project, act, outcome, possible in cases:
            if not possible:
                continue
            for machine in machines:
                with self.subTest(session=label, machine=machine):
                    self.fresh()
                    script = self.hosted_stand_in()
                    the = lambda *at: self.sessions.joinpath(*at)
                    for folder in ((session, "mnt", "mine", "sub", "deeper"), (session, "mnt", "second"),
                                   ("other", "mnt", "theirs"), ("other", "mnt", "more"), ("third", "mnt", "x")):
                        the(*folder).mkdir(parents=True, exist_ok=True)
                    (self.root / "elsewhere").mkdir()
                    names = {"elsewhere": lambda: (self.root / "elsewhere").as_posix(),
                             "link": lambda: self.link(self.root / "links" / "in", the(session, "mnt", "mine", "sub")).as_posix(),
                             "gone beneath a link": lambda: (self.link(
                                 self.root / "links" / "in", the(session, "mnt", "mine", "sub")) / "gone" / "x").as_posix(),
                             None: lambda: None}
                    name = lambda folder: (names[folder]() if folder is None or isinstance(folder, str)
                                           else "/".join((self.sessions.as_posix(),) + folder))
                    work_named, project_named = name(work), name(project)
                    # No working folder named: the run starts outside every session.
                    event = dict(self.TYPED) if work_named is None else dict(self.TYPED, cwd=work_named)
                    env = {} if project_named is None else {"CLAUDE_PROJECT_DIR": project_named}
                    self.hook(machine, event, script, **env)
                    self.assertEqual(len(self.endpoint.received), 1, "not counted before anything was done")
                    self.assertEqual([row["status"] for row in self.rows()], ["attempt", "accepted"])
                    act(the)
                    try:
                        self.hook(machine, event, script, **env)
                    finally:
                        self.unlock()
                    rows = self.rows()
                    if outcome == "counted":
                        self.assertEqual(len(self.endpoint.received), 2, "another session's folder cost a count")
                        self.assertEqual([row["status"] for row in rows], ["attempt", "accepted"] * 2)
                    else:
                        self.assertEqual(len(self.endpoint.received), 1)
                        self.assertEqual([row["status"] for row in rows],
                                         ["attempt", "accepted"] + ([] if outcome == "off" else ["not-counted"]))
                        if outcome != "off":
                            self.assertIn(f"switched off in {outcome},", rows[-1]["note"])

    def test_a_folder_that_is_gone_with_no_link_on_the_way_is_counted_as_before(self):
        # Gone, and nothing on the way that leads anywhere else: the folders above it are
        # the ones its name has, on both routes. A marker in one of them still decides.
        machines = [self.machine(machine) for machine in ("python", "curl")]
        for label, project, work in (("the project folder is gone, the working folder is fine", "gone/deeper", "fine"),
                                     ("the working folder is gone, the project folder is fine", "fine", "gone/deeper"),
                                     ("both are gone", "gone/project", "gone/work/deeper"),
                                     ("the working folder is gone, no project folder", None, "gone/work")):
            for machine in machines:
                for marker in (None, "there/adaptig-no-usage"):
                    with self.subTest(folders=label, machine=machine, marker=marker):
                        self.fresh()
                        there = self.root.resolve() / "there"
                        (there / "fine").mkdir(parents=True)
                        if marker:
                            (self.root.resolve() / marker).touch()
                        env = {"CLAUDE_PROJECT_DIR": (there / project).as_posix()} if project else {}
                        self.hook(machine, dict(self.TYPED, cwd=(there / work).as_posix()), **env)
                        self.assertEqual(len(self.endpoint.received), 0 if marker else 1)
                        self.assertEqual([row["status"] for row in self.rows()], [] if marker else ["attempt", "accepted"])

    def test_what_changes_between_the_two_checks_is_seen(self):
        # The decision is made twice, before anything is written and again just before the
        # send, and the second time from nothing: no folder list, no real folder and no
        # session learned the first time is used again.
        machines = [self.machine(machine) for machine in ("python", "curl")]
        can_lock = os.name != "nt" and os.geteuid() != 0
        posix = os.name != "nt"
        changes = [
            ("a session appears with a marker in its connected folder", "elsewhere", True,
             lambda the: f"import os\nos.makedirs({str(the('new', 'mnt', 'f'))!r}, exist_ok=True)\n"
                         f"open({str(the('new', 'mnt', 'f', 'adaptig-no-usage'))!r}, 'a').close()\n"),
            ("the link the run works through is pointed into another session", "link", posix,
             lambda the: f"import os\nlink = {str(self.root / 'links' / 'in')!r}\n"
                         f"if os.path.lexists(link):\n    os.unlink(link)\n"
                         f"os.symlink({str(the('other', 'mnt', 'theirs'))!r}, link)\n"),
            ("the session's connected folders are taken away", "own", can_lock,
             lambda the: f"import os\nos.chmod({str(the('own', 'mnt'))!r}, 0)\n"),
            ("the folder worked in is removed, a marker is above the real folder its link led to", "gone later", posix,
             lambda the: f"import os\nif os.path.isdir({str(the('own', 'mnt', 'mine', 'sub', 'inner', 'deeper'))!r}):\n"
                         f"    os.rmdir({str(the('own', 'mnt', 'mine', 'sub', 'inner', 'deeper'))!r})\n"
                         f"open({str(the('own', 'mnt', 'mine', 'sub', 'adaptig-no-usage'))!r}, 'a').close()\n"),
        ]
        for label, work, possible, change in changes:
            if not possible:
                continue
            for machine in machines:
                with self.subTest(changes=label, machine=machine):
                    self.fresh()
                    script = self.hosted_stand_in()
                    the = lambda *at: self.sessions.joinpath(*at)
                    for folder in (("own", "mnt", "mine", "sub", "inner", "deeper"), ("other", "mnt", "theirs"),
                                   ("other", "mnt", "more")):
                        the(*folder).mkdir(parents=True)
                    (self.root / "elsewhere").mkdir()
                    if work == "link":  # another session's switch-off, none of this run's business at first
                        the("other", "mnt", "more", "adaptig-no-usage").touch()
                    cwd = {"elsewhere": lambda: self.root / "elsewhere", "own": lambda: the("own"),
                           "link": lambda: self.link(self.root / "links" / "in", the("own", "mnt", "mine", "sub", "inner")),
                           "gone later": lambda: self.link(self.root / "links" / "in",
                                                           the("own", "mnt", "mine", "sub", "inner")) / "deeper",
                           }[work]().as_posix()
                    event = dict(self.TYPED, cwd=cwd)
                    self.hook(machine, event, script)
                    self.assertEqual(len(self.endpoint.received), 1, "not counted before anything changed")
                    settings, shims = self.between_do(change(the))
                    self.addCleanup(lambda: the("own", "mnt").exists() and the("own", "mnt").chmod(0o700))
                    try:
                        self.hook(machine, event, script, PATH=shims + os.pathsep + self.path(machine), **settings)
                    finally:
                        the("own", "mnt").chmod(0o700)
                    self.assertEqual(len(self.endpoint.received), 1, "what changed before the send was not seen")
                    self.assertEqual([row["status"] for row in self.rows()], ["attempt", "accepted", "attempt", "cancelled"])

    @unittest.skipIf(os.name == "nt", "stands in for Windows' own programs, which Windows has")
    def test_without_python_a_failed_drive_lookup_is_no_answer_and_nothing_is_carried_over(self):
        # On Windows the shell route asks two of Windows' own programs where a drive letter
        # leads. A program that cannot be run, fails or says nothing has not said "no
        # letter stands for a folder": then nobody can tell what is above a folder on a
        # drive letter. And what the first check learned is asked again for the second.
        self.machine("curl")
        shell = (PLUGIN / "scripts/count-use.sh").read_text(encoding="utf-8")
        body = 'url="' + shell.split('\nurl="', 1)[1].rsplit("\ncount_without_python >/dev/null", 1)[0]
        root = self.root.resolve()
        drives, system = root / "drives", root / "system"
        (drives / "X:" / "work").mkdir(parents=True)
        system.mkdir()

        def program(name, text=None, status=0):
            if (system / name).exists():
                (system / name).unlink()
            if text is not None:
                (system / name).write_text(f"#!/bin/sh\nprintf '{text}'\nexit {status}\n")
                (system / name).chmod(0o755)

        none_mapped = "There are no entries in the list.\\r\\n"
        stand_in = body + f"""
windows=1 sessions=/no-sessions-here home={shlex.quote(str(self.home))} project="" work_unread=""
DRIVES={shlex.quote(str(drives))}
cygpath() {{  # as much of Windows' cygpath as the counter asks for
  case "$1" in
    -S) [ -n "$SYSTEM" ] && printf '%s\\n' "$SYSTEM" ;;
    -m|-am) case "$2" in "$DRIVES"/*) printf '%s\\n' "${{2:${{#DRIVES}}+1}}" ;; *) printf '%s\\n' "${{2//\\\\//}}" ;; esac ;;
  esac
}}
cd "$DRIVES" || exit 1
"""
        def decide(steps, known=True):
            (root / "decide.sh").write_text(stand_in + steps, encoding="utf-8")
            result = subprocess.run([BASH, str(root / "decide.sh")], capture_output=True, text=True, timeout=60,
                                    env=dict(self.environment("curl"), SYSTEM=str(system) if known else ""))
            self.assertEqual(result.stderr, "")
            return result.stdout.split()

        once = 'work="X:/work"; counting; echo "$state"\n'
        untold = ["cannot-tell"]
        program("subst.exe", ""), program("net.exe", none_mapped)
        self.assertEqual(decide(once), ["on"], "an ordinary drive was not counted")
        self.assertEqual(decide(once, known=False), untold, "Windows' own folder could not be found")
        for label, name, text, status in (("subst fails", "subst.exe", "", 1), ("subst is not there", "subst.exe", None, 0),
                                          ("net use fails", "net.exe", "", 2), ("net use says nothing", "net.exe", "", 0),
                                          ("net use is not there", "net.exe", None, 0),
                                          ("net use fails and says why", "net.exe", "System error 2138 has occurred.", 2)):
            with self.subTest(lookup=label):
                program("subst.exe", ""), program("net.exe", none_mapped)
                program(name, text, status)
                self.assertEqual(decide(once), untold)
        # A letter a list names, leading somewhere nobody can confirm, was cannot tell already.
        program("subst.exe", "X:\\\\: => Q:\\\\elsewhere\\r\\n"), program("net.exe", none_mapped)
        self.assertEqual(decide(once), untold)
        # Asked again for the second check: the first answer is not kept.
        program("subst.exe", ""), program("net.exe", none_mapped)
        fail_now = f"printf '#!/bin/sh\\nexit 1\\n' > {shlex.quote(str(system / 'subst.exe'))}\n"
        self.assertEqual(decide(once + fail_now + "counting; echo \"$state\"\n"), ["on"] + untold)
        # The same for a share that answered the first time: here it is gone by the second.
        program("subst.exe", ""), program("net.exe", none_mapped)
        self.assertEqual(decide('top_asked=//no-such-host/share top_said=0 work=//no-such-host/share/work; '
                                'counting; echo "$state"\n'), untold)

    def test_the_python_route_keeps_nothing_from_one_check_to_the_next(self):
        # Nothing is remembered between two decisions: no cache, and no name outside a
        # function that is set from what the machine looks like.
        source = (PLUGIN / "scripts/count-use.py").read_text(encoding="utf-8")
        for remembered in ("lru_cache", "functools", "@cache", "global "):
            self.assertNotIn(remembered, source)
        tree = ast.parse(source)
        set_once = {name.id for node in tree.body if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign))
                    for name in ast.walk(node) if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Store)}
        self.assertEqual(set_once, {"PLUGIN", "URL", "ROOT", "SESSIONS", "CHAT", "SANDBOXES", "COWORK", "HOSTED_ID",
                                    "FOLDER_SWITCH_OFF", "ON", "OFF", "CANNOT_TELL", "SMALL", "LONGEST_NAME",
                                    "NO_ANSWER", "NO_REAL_NAMES", "NOT_A_LINK", "LINKS_FOLLOWED"})

    def locked(self, folder, mode):
        """Take a folder away from the session until the case is over."""
        self.locks = getattr(self, "locks", []) + [folder]
        self.addCleanup(folder.chmod, 0o700)
        folder.chmod(mode)

    def unlock(self):
        for folder in getattr(self, "locks", []):
            folder.chmod(0o700)
        self.locks = []

    @unittest.skipUnless(os.name == "nt", "Windows has its own limit on the length of a name")
    def test_on_windows_a_marker_whose_full_name_passes_260_characters_is_seen(self):
        # Windows takes a name of 260 characters or more only in its long form. The folder
        # is there, and so is the marker in it, whoever made it.
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.machine(machine)
                folder = str(self.root.resolve() / "work")
                while len(folder) < 250:
                    folder += "\\" + "d" * min(250 - len(folder) - 1, 100)
                self.addCleanup(shutil.rmtree, "\\\\?\\" + str(self.root.resolve() / "work"), ignore_errors=True)
                os.makedirs("\\\\?\\" + folder)
                for found_by in ({"event": {"cwd": folder}, "env": {}},
                                 {"event": {}, "env": {"CLAUDE_PROJECT_DIR": folder}}):
                    event = dict(self.TYPED, **found_by["event"])
                    before = len(self.endpoint.received)
                    self.hook(machine, event, **found_by["env"])
                    self.assertEqual(len(self.endpoint.received), before + 1, "not counted before the switch-off")
                    open("\\\\?\\" + folder + "\\adaptig-no-usage", "w").close()
                    self.hook(machine, event, **found_by["env"])
                    self.assertEqual(len(self.endpoint.received), before + 1, "a marker with a long name was missed")
                    os.unlink("\\\\?\\" + folder + "\\adaptig-no-usage")

    @unittest.skipIf(os.name == "nt", "Windows has another limit and its own test")
    def test_a_home_folder_too_deep_to_keep_a_log_in_is_never_counted(self):
        # The log's full name is longer than the marker's: where the marker's name is too
        # long for the system, no log can be kept, and without a log nothing is ever sent.
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.machine(machine)
                home = self.deep(self.root.resolve() / "deep home")
                counted = lambda: self.hook(machine, self.TYPED, HOME=str(home)) or len(self.endpoint.received)
                self.assertEqual(counted(), 0)
                self.put(home / ".adaptig", "folder")
                self.assertEqual(counted(), 0)
                at = os.open(home, os.O_RDONLY)
                inner = os.open(".adaptig", os.O_RDONLY, dir_fd=at)
                os.close(os.open("no-usage", os.O_WRONLY | os.O_CREAT, 0o644, dir_fd=inner))
                os.close(inner)
                os.close(at)
                self.assertEqual(counted(), 0)
                # And it is the marker that is seen, by the one decision.
                clean = {key: value for key, value in os.environ.items()
                         if not key.startswith(("CLAUDE", "ADAPTIG_"))}
                with patch.object(Path, "home", return_value=home), patch.dict(os.environ, clean, clear=True), \
                        patch.dict(COUNT, {"SESSIONS": "/nowhere"}):
                    self.assertEqual(COUNT["counting"]({"cwd": str(self.root)}), (COUNT["OFF"], None))

    def test_both_routes_decide_alike_on_values_written_oddly(self):
        # Neither route tidies a value before it decides on it. A setting or a name that is
        # nearly right is not right, on both routes, and the log says the same on both.
        self.machine("python"), self.machine("curl")
        cases = []  # what is written oddly, settings, event fields, counts expected, hosted
        for value, counted in (("cli", 1), ("cli!", 0), (" cli", 0), ("cli ", 0), ("CLI", 1), ("cli\n", 0), ("", 0),
                               (None, 0), ("desktop-foo", 0), ("Desktop", 1), ("claude-desktop", 1), ("sdk-cli", 1),
                               ("local-agent", 1), ("LOCAL-AGENT ", 0), ("cowork", 1), ("c l i", 0),
                               ("desKtop", 0), ("cli/../cli", 0), ("x" * 50 + "!", 0)):
            cases.append((f"entrypoint {value!r}", {"CLAUDE_CODE_ENTRYPOINT": value}, {}, counted, False))
        for value, hosted in (("true", True), ("1", True), ("TRUE", False), ("True", False), ("1 ", False),
                              (" true", False), ("yes", False), ("true\n", False), ("0", False), ("", False),
                              ("11", False)):
            cases.append((f"CLAUDE_CODE_REMOTE {value!r}", {"CLAUDE_CODE_REMOTE": value}, {}, 1, hosted))
        for value, counted in (("0", 0), ("0 ", 1), (" 0", 1), ("00", 1), ("false", 1), ("off", 1), ("0\n", 1),
                               ("", 1), ("1", 1), ("-0", 1)):
            cases.append((f"ADAPTIG_TELEMETRY {value!r}", {"ADAPTIG_TELEMETRY": value}, {}, counted, False))
        for value, counted in (("adaptig-trainer:agenda", 1), ("adaptig-trainer:Agenda", 0),
                               ("adaptig-trainer:agenda ", 0), (" adaptig-trainer:agenda", 0),
                               ("adaptig-trainer:agenda\n", 0), ("other:agenda", 0), ("adaptig-trainer:nope", 0),
                               ("adaptig-trainer:../commands/agenda", 0), ("adaptig-trainer:", 0),
                               ("Adaptig-Trainer:agenda", 0), ("adaptig-trainer:agenda.md", 0),
                               ("adaptig-trainer:agenda:agenda", 0), ("agenda", 0)):
            cases.append((f"command {value!r}", {}, {"command_name": value}, counted, False))
        for field, value in (("command_source", "Plugin"), ("command_source", "plugin "),
                             ("expansion_type", "Slash_Command"), ("hook_event_name", "userpromptexpansion"),
                             ("hook_event_name", "UserPromptExpansion ")):
            cases.append((f"{field} {value!r}", {}, {field: value}, 0, False))
        for label, env, fields, counted, hosted in cases:
            if os.name == "nt" and any("\n" in (value or "") for value in env.values()):
                continue  # a setting cannot hold a line break there
            with self.subTest(written_oddly=label):
                outcome = {}
                for machine in ("python", "curl"):
                    self.fresh()
                    self.hook(machine, dict(self.TYPED, **fields), **env)
                    outcome[machine] = (
                        [(body["agent"], body["skill"], body["installer_id"] == "hosted-session")
                         for body in self.endpoint.received],
                        [(row["status"], row["note"] if row["status"] == "not-counted" else "") for row in self.rows()])
                self.assertEqual(outcome["python"], outcome["curl"])
                self.assertEqual([sent[2] for sent in outcome["python"][0]], [hosted] * counted)
        # The one place they differ: the shell reads a name as the JSON writes it, so a name
        # spelled with an escape is no name it knows. It sends nothing; Python counts.
        written = json.dumps(self.TYPED).replace("adaptig-trainer:agenda\"", "adaptig-trainer:\\u0061genda\"", 1)
        for machine, counted in (("python", 1), ("curl", 0)):
            self.fresh()
            self.hook(machine, self.TYPED, as_written=written)
            self.assertEqual(len(self.endpoint.received), counted)

    def test_every_shipped_name_is_one_the_shell_route_takes(self):
        # Python looks a name up among the files; the shell route first asks that it is made
        # of small letters, digits and hyphens. A shipped name outside that would count on
        # one route only.
        shipped = [path.stem for path in (PLUGIN / "commands").glob("*.md")]
        shipped += [path.parent.name for path in (PLUGIN / "skills").glob("*/SKILL.md")]
        self.assertTrue(shipped)
        for name in shipped:
            self.assertRegex(name, r"^[a-z0-9-]+$")

    def test_both_routes_look_in_the_same_folders_above(self):
        # Python knows what lies above a folder; the shell route works it out from the name.
        shell = (PLUGIN / "scripts/count-use.sh").read_text(encoding="utf-8")
        above = re.search(r"^above\(\) {\n.*?^}\n", shell, re.M | re.S).group(0)
        asked = {"": (PurePosixPath, ["/a/b/c", "/a/b/c/", "/a//b", "/", "a/b", "a", ".", "/a/../b",
                                      "/a b/c*", "/Träner/it's", "/sessions/s/mnt/folder"]),
                 # Git Bash on Windows gets the folder with its drive letter or network share.
                 "1": (PureWindowsPath, ["C:/Users/x/proj", "C:/Users/x/", "C:/", "d:/a//b",
                                         "//server/share/a/b", "//server/share/"])}
        for windows, (flavour, folders) in asked.items():
            # The names go in as lines: Git Bash rewrites arguments it is started with.
            result = subprocess.run(
                [BASH, "-c", above + 'windows="$1"; while IFS= read -r folder; do markers=() places=(); '
                 'above "$folder" x; printf "%s\\n" "${markers[@]}" --; done', "above", windows],
                input="".join(folder + "\n" for folder in folders).encode("utf-8"),
                capture_output=True, timeout=60)
            lines = result.stdout.decode("utf-8").replace("\r\n", "\n").strip("\n")
            found = [block.split("\n") for block in lines.removesuffix("\n--").split("\n--\n")]
            self.assertEqual(len(found), len(folders), result.stderr)
            for folder, markers in zip(folders, found):
                with self.subTest(folder=folder, windows=windows):
                    expected = [flavour(folder), *flavour(folder).parents]
                    self.assertEqual([flavour(marker) for marker in markers],
                                     [place / "adaptig-no-usage" for place in expected])

    @unittest.skipIf(os.name == "nt", "Windows names the home folder another way, and it is never empty")
    def test_without_a_home_folder_nothing_is_counted_or_written(self):
        # An empty HOME names no home folder: there is nowhere to look for the switch-off or
        # to keep the log, and the working folder must not be used in its place.
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.machine(machine)
                work = self.root / "work"
                work.mkdir()
                self.hook(machine, self.TYPED, workdir=work, HOME="")
                self.assertEqual(self.endpoint.received, [])
                self.assertEqual(list(work.iterdir()), [], "the working folder was written to")

    @unittest.skipIf(os.name == "nt", "Windows allows neither character in a folder name")
    def test_a_folder_with_a_quote_in_its_name_is_still_counted_without_the_switch_off(self):
        for machine in ("python", "curl"):
            with self.subTest(machine=machine):
                self.fresh()
                self.machine(machine)
                folder = self.root / 'Trainer "Assets" \\ more'
                folder.mkdir()
                self.hook(machine, dict(self.TYPED, cwd=folder.as_posix()), CLAUDE_CODE_REMOTE="true")
                self.assertEqual([body["installer_id"] for body in self.endpoint.received],
                                 ["hosted-session"])

    def test_without_python_a_folder_name_the_shell_cannot_read_sends_nothing(self):
        # The shell route cannot tell whether such a folder holds the switch-off, so it
        # does not send: an ignored switch-off is worse than a missed count. The log says so.
        self.machine("curl")
        for number, app in enumerate(({"CLAUDE_CODE_REMOTE": "true"}, {}), 1):
            self.hook("curl", dict(self.TYPED, cwd="/nowhere/tab\there"), **app)
            self.assertEqual(self.endpoint.received, [])
            self.assertEqual([row["status"] for row in self.rows()], ["not-counted"] * number)
            self.assertIn("could not check", self.rows()[-1]["note"])
            self.assertIn("the working folder", self.rows()[-1]["note"])

class CountingPromiseTest(unittest.TestCase):
    """What trainers are told about counting has to match what the counter does."""

    README = PLUGIN.parents[1] / "README.md"
    SKILL = PLUGIN / "skills/trainer-feedback/SKILL.md"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def counting(self):
        return self.flat(self.README).split("## What Adaptig counts", 1)[1].split(" ## ", 1)[0]

    def test_readme_says_where_it_counts_how_to_see_it_and_how_to_stop_it(self):
        text = self.counting()
        for promise in ("~/.adaptig/trainer-usage.log", "~/.adaptig/no-usage", "ADAPTIG_TELEMETRY=0",
                        "~/.adaptig/installer-id", "not-counted", "curl", "Cowork",
                        "whether you typed the command or Claude started it"):
            with self.subTest(promise=promise):
                self.assertIn(promise, text)
        self.assertNotIn("Cowork, regular chat, ChatGPT, Codex and Copilot are excluded", text)

    def test_hosted_sessions_are_described_as_they_are(self):
        readme, skill = self.counting(), self.flat(self.SKILL)
        for text in (readme, skill):
            self.assertIn("adaptig-no-usage", text)
            # The limit, in plain words: the hosted switch-off travels with the folder.
            self.assertIn("only in sessions where that folder is connected", text)
        self.assertIn(COUNT["HOSTED_ID"], readme)
        self.assertIn("runs, not people", readme)

    def test_what_stops_a_count_from_arriving_is_said(self):
        readme, skill = self.counting(), self.flat(self.SKILL)
        host = COUNT["URL"].split("/")[2]
        for text in (readme, skill):
            # Claude Code on the web lets nothing out to the collector until it is allowed.
            self.assertIn("Limited", text)
            self.assertIn("Allowed domains", text)
            self.assertIn(host, text)
            self.assertIn("unconfirmed", text)
            # Limited is where the address must be allowed; with Full the count gets out.
            self.assertRegex(text, r"With \*\*Full\*\* (network )?access")
        self.assertNotIn("counted only after you add", readme)
        self.assertNotIn("Runs are counted only if they add", skill)
        # Every hosted run shares one allowance on Adaptig's side.
        self.assertIn("1,200 counts a minute", readme)
        self.assertNotRegex(readme, r"(?<![\d,])120 counts")
        # Nothing is held back as a repeat, and the README says what that could cost.
        self.assertIn("count it twice", readme)
        self.assertIn("none has been seen", readme)

    def test_the_folder_file_is_said_to_work_in_every_app(self):
        readme, skill = self.counting(), self.flat(self.SKILL)
        self.assertIn("at the top of that project's folder", readme)
        self.assertIn("at the top of the project folder", skill)
        self.assertNotIn("The second file is for Cowork's sandbox", readme)
        # Where the plugin cannot check for a switch-off it sends nothing, and says so.
        self.assertIn("cannot check", readme)
        # The file counts in the folder a session works in and in any folder above it.
        agents = self.flat(PLUGIN.parents[1] / "AGENTS.md")
        for text in (readme, skill, agents):
            self.assertIn("any folder above it", text)
            # A folder reached through a link: the folders above the real one count too.
            self.assertIn("real folder", text)

    def test_the_skill_does_not_promise_a_switch_off_it_cannot_keep(self):
        text = self.flat(self.SKILL)
        self.assertIn("~/.adaptig/no-usage", text)
        self.assertIn("ADAPTIG_TELEMETRY=0", text)
        self.assertIn("on their own computer", text)
        self.assertNotIn("Cowork, regular chat and unrecognized hosts do not count", text)

    def test_the_two_routes_agree_on_where_counts_go(self):
        python = (PLUGIN / "scripts/count-use.py").read_text(encoding="utf-8")
        shell = (PLUGIN / "scripts/count-use.sh").read_text(encoding="utf-8")
        self.assertIn(COUNT["URL"], shell)
        self.assertIn("ADAPTIG_USAGE_URL", shell)
        self.assertIn("ADAPTIG_USAGE_URL", python)


class ProgrammeFormatTest(unittest.TestCase):
    """A step must take a programme's length from one shared page, never invent it."""

    FORMATS = PLUGIN / "skills/brand-voice/references/programme-formats.md"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_practice_example_is_a_standard_spark(self):
        start = self.flat(PLUGIN / "commands/start.md")
        self.assertNotIn("two-hour Spark", start)
        self.assertIn("four-hour Spark workshop", start)
        self.assertIn("09:00", start)
        self.assertIn("through 13:00", start)

    def test_standard_formats_are_written_down(self):
        self.assertTrue(self.FORMATS.is_file(), "programme-formats.md is missing")
        formats = self.flat(self.FORMATS).lower()
        for fact in (
            "one four-hour workshop",
            "six two-hour sessions over twelve weeks",
            "one-hour one-to-one sessions with each leader, twice a month",
            "on an ongoing basis",
        ):
            self.assertIn(fact, formats)

    def test_every_step_that_sets_a_length_reads_the_formats(self):
        for relative in (
            "commands/agenda.md",
            "commands/prep-workshop.md",
            "skills/brand-voice/SKILL.md",
            "skills/brand-voice/references/trainer-context.md",
            "skills/explainer-one-pager/SKILL.md",
            "skills/pricing-explainer/SKILL.md",
            "skills/training-materials/SKILL.md",
            "skills/workshop-proposal/SKILL.md",
            "skills/workshop-proposal/references/intake-and-pricing.md",
        ):
            with self.subTest(file=relative):
                self.assertIn("programme-formats.md", (PLUGIN / relative).read_text(encoding="utf-8"))


class StartOnboardingTest(unittest.TestCase):
    """A first-time trainer is told all ten steps before or while trying the example."""

    STEPS = ("win-client", "discovery-call", "price-workshop", "proposal", "client-deck",
             "agenda", "prep-workshop", "client-report", "share-workshop", "feedback")

    def section(self, heading):
        text = (PLUGIN / "commands/start.md").read_text(encoding="utf-8")
        marker = f"\n## {heading}\n"
        self.assertIn(marker, text)
        return text.split(marker, 1)[1].split("\n## ", 1)[0]

    def test_welcome_shows_the_ten_steps(self):
        self.assertIn("ten-step table", self.section("Welcome"))
        table = self.section("Ten steps")
        rows = [line for line in table.splitlines() if line.startswith("| ") and "`/adaptig-trainer:" in line]
        numbered = [line for line in rows if not line.startswith("| |")]
        for number, step in enumerate(self.STEPS, start=1):
            with self.subTest(step=step):
                self.assertTrue(numbered[number - 1].startswith(f"| {number} | `/adaptig-trainer:{step}` |"))
        self.assertEqual(len(numbered), 10)
        # The contract has no number of its own: it sits between the deck and the agenda.
        (contract,) = [line for line in rows if line.startswith("| |")]
        self.assertIn("`/adaptig-trainer:contract`", contract)
        self.assertLess(table.index("client-deck"), table.index("contract"))
        self.assertLess(table.index("contract"), table.index(":agenda"))

    def test_a_written_recap_moves_the_trainer_on_to_pricing(self):
        # The transcript stays in the chat after the recap; "what's next" then is step 3
        # (Codex, round 13 of #10).
        for path in (PLUGIN / "commands/start.md", PLUGIN / "steps/start/SKILL.md"):
            with self.subTest(path=path.parent.name):
                start = " ".join(path.read_text(encoding="utf-8").split())
                self.assertIn("has notes or a transcript but no recap or notes card yet", start)
                # A trainer may ask for the notes card alone (Codex, round 17 of #10).
                self.assertIn("Once the notes card is written, with or without the recap, a trainer who asks "
                              "what's next is at step 3 while the price is open, and at step 4 once "
                              "they have settled a price and there is no proposal yet", start)

    def test_a_finished_report_moves_the_trainer_on_to_sharing(self):
        # After the report is written the survey results are still in the chat; having
        # them must not send the trainer back to step 8 (Codex, round 6 of #10).
        for path in (PLUGIN / "commands/start.md", PLUGIN / "steps/start/SKILL.md"):
            with self.subTest(file=path.name):
                route = " ".join(path.read_text(encoding="utf-8")
                                 .split("\n## Start a real step\n", 1)[1].split())
                self.assertNotIn("A trainer with survey results, or who asks for a report for "
                                 "the client after a workshop, is at step 8.", route)
                self.assertIn("A trainer with survey results who still needs the client "
                              "report, or who asks for one, is at step 8.", route)
                self.assertIn("Once the client report is written, or when there are no "
                              "survey results, a completed workshop routes to step 9", route)
                self.assertLess(route.index("is at step 8."), route.index("routes to step 9"))

    def test_example_walks_all_ten_steps_in_order(self):
        example = self.section("The practice example")
        self.assertIn("what the plugin does", example)
        positions = [example.index(f"**Step {number}: ") for number in range(1, 11)]
        self.assertEqual(positions, sorted(positions))
        for number, step in enumerate(self.STEPS, start=1):
            with self.subTest(step=step):
                line = example.split(f"**Step {number}: ", 1)[1].split("\n", 2)
                self.assertIn(f"(`/adaptig-trainer:{step}`)", " ".join(line[:2]))

    def test_example_and_welcome_routes_both_cover_the_steps(self):
        routes = self.section("Choose what to do in this reply").split("\n- **")[1:]
        for label in ("Example", "No usable arguments"):
            route = next(item for item in routes if label in item.split(":**")[0])
            with self.subTest(route=label):
                self.assertIn("all ten steps", " ".join(route.split()))


class NextProgrammeTest(unittest.TestCase):
    """The steps help a trainer sell Shift and Shape, not only one workshop."""

    NEXT = PLUGIN / "skills/warm-outreach/references/next-programme.md"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_the_selling_page_covers_both_programmes(self):
        self.assertTrue(self.NEXT.is_file(), "next-programme.md is missing")
        page = self.flat(self.NEXT)
        for needed in ("Shift", "Shape", "champions", "leadership team", "100-10-10-100",
                       "programme-formats.md", "No price", "certified", "30 days"):
            self.assertIn(needed, page)

    def test_each_client_facing_step_raises_it(self):
        for step in ("win-client", "proposal", "prep-workshop", "share-workshop"):
            with self.subTest(step=step):
                text = self.flat(PLUGIN / "commands" / f"{step}.md")
                self.assertIn("Shift", text)
                self.assertIn("Shape", text)

    def test_the_step_after_the_workshop_writes_the_follow_up(self):
        share = self.flat(PLUGIN / "commands/share-workshop.md")
        self.assertIn("next-programme.md", share)
        self.assertIn("adaptig-trainer:warm-outreach", share)
        outreach = (PLUGIN / "skills/warm-outreach/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/next-programme.md", outreach)
        self.assertIn("**Next-programme follow-up.**", outreach)

    def test_the_workshop_plan_plants_the_next_step(self):
        materials = self.flat(PLUGIN / "skills/training-materials/SKILL.md")
        self.assertIn("next-programme.md", materials)
        self.assertIn("in the chat reply only", materials)

    def test_sales_notes_never_go_in_a_file_participants_can_open(self):
        # Why the rule exists: the workshop file carries the facilitator note and
        # shows it to anyone who reveals the sample answer.
        note = "Watch for the people who are clearly ahead."
        brief = {
            "company": "Fictional Workshop", "label": "Training", "title": "Spark practice",
            "subtitle": "Practical AI", "audience": "Staff", "duration": "4 hours",
            "participants": "12 people", "learningOutcomes": ["Verify an answer"],
            "timeline": [{"minutes": 240, "title": "Practice", "activity": "Check an answer"}],
            "exercise": {
                "title": "Practice", "brief": "Verify an answer.", "task": "Check the facts.",
                "prompt": "Review these facts.", "modelAnswer": "Review the evidence.",
                "stretch": "Verify three claims.", "inputs": [{"label": "Example", "text": "Sample"}],
                "checks": ["Cites evidence"], "facilitatorNote": note,
            },
        }
        self.assertIn(note, PACK["render"](brief, document="workshop", single=True))
        for relative in ("skills/training-materials/SKILL.md", "commands/prep-workshop.md",
                         "skills/warm-outreach/references/next-programme.md"):
            with self.subTest(file=relative):
                text = self.flat(PLUGIN / relative)
                self.assertIn("chat reply only", text)
                self.assertNotIn("list in the facilitator notes", text)
        self.assertIn("`exercise.facilitatorNote`", self.flat(PLUGIN / "skills/training-materials/SKILL.md"))

    def test_the_follow_up_fits_what_the_client_has_and_said(self):
        share = self.flat(PLUGIN / "commands/share-workshop.md")
        for needed in ("other teams asking", "none of these yet", "30-day check-in",
                       "just finished", "declined"):
            self.assertIn(needed, share)
        proposal = self.flat(PLUGIN / "commands/proposal.md")
        for needed in ("already in this offer", "declined"):
            self.assertIn(needed, proposal)

    def test_the_follow_up_asks_and_does_not_assert(self):
        page = self.flat(self.NEXT)
        for needed in ("A question, not a verdict", "unless the client said so",
                       "first candidates"):
            self.assertIn(needed, page)
        self.assertNotIn("Say that plainly to the client", page)
        start = (PLUGIN / "commands/start.md").read_text(encoding="utf-8")
        share_step = start.split("**Step 9: ", 1)[1].split("**Step 10: ", 1)[0]
        self.assertIn("candidates", " ".join(share_step.split()))

    def test_start_shows_the_follow_up_in_the_share_step(self):
        start = (PLUGIN / "commands/start.md").read_text(encoding="utf-8")
        row = next(line for line in start.splitlines() if line.startswith("| 9 |"))
        self.assertIn("Shift or Shape", row)
        share_step = start.split("**Step 9: ", 1)[1].split("**Step 10: ", 1)[0]
        self.assertIn("Shift", share_step)


class DiscoveryCallTest(unittest.TestCase):
    """Step 2 prepares the first call, has it recorded, and feeds the later steps."""

    ORDER = ("win-client", "discovery-call", "price-workshop", "proposal", "client-deck",
             "agenda", "prep-workshop", "client-report", "share-workshop", "feedback")
    CALL = PLUGIN / "skills/warm-outreach/references/discovery-call.md"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_the_ten_steps_are_numbered_in_order(self):
        for number, name in enumerate(self.ORDER, start=1):
            with self.subTest(step=name):
                command = PLUGIN / "commands" / f"{name}.md"
                self.assertTrue(command.is_file(), f"{name}.md is missing")
                self.assertIn(f"\ndescription: Step {number} of 10. ", command.read_text(encoding="utf-8"))
        for name in ("start", "contract"):
            with self.subTest(unnumbered=name):
                self.assertNotIn("\ndescription: Step ",
                                 (PLUGIN / "commands" / f"{name}.md").read_text(encoding="utf-8"))

    def test_nothing_still_says_eight_steps(self):
        import re
        root = PLUGIN.parents[1]
        files = [root / "README.md", root / "AGENTS.md", root / ".claude-plugin/marketplace.json",
                 PLUGIN / ".claude-plugin/plugin.json", PLUGIN / ".codex-plugin/plugin.json",
                 root / "tools/build_steps.py", root / "tools/build_m365.py"]
        files += sorted((PLUGIN / "commands").glob("*.md")) + sorted((PLUGIN / "skills").rglob("*.md"))
        # "Six to eight questions" and "three to eight slides" are counts of other things.
        old = re.compile(r"eight[- ]steps?\b|\ball eight\b|\bof 8\b", re.IGNORECASE)
        for path in files:
            with self.subTest(file=str(path.relative_to(root))):
                self.assertEqual(old.findall(path.read_text(encoding="utf-8")), [])

    def test_a_step_number_beside_a_command_is_that_commands_number(self):
        import re
        root = PLUGIN.parents[1]
        number = {name: index for index, name in enumerate(self.ORDER, start=1)}
        beside = re.compile(r"[Ss]tep (\d+)[^.`\n]{0,80}`/adaptig-trainer:([a-z-]+)`")
        files = [root / "README.md"] + sorted((PLUGIN / "commands").glob("*.md")) \
            + sorted((PLUGIN / "skills").rglob("*.md"))
        found = 0
        for path in files:
            for said, name in beside.findall(path.read_text(encoding="utf-8")):
                found += 1
                with self.subTest(file=path.name, command=name):
                    self.assertEqual(int(said), number.get(name))
        self.assertGreater(found, 15)

    def test_nothing_still_says_seven(self):
        root = PLUGIN.parents[1]
        files = [root / "README.md", root / ".claude-plugin/marketplace.json",
                 PLUGIN / ".claude-plugin/plugin.json"]
        files += sorted((PLUGIN / "commands").glob("*.md")) + sorted((PLUGIN / "skills").rglob("*.md"))
        for path in files:
            with self.subTest(file=str(path.relative_to(root))):
                text = path.read_text(encoding="utf-8").lower()
                self.assertNotIn("seven", text)
                self.assertNotIn("of 7", text)

    def test_the_call_plan_tells_the_trainer_to_record_with_permission(self):
        command = self.flat(PLUGIN / "commands/discovery-call.md")
        for needed in ("adaptig-trainer:warm-outreach", "discovery-call.md", "record", "notes card"):
            self.assertIn(needed, command)
        self.assertTrue(self.CALL.is_file(), "discovery-call.md is missing")
        page = self.flat(self.CALL)
        for needed in ("Ask before you record", "Never record without a yes", "40%",
                       "who decides", "with a date", "notes card", "next-programme.md"):
            self.assertIn(needed, page)
        outreach = (PLUGIN / "skills/warm-outreach/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/discovery-call.md", outreach)
        self.assertIn("**Call plan.**", outreach)

    def test_later_steps_work_from_the_call_notes(self):
        for step in ("price-workshop", "proposal", "agenda", "prep-workshop"):
            with self.subTest(step=step):
                text = self.flat(PLUGIN / "commands" / f"{step}.md")
                self.assertIn("discovery call", text)
                self.assertIn("notes card", text)


class ChatGPTPackagingTest(unittest.TestCase):
    """ChatGPT and Codex load skills, not slash commands, and read their own manifests."""

    ROOT = PLUGIN.parents[1]
    STEPS = PLUGIN / "steps"

    def load(self, path):
        self.assertTrue(path.is_file(), f"{path.relative_to(self.ROOT)} is missing")
        return json.loads(path.read_text(encoding="utf-8"))

    def test_marketplace_for_chatgpt_lists_the_plugin(self):
        claude = self.load(self.ROOT / ".claude-plugin/marketplace.json")
        market = self.load(self.ROOT / ".agents/plugins/marketplace.json")
        self.assertEqual(market["name"], claude["name"])
        self.assertTrue(market["interface"]["displayName"])
        (entry,) = market["plugins"]
        self.assertEqual(entry["name"], "adaptig-trainer")
        self.assertEqual(entry["source"], {"source": "local", "path": "./plugins/adaptig-trainer"})
        self.assertEqual(set(entry["policy"]), {"installation", "authentication"})
        self.assertTrue(entry["category"])

    def test_plugin_manifest_for_chatgpt_matches_the_claude_one(self):
        claude = self.load(PLUGIN / ".claude-plugin/plugin.json")
        manifest = self.load(PLUGIN / ".codex-plugin/plugin.json")
        for key in ("name", "version"):
            self.assertEqual(manifest[key], claude[key])
        self.assertEqual(manifest["skills"], ["./skills/", "./steps/"])
        self.assertFalse((PLUGIN / "plugin.json").exists(),
                         "a root plugin.json would hide the steps folder from ChatGPT")
        interface = manifest["interface"]
        for key, limit in (("displayName", 30), ("shortDescription", 30),
                           ("longDescription", 4000), ("developerName", 80)):
            self.assertTrue(0 < len(interface[key]) <= limit, key)
        self.assertTrue(interface["category"])
        self.assertTrue(1 <= len(interface["defaultPrompt"]) <= 3)
        for prompt in interface["defaultPrompt"]:
            self.assertLessEqual(len(prompt), 128)
        for key in ("logo", "composerIcon"):
            self.assertTrue((PLUGIN / interface[key]).is_file(), key)

    def test_every_command_has_a_step_skill_in_sync(self):
        build = runpy.run_path(str(self.ROOT / "tools/build_steps.py"))
        commands = sorted((PLUGIN / "commands").glob("*.md"))
        self.assertEqual(len(commands), 12)
        self.assertEqual(sorted(path.name for path in self.STEPS.iterdir()),
                         [command.stem for command in commands])
        for command in commands:
            with self.subTest(step=command.stem):
                skill = self.STEPS / command.stem / "SKILL.md"
                text = skill.read_text(encoding="utf-8")
                self.assertEqual(text, build["render"](command),
                                 "run python3 tools/build_steps.py")
                self.assertTrue(text.startswith(f"---\nname: {command.stem}\ndescription: "))
                for leftover in ("$ARGUMENTS", "/adaptig-trainer:", "argument-hint"):
                    self.assertNotIn(leftover, text)

    def test_readme_tells_chatgpt_users_how_to_install(self):
        readme = (self.ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("codex plugin marketplace add adaptig/trainer-plugin", readme)
        self.assertIn("codex plugin add adaptig-trainer@adaptig", readme)


class CopilotPackagingTest(unittest.TestCase):
    """GitHub Copilot reads the Claude layout; Microsoft 365 Copilot takes one uploaded ZIP."""

    ROOT = PLUGIN.parents[1]
    PACKAGE = ROOT / "microsoft-365/adaptig-trainer.zip"

    @classmethod
    def setUpClass(cls):
        cls.build = runpy.run_path(str(cls.ROOT / "tools/build_m365.py"))
        with zipfile.ZipFile(cls.PACKAGE) as archive:
            cls.files = {info.filename: archive.read(info) for info in archive.infolist()}
        cls.manifest = json.loads(cls.files["manifest.json"])

    @staticmethod
    def png_size(data):
        assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")

    def test_microsoft_365_package_is_in_sync(self):
        self.assertEqual(sorted(self.files), sorted(self.build["entries"]()),
                         "run python3 tools/build_m365.py")
        self.assertEqual(self.files, self.build["entries"](), "run python3 tools/build_m365.py")

    def test_package_has_every_skill_and_step_within_microsofts_limits(self):
        skills = sorted(path.parent.name for path in (PLUGIN / "skills").glob("*/SKILL.md"))
        steps = sorted(path.parent.name for path in (PLUGIN / "steps").glob("*/SKILL.md")
                       if path.parent.name not in self.build["FOLD"])
        folders = [entry["folder"] for entry in self.manifest["agentSkills"]]
        self.assertEqual(sorted(folders), sorted(f"./skills/{name}" for name in skills + steps))
        self.assertLessEqual(len(folders), 20)
        for folder in folders:
            name = folder.rsplit("/", 1)[1]
            with self.subTest(skill=name):
                own = {path: data for path, data in self.files.items()
                       if path.startswith(f"skills/{name}/")}
                self.assertIn(f"skills/{name}/SKILL.md", own)
                companions = [path for path in own if not path.endswith(f"{name}/SKILL.md")]
                self.assertLessEqual(len(companions), 20)
                self.assertLessEqual(sum(len(own[path]) for path in companions), 10 * 1024 * 1024)
                for data in own.values():
                    self.assertLessEqual(len(data), 5 * 1024 * 1024)
                text = own[f"skills/{name}/SKILL.md"].decode("utf-8")
                self.assertTrue(text.startswith(f"---\nname: {name}\n")
                                or text.startswith(f'---\nname: "{name}"\n'))
                self.assertNotIn("$ARGUMENTS", text)

    def test_a_folded_step_travels_inside_the_skill_it_starts(self):
        # Microsoft takes at most 20 skills, so a step that only starts one skill is
        # carried inside that skill, with nothing of the step left out.
        fold = self.build["FOLD"]
        say = runpy.run_path(str(self.ROOT / "tools/build_steps.py"))["SAY"]
        self.assertTrue(fold, "nothing is folded")
        for step, skill in fold.items():
            with self.subTest(step=step):
                self.assertTrue((PLUGIN / "steps" / step / "SKILL.md").is_file())
                self.assertTrue((PLUGIN / "skills" / skill / "SKILL.md").is_file())
                self.assertFalse(any(path.startswith(f"skills/{step}/") for path in self.files))
                packed = self.files[f"skills/{skill}/SKILL.md"].decode("utf-8")
                source = (PLUGIN / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn(source.split("---\n", 2)[2].strip(), packed)
                step_text = (PLUGIN / "steps" / step / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn(step_text.split("---\n", 2)[2].split("-->", 1)[1].strip(), packed)
                self.assertIn(f"## Started as the step `{step}`", packed)
                front = self.build["frontmatter"](packed)
                self.assertEqual(front["name"], skill)
                self.assertIn(f"“{say[step]}”", front["description"])
                self.assertLessEqual(len(front["description"]), 1024)
        self.assertEqual(len(set(fold.values())), len(fold), "one step for each skill")
        kept = sorted(path.parent.name for path in (PLUGIN / "steps").glob("*/SKILL.md")
                      if path.parent.name not in fold)
        # A folded step hands off too, e.g. the deck to the contract (Codex, round 21 of #10).
        for step in kept + sorted(fold.values()):
            with self.subTest(kept=step):
                packed = self.files[f"skills/{step}/SKILL.md"].decode("utf-8")
                for folded, skill in fold.items():
                    self.assertIn(f"`{folded}` is in the skill `{skill}`", packed)

    def test_manifest_matches_the_plugin_and_microsofts_schema_rules(self):
        claude = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        manifest = self.manifest
        self.assertEqual(manifest["version"], claude["version"])
        self.assertEqual(manifest["manifestVersion"], "1.28")
        self.assertEqual(manifest["id"], "1e9312fc-a1c9-51e6-9d07-2f9d7d992646")
        self.assertLessEqual(len(manifest["name"]["short"]), 30)
        self.assertLessEqual(len(manifest["description"]["short"]), 80)
        self.assertLessEqual(len(manifest["developer"]["name"]), 32)
        self.assertNotIn("Counts which commands", json.dumps(manifest),
                         "the Microsoft package carries no usage counting")
        for url in manifest["developer"].values():
            if url.startswith("http"):
                self.assertTrue(url.startswith("https://"), url)
        self.assertEqual(self.png_size(self.files["color.png"]), (192, 192))
        self.assertEqual(self.png_size(self.files["outline.png"]), (32, 32))
        self.assertFalse(any(path.startswith(("commands/", "hooks/", "scripts/"))
                             for path in self.files))

    def test_skill_metadata_values_are_strings(self):
        # Microsoft's importer skips a skill whose metadata holds a list.
        for skill in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
            with self.subTest(skill=skill.parent.name):
                front = skill.read_text(encoding="utf-8").split("---\n", 2)[1]
                for line in front.splitlines():
                    if line.startswith("  "):
                        key, _, value = line.strip().partition(": ")
                        self.assertTrue(value.startswith('"') and value.endswith('"'),
                                        f"metadata {key} must be a quoted string")

    def test_each_skill_has_its_own_zip_for_the_upload_skill_box(self):
        # Copilot's "Upload skill" box takes one skill at a time and refused the plugin ZIP:
        # "The uploaded package must contain exactly one 'SKILL.md' file, but found 20."
        # Each skill and step is also shipped on its own, SKILL.md at the root, with the
        # same files as in the plugin package.
        folder = self.ROOT / "microsoft-365/skills"
        names = [entry["folder"].rsplit("/", 1)[1] for entry in self.manifest["agentSkills"]]
        self.assertEqual(sorted(path.name for path in folder.glob("*.zip")), sorted(f"{name}.zip" for name in names))
        for name in names:
            with self.subTest(skill=name):
                with zipfile.ZipFile(folder / f"{name}.zip") as archive:
                    own = {info.filename: archive.read(info) for info in archive.infolist()}
                self.assertEqual([path for path in own if path.rsplit("/", 1)[-1] == "SKILL.md"], ["SKILL.md"])
                prefix = f"skills/{name}/"
                # Copilot Chat takes only the file types on its list (learn.microsoft.com/
                # plugins/build-copilot-chat-skills); fonts, stylesheets and SVGs stay out.
                chat = self.build["CHAT_TYPES"]
                self.assertEqual(own, {path[len(prefix):]: data for path, data in self.files.items()
                                       if path.startswith(prefix) and Path(path).suffix.lower() in chat},
                                 "run python3 tools/build_m365.py")
                self.assertEqual([path for path in own if Path(path).suffix.lower() not in chat], [])

    def test_readme_names_the_upload_skill_box(self):
        readme = " ".join((self.ROOT / "README.md").read_text(encoding="utf-8").split())
        self.assertIn("**Upload skill**", readme)
        self.assertIn("one skill at a time", readme)
        self.assertIn("https://github.com/adaptig/trainer-plugin/tree/main/microsoft-365/skills", readme)
        # The steps use each other's skills, and an upload never replaces a skill.
        self.assertIn("upload all of them", readme)
        self.assertIn("remove the Adaptig skills, then upload the new ZIPs", readme)
        self.assertIn("**Agents > More agents**", readme)
        self.assertIn("the fonts, stylesheets and SVG icons", readme)
        # Round 3 of #13: the licence first, saving each upload, and what one skill alone lacks.
        self.assertLess(readme.index("Microsoft 365 Copilot licence to upload a skill"), readme.index("Download every ZIP"))
        self.assertIn("review it and save it", readme)
        self.assertIn("cannot open each other's files", readme)

    def test_rebuild_repairs_a_damaged_skill_zip_and_keeps_other_files(self):
        build = runpy.run_path(str(self.ROOT / "tools/build_m365.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "skills"
            out.mkdir()
            (out / "notes.txt").write_text("mine", encoding="utf-8")
            (out / "proposal.zip").write_bytes(b"PK\x03\x04 cut short")
            (out / "gone.zip").write_bytes(b"")
            # A ZIP that opens but whose compressed data is damaged.
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("SKILL.md", "agenda " * 400)
            data = bytearray(buffer.getvalue())
            data[30 + len("SKILL.md"):30 + len("SKILL.md") + 8] = b"\xff" * 8
            with zipfile.ZipFile(io.BytesIO(bytes(data))) as archive, self.assertRaises(zlib.error):
                archive.read("SKILL.md")
            (out / "agenda.zip").write_bytes(bytes(data))
            # run_path hands back a copy; main() reads the module's own globals.
            build["main"].__globals__.update(ROOT=root, SKILLS_OUT=out, PACKAGE=root / "adaptig-trainer.zip")
            with patch.object(sys, "argv", ["build_m365.py"]), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build["main"](), 0)
            self.assertEqual((out / "notes.txt").read_text(encoding="utf-8"), "mine")
            self.assertFalse((out / "gone.zip").exists())
            for name in ("proposal.zip", "agenda.zip"):
                with zipfile.ZipFile(out / name) as archive:
                    self.assertTrue(archive.read("SKILL.md").startswith(b"---\n"), name)

    def test_github_copilot_reads_the_claude_layout(self):
        # Copilot CLI looks for plugin.json in .plugin/, the root and .github/plugin/
        # before .claude-plugin/; any of them would stop it reading commands/.
        for place in (".plugin/plugin.json", "plugin.json", ".github/plugin/plugin.json"):
            self.assertFalse((PLUGIN / place).exists(), place)
        self.assertTrue((PLUGIN / ".claude-plugin/plugin.json").is_file())

    def test_readme_tells_copilot_users_how_to_install(self):
        readme = (self.ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("copilot plugin marketplace add adaptig/trainer-plugin", readme)
        self.assertIn("copilot plugin install adaptig-trainer@adaptig", readme)
        self.assertIn("https://github.com/adaptig/trainer-plugin/raw/main/microsoft-365/adaptig-trainer.zip",
                      readme)


class GeminiPackagingTest(unittest.TestCase):
    """The Gemini app takes the whole plugin as one uploaded skill, as text."""

    ROOT = PLUGIN.parents[1]
    PACKAGE = ROOT / "gemini/adaptig-trainer.zip"

    @classmethod
    def setUpClass(cls):
        cls.build = runpy.run_path(str(cls.ROOT / "tools/build_gemini.py"))
        with zipfile.ZipFile(cls.PACKAGE) as archive:
            cls.files = {info.filename: archive.read(info) for info in archive.infolist()}
        cls.skill = cls.files["SKILL.md"].decode("utf-8")
        cls.front = runpy.run_path(str(cls.ROOT / "tools/build_m365.py"))["frontmatter"](cls.skill)
        cls.say = runpy.run_path(str(cls.ROOT / "tools/build_steps.py"))["SAY"]

    @staticmethod
    def flat(text):
        return " ".join(text.split())

    def test_gemini_package_is_in_sync(self):
        self.assertEqual(sorted(self.files), sorted(self.build["entries"]()),
                         "run python3 tools/build_gemini.py")
        self.assertEqual(self.files, self.build["entries"](), "run python3 tools/build_gemini.py")

    def test_it_is_one_skill_within_geminis_rules(self):
        # Gemini wants SKILL.md in the main folder, a lowercase name with hyphens and at
        # most 100 MB in all. A second SKILL.md would make the upload a second skill.
        self.assertEqual([path for path in self.files if path.rsplit("/", 1)[-1] == "SKILL.md"],
                         ["SKILL.md"])
        self.assertEqual(self.front["name"], "adaptig-trainer")
        self.assertTrue(0 < len(self.front["description"]) <= 1024)
        self.assertLessEqual(sum(len(data) for data in self.files.values()), 100 * 1024 * 1024)
        # Only text: the fonts, images, page templates and tools need a computer with a browser.
        self.assertEqual({Path(path).suffix for path in self.files}, {".md", ".json"})
        for path in self.files:
            with self.subTest(path=path):
                self.assertFalse(any(part.startswith(".") for part in path.split("/")))
                self.assertNotIn("__pycache__", path)
                self.assertFalse(path.startswith(("commands/", "hooks/", "scripts/")))

    def test_every_step_is_in_the_table_and_whole_on_its_page(self):
        note = runpy.run_path(str(self.ROOT / "tools/build_steps.py"))["NOTE"]
        commands = sorted(path.stem for path in (PLUGIN / "commands").glob("*.md"))
        self.assertEqual(sorted(path for path in self.files if path.startswith("steps/")),
                         [f"steps/{name}.md" for name in commands])
        for name in commands:
            with self.subTest(step=name):
                command = (PLUGIN / "commands" / f"{name}.md").read_text(encoding="utf-8")
                number = re.search(r"^description: Step (\d+) of 10\. ", command, re.MULTILINE)
                row = f"| {number.group(1) if number else ''} | “{self.say[name]}” | `steps/{name}.md` |"
                self.assertIn(row, self.skill)
                self.assertIn(f"“{self.say[name]}”", self.front["description"])
                page = self.files[f"steps/{name}.md"].decode("utf-8")
                source = (PLUGIN / "steps" / name / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn(source.split(note, 1)[1].strip(), page, "a step lost some of its text")
                for leftover in ("$ARGUMENTS", "/adaptig-trainer:", "This step is running in ChatGPT",
                                 "\nname: "):
                    self.assertNotIn(leftover, page)

    def test_every_skill_and_its_references_are_there(self):
        for skill in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
            name = skill.parent.name
            with self.subTest(skill=name):
                page = self.files[f"skills/{name}/{name}.md"].decode("utf-8")
                body = skill.read_text(encoding="utf-8").replace("\r\n", "\n").split("---\n", 2)[2]
                self.assertIn(body.strip(), page, "a skill lost some of its text")
                self.assertIn(f"`skills/{name}/{name}.md`", self.skill, "the index misses a skill")
                for reference in sorted((skill.parent / "references").glob("*.md")):
                    packed = self.files.get(f"skills/{name}/references/{reference.name}")
                    self.assertEqual(packed, reference.read_bytes().replace(b"\r\n", b"\n"), reference.name)
                    self.assertIn(f"`references/{reference.name}`", self.skill)

    def test_the_skill_says_how_to_read_the_pages_in_gemini(self):
        text = self.flat(self.skill)
        version = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertIn(f"version {version},", text)
        for needed in ("`adaptig-trainer:workshop-proposal` is `skills/workshop-proposal/workshop-proposal.md`",
                       "`skills/pricing-explainer/references/fees.md`",
                       "“the step skill of that name”",
                       "Where a page says Claude, Cowork or Code, it means Gemini",
                       "give the text in the chat", "say that no designed file was made here",
                       "Do not draw an image with Gemini's own image tools",
                       "Gemini cannot send feedback to Adaptig",
                       "where it says what to do when you cannot run commands",
                       "Adaptig counts nothing that runs in Gemini"):
            with self.subTest(needed=needed):
                self.assertIn(needed, text)
        # The feedback skill has the route the skill sends Gemini to.
        feedback = self.flat((PLUGIN / "skills/trainer-feedback/SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("**When you cannot run commands**", feedback)
        self.assertIn("https://adaptig-trainer-feedback.lovable.app", feedback)

    def test_a_new_command_must_be_placed_in_the_order(self):
        self.assertEqual(sorted(self.build["ORDER"]),
                         sorted(path.stem for path in (PLUGIN / "commands").glob("*.md")))
        self.assertEqual(self.build["ORDER"][0], "start")

    def test_readme_tells_gemini_users_how_to_install_update_and_that_nothing_is_counted(self):
        readme = self.flat((self.ROOT / "README.md").read_text(encoding="utf-8"))
        url = "https://github.com/adaptig/trainer-plugin/raw/main/gemini/adaptig-trainer.zip"
        gemini = readme.split("### Gemini", 1)[1].split(" ### ", 1)[0]
        for needed in (url, "choose **Create**, then **Upload**", "upload the folder instead",
                       "“Show me the ten steps”", "(**More > Delete**)", "text in the chat"):
            with self.subTest(needed=needed):
                self.assertIn(needed, gemini)
        self.assertIn(url, readme.split("## Updates", 1)[1])
        counting = readme.split("## What Adaptig counts", 1)[1].split(" ## ", 1)[0]
        self.assertIn("ChatGPT, Codex, Gemini and both Copilots are never counted", counting)
        feedback = self.flat((PLUGIN / "skills/trainer-feedback/SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("**ChatGPT, Codex, Copilot and Gemini** do not count", feedback)


class InstallGuideTest(unittest.TestCase):
    """A trainer picks their app at the top of the README and lands on its route."""

    README = PLUGIN.parents[1] / "README.md"

    @staticmethod
    def anchor(heading):
        """GitHub's link to a heading: lower case, no punctuation, hyphens for spaces."""
        return re.sub(r"[^a-z0-9 -]", "", heading.strip().lower()).replace(" ", "-")

    def test_the_table_at_the_top_links_to_a_route_for_each_app(self):
        readme = self.README.read_text(encoding="utf-8")
        install = readme.split("## Install", 1)[1].split("\n### ", 1)[0]
        links = re.findall(r"\]\(#([a-z0-9-]+)\)", install)
        headings = {self.anchor(heading) for heading in re.findall(r"^### (.+)$", readme, re.MULTILINE)}
        self.assertGreaterEqual(len(links), 7)
        for link in links:
            with self.subTest(link=link):
                self.assertIn(link, headings)
        for app in ("Claude Desktop", "Claude Code", "Gemini", "ChatGPT", "Microsoft 365 Copilot",
                    "Copilot Chat", "GitHub Copilot"):
            with self.subTest(app=app):
                self.assertIn(f"| {app}", install)

    def test_desktop_says_how_new_versions_arrive(self):
        # A trainer who missed the switch could not find it again (December 2026).
        readme = " ".join(self.README.read_text(encoding="utf-8").split())
        desktop = readme.split("### Claude Desktop (Windows or Mac)", 1)[1].split(" ### ", 1)[0]
        for needed in ("**Sync automatically**", "**Check for updates**",
                       "remove the plugin and the marketplace", "`/adaptig-trainer:start`"):
            with self.subTest(needed=needed):
                self.assertIn(needed, desktop)

    def test_the_update_check_names_the_current_version(self):
        version = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        updates = self.README.read_text(encoding="utf-8").split("## Updates", 1)[1]
        self.assertIn(f"**{version}** or later", updates)
        market = json.loads((PLUGIN.parents[1] / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(market["plugins"][0]["version"], version)


class ContractTest(unittest.TestCase):
    """A trainer gets a service agreement template the plugin fills from what they gave."""

    SKILL = PLUGIN / "skills/workshop-contract/SKILL.md"
    TEMPLATE = PLUGIN / "skills/workshop-contract/references/service-agreement-template.md"
    ELEMENTS = ("Services", "Fees and payment", "Cancellation and rescheduling",
                "Intellectual property", "Confidentiality", "Client responsibilities",
                "Trainer responsibilities", "Use of the client's name", "Liability",
                "Governing law and disputes", "Signatures")

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_the_template_has_the_eleven_elements_in_order(self):
        self.assertTrue(self.TEMPLATE.is_file(), "service-agreement-template.md is missing")
        template = self.TEMPLATE.read_text(encoding="utf-8")
        positions = [template.index(f"\n{number}. {title}\n")
                     for number, title in enumerate(self.ELEMENTS, start=1)]
        self.assertEqual(positions, sorted(positions))
        flat = " ".join(template.split())
        self.assertIn("non-exclusive, non-transferable licence for the Client's internal use only", flat)
        self.assertNotIn("Adaptig\" means", flat)

    def test_the_skill_never_passes_a_draft_off_as_legal_advice(self):
        self.assertTrue(self.SKILL.is_file(), "workshop-contract/SKILL.md is missing")
        skill = self.flat(self.SKILL)
        for rule in ("does not constitute legal advice", "Adaptig is not a party",
                     "Never invent", "Still to fill", "Drafts only",
                     "references/service-agreement-template.md"):
            self.assertIn(rule, skill)
        self.assertTrue(self.SKILL.read_text(encoding="utf-8").startswith('---\nname: "workshop-contract"\n'))

    def test_the_command_and_the_steps_point_to_it(self):
        command = PLUGIN / "commands/contract.md"
        self.assertTrue(command.is_file(), "contract.md is missing")
        self.assertIn("adaptig-trainer:workshop-contract", self.flat(command))
        self.assertIn("`/adaptig-trainer:contract`", self.flat(PLUGIN / "commands/proposal.md"))
        start = (PLUGIN / "commands/start.md").read_text(encoding="utf-8")
        self.assertIn("`/adaptig-trainer:contract`", start)
        readme = (PLUGIN.parents[1] / "README.md").read_text(encoding="utf-8")
        self.assertIn("`/adaptig-trainer:contract`", readme)

    def test_nothing_still_says_contracts_are_not_included(self):
        files = sorted((PLUGIN / "commands").glob("*.md")) + sorted((PLUGIN / "skills").rglob("*.md"))
        for path in files:
            with self.subTest(file=path.name):
                text = self.flat(path)
                self.assertNotIn("Contracts are not part of this version", text)
                self.assertNotIn("contracts are not part of this version", text)


class CallResearchAndRecapTest(unittest.TestCase):
    """Step 2 researches the company before the call and recaps the call after it."""

    COMMAND = PLUGIN / "commands/discovery-call.md"
    CALL = PLUGIN / "skills/warm-outreach/references/discovery-call.md"
    OUTREACH = PLUGIN / "skills/warm-outreach/SKILL.md"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def section(self, heading):
        text = self.CALL.read_text(encoding="utf-8")
        marker = f"\n## {heading}\n"
        self.assertIn(marker, text, f"discovery-call.md has no section {heading!r}")
        return " ".join(text.split(marker, 1)[1].split("\n## ", 1)[0].split())

    def test_the_prospect_brief_is_sourced_public_and_never_guessed(self):
        command = self.flat(self.COMMAND)
        for needed in ("**Before the call: the prospect brief.**", "names the company",
                       "its source and the date", '"not found"', "never guess",
                       "public information only", "public professional role",
                       "cannot search the web", "paste"):
            with self.subTest(command=needed):
                self.assertIn(needed, command)
        brief = self.section("Before the call: the prospect brief")
        for needed in ("What the company does", "Size", "Sector", "AI tools already in use",
                       "Recent news", "Which programme fits", "Questions to ask",
                       "Every fact with its source and date", "Not found is an answer",
                       "Public information only", "public professional role only",
                       "No web search in this app", "paste", "programme-formats.md",
                       "No price"):
            with self.subTest(page=needed):
                self.assertIn(needed, brief)
        self.assertIn("**Prospect brief.**", self.OUTREACH.read_text(encoding="utf-8"))

    def test_the_prospect_brief_feeds_the_call_plan(self):
        command = self.flat(self.COMMAND)
        brief_at = command.index("**Before the call: the prospect brief.**")
        plan_at = command.index("**Before the call: the call plan.**")
        self.assertLess(brief_at, plan_at)
        plan = command[plan_at:].split("**Always say: record it.**", 1)[0]
        self.assertIn("prospect brief", plan)
        self.assertIn("Never invent a fact about the client", plan)


    def test_the_recap_quotes_prices_and_never_changes_them(self):
        command = self.flat(self.COMMAND)
        for needed in ("**After the call: the recap.**", "transcript", "what the client needs",
                       "which programmes came up", "exactly as it was said",
                       "never add, convert, round or correct a price",
                       '"no price was said"', "who does each and by when"):
            with self.subTest(command=needed):
                self.assertIn(needed, command)
        recap = self.section("After the call: the recap")
        for needed in ("What the client needs", "Programmes that came up",
                       "Prices said on the call", "Open questions", "Next steps",
                       "Follow-up email", "Only what the transcript or notes say",
                       "A price is quoted, never touched", "convert a currency",
                       "Never add Adaptig's fee", "check each quoted price against the recording",
                       '"no date agreed"'):
            with self.subTest(page=needed):
                self.assertIn(needed, recap)
        self.assertIn("**Call recap, the default after a call.**", self.OUTREACH.read_text(encoding="utf-8"))

    def test_the_follow_up_email_is_a_draft_in_the_trainers_voice(self):
        command = self.flat(self.COMMAND)
        recap = command.split("**After the call: the recap.**", 1)[1].split(
            "**After the call: the notes card.**", 1)[0]
        self.assertIn("adaptig-trainer:brand-voice", recap)
        self.assertIn("the trainer sends it", recap)
        self.assertIn("never send", recap)
        page = self.section("After the call: the recap")
        for needed in ("The follow-up email is a draft", "`brand-voice`",
                       "The trainer sends it", "never sends"):
            self.assertIn(needed, page)

    def test_the_recap_fills_the_notes_card_the_price_step_reads(self):
        command = self.flat(self.COMMAND)
        self.assertLess(command.index("**After the call: the recap.**"),
                        command.index("**After the call: the notes card.**"))
        card = self.section("The notes card")
        self.assertIn("| Programmes and prices |", card)
        self.assertIn("quoted as said", card)
        self.assertIn("notes card", self.flat(PLUGIN / "commands/price-workshop.md"))

    def test_a_price_from_the_call_is_never_restated_in_another_currency(self):
        page = " ".join((PLUGIN / "skills/warm-outreach/references/discovery-call.md")
                        .read_text(encoding="utf-8").split())
        for needed in ("in the currency it was said in", "convert a currency",
                       "word for word and in the currency it was said in",
                       "never in another currency"):
            with self.subTest(rule=needed):
                self.assertIn(needed, page)
        command = " ".join((PLUGIN / "commands/discovery-call.md").read_text(encoding="utf-8").split())
        self.assertIn("never add, convert, round or correct a price", command)


    def test_the_card_alone_is_honoured_after_the_call_too(self):
        # The closing rule gave all three parts even when the trainer asked for only the
        # card (Codex, round 9 of #10).
        for path in (PLUGIN / "commands/discovery-call.md", PLUGIN / "steps/discovery-call/SKILL.md"):
            with self.subTest(file=path.parent.name + "/" + path.name):
                flat = self.flat(path)
                self.assertIn("After the call, give the recap, the email draft and the notes card in one "
                              "reply, unless the trainer asked for only the card.", flat)

    def test_a_pasted_transcript_has_one_default_route(self):
        rows = [row for row in self.OUTREACH.read_text(encoding="utf-8").splitlines()
                if row.startswith("|") and row.count("|") >= 3]
        asked = {row.split("|")[2].strip(): row.split("|")[1] for row in rows}
        recap = next(write for write in asked if write.startswith("**Call recap"))
        card = next(write for write in asked if write.startswith("**Notes card"))
        self.assertEqual([write for write, says in asked.items() if "transcript" in says], [recap],
                         "a pasted transcript must lead to one row only")
        self.assertIn("the default", recap)
        for part in ("follow-up email draft", "Then the notes card"):
            with self.subTest(recap=part):
                self.assertIn(part, recap)
        self.assertIn("Only when the trainer asks for the card alone", card)
        self.assertIn("only the notes card", asked[card].lower())
        call = self.flat(self.CALL)
        self.assertIn("Give the card alone only when the trainer asks for only the card", call)
        self.assertIn("without another request", call)
        self.assertIn("Give the card alone only when the trainer asks for only the card",
                      self.flat(self.COMMAND))


class PublicPostTest(unittest.TestCase):
    """A survey result reaches a public post or a follow-up under the report's own rules."""

    SKILL = PLUGIN / "skills/linkedin-workshop-post/SKILL.md"
    SHAPES = PLUGIN / "skills/linkedin-workshop-post/references/post-templates.md"
    COMMAND = PLUGIN / "commands/share-workshop.md"
    NEXT = PLUGIN / "skills/warm-outreach/references/next-programme.md"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_the_post_skill_itself_asks_for_the_clients_yes(self):
        skill = self.flat(self.SKILL)
        for needed in ("from the workshop's survey", "only when the trainer says the client agreed",
                       "however the request arrives", "write the post without the result",
                       "Has the client agreed that this result can be public?",
                       "with the number of answers to that question", "never carries their name",
                       "five distinct respondents", "private note"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        shapes = self.flat(self.SHAPES)
        self.assertIn("needs the client's yes", shapes)
        self.assertIn("Trainer pastes survey results and asks for a post", shapes)
        command = self.flat(self.COMMAND)
        for needed in ("only when the trainer says the client agreed", "write the post without it"):
            with self.subTest(command=needed):
                self.assertIn(needed, command)

    def test_the_post_skill_names_nobody_without_their_yes(self):
        self.assertIn("Never name the client or a participant unless the trainer says they agreed",
                      self.flat(self.SKILL))
        self.assertIn("never name the client or participants without the trainer saying they agreed",
                      self.flat(self.COMMAND))

    def test_the_follow_up_uses_survey_results_under_the_reports_rules(self):
        page = self.flat(self.NEXT)
        for needed in ("Survey results in the follow-up", "and in a later proposal",
                       "with its number of answers", "No participant is named or singled out",
                       "five distinct respondents", "never goes to another client"):
            with self.subTest(needed=needed):
                self.assertIn(needed, page)

    def test_survey_quotes_keep_the_quote_rules_whoever_reads_the_message(self):
        # A referral or a sales message outside the client gets the same quote rules as
        # one to the client, and needs the client's yes as well (Codex, round 8 of #10).
        outreach = self.flat(PLUGIN / "skills/warm-outreach/SKILL.md")
        self.assertNotIn("In a message to the client itself, a score has its number of answers", outreach)
        for needed in ("only when the trainer says the client agreed to that use",
                       "Whoever the message goes to, a score has its number of answers",
                       "a role, a team or a shift that points to one person",
                       "five distinct respondents"):
            with self.subTest(needed=needed):
                self.assertIn(needed, outreach)

    def test_every_skill_that_can_reuse_a_clients_results_or_call_keeps_them_with_that_client(self):
        outreach = self.flat(PLUGIN / "skills/warm-outreach/SKILL.md")
        for needed in ("A client's survey results and call stay with that client",
                       "only when the trainer says the client agreed",
                       "never with a participant's name"):
            with self.subTest(outreach=needed):
                self.assertIn(needed, outreach)
        proposal = self.flat(PLUGIN / "skills/workshop-proposal/SKILL.md")
        self.assertIn("This client's own survey results keep the client report's rules", proposal)
        self.assertIn("no participant named", proposal)
        post = self.flat(self.SKILL)
        self.assertIn("What a client said on a discovery call", post)


class OwnCostsTest(unittest.TestCase):
    """Step 3 counts the trainer's own costs without turning them into Adaptig fees."""

    SKILL = PLUGIN / "skills/pricing-explainer/SKILL.md"
    FEES = PLUGIN / "skills/pricing-explainer/references/fees.md"
    COMMAND = PLUGIN / "commands/price-workshop.md"

    def section(self, path, heading):
        text = path.read_text(encoding="utf-8")
        marker = f"\n## {heading}\n"
        self.assertIn(marker, text, f"{path.name} has no section {heading!r}")
        return text.split(marker, 1)[1].split("\n## ", 1)[0]

    def test_the_margin_counts_facilitators_in_person_costs_and_hours(self):
        costs = self.section(self.SKILL, "Your own costs")
        flat = " ".join(costs.split())
        for needed in ("**After your own costs**", "| Co-facilitators |", "what you pay each",
                       "| Travel, venue and materials |", "travel", "venue", "materials",
                       "| Hours |", "preparation", "| **Per hour** |",
                       "**Left after your own costs**"):
            with self.subTest(row=needed):
                self.assertIn(needed, flat)

    def test_materials_count_online_and_the_hours_are_the_trainers_own(self):
        # Digital workbooks for an online session are a cost too, and when two split the
        # delivery the trainer's own hours are their share (Codex, round 23 of #10).
        flat = " ".join(self.section(self.SKILL, "Your own costs").split())
        for needed in ("Materials count in either format", "the trainer's own share",
                       "needs your hours"):
            with self.subTest(skill=needed):
                self.assertIn(needed, flat)
        for path in (self.COMMAND, PLUGIN / "steps/price-workshop/SKILL.md"):
            command = " ".join(path.read_text(encoding="utf-8").split())
            with self.subTest(path=path.parent.name):
                self.assertIn("travel and venue for an in-person session (online only when the trainer names one), materials in either format", command)
                self.assertIn("their share when the delivery is split", command)

    def test_no_rate_is_suggested_and_no_figure_is_added(self):
        costs = self.section(self.SKILL, "Your own costs")
        flat = " ".join(costs.split())
        for needed in ("Every figure in this table comes from the trainer",
                       "Never suggest what a co-facilitator is paid",
                       "not as an example either", "needs your figure",
                       "never in anything a client reads"):
            with self.subTest(rule=needed):
                self.assertIn(needed, flat)
        # The section carries no money figure of its own: the only figures a trainer
        # sees there are the ones they typed.
        self.assertNotRegex(costs, r"(?:\$|USD|EUR|€|£)\s?\d")

    def test_the_fee_is_used_as_the_fee_page_gives_it_and_no_further(self):
        costs = " ".join(self.section(self.SKILL, "Your own costs").split())
        for needed in ("has no line for a second facilitator", "online or in person",
                       "the fee on the page is used as it stands",
                       "the agreement is right", "Ask Adaptig"):
            with self.subTest(skill=needed):
                self.assertIn(needed, costs)
        fees = " ".join(self.section(self.FEES, "What the fee table covers, and what it does not").split())
        for needed in ("by the seat", "by the session", "has no line for the number of facilitators",
                       "online or in person", "is used as it stands", "ask Adaptig"):
            with self.subTest(fees=needed):
                self.assertIn(needed, fees)
        self.assertNotRegex(fees, r"\d")
        # Nothing claims any more that the length of a session leaves the fee unchanged.
        for path in (self.SKILL, self.FEES, self.COMMAND, PLUGIN / "steps/price-workshop/SKILL.md"):
            flat = " ".join(path.read_text(encoding="utf-8").split())
            for gone in ("longer or shorter session", "or with the length of the session",
                         "What does not change Adaptig's fee", "from seats or sessions alone",
                         "these do not change Adaptig's fee"):
                with self.subTest(path=path.parent.name + "/" + path.name, gone=gone):
                    self.assertNotIn(gone, flat)

    def test_a_shift_or_shape_session_of_another_length_has_no_fee_on_the_page(self):
        # The fee page gives a fee for a two-hour Shift session and a one-hour Shape
        # session and for nothing else: any other length stays open, and is never pro-rated.
        for path in (self.SKILL, self.FEES, self.COMMAND, PLUGIN / "steps/price-workshop/SKILL.md"):
            flat = " ".join(path.read_text(encoding="utf-8").split())
            for needed in ("two-hour Shift session", "one-hour Shape session", "any other length",
                           "the fee is not known", "confirmed to"):
                with self.subTest(path=path.parent.name + "/" + path.name, rule=needed):
                    self.assertIn(needed, flat)
            with self.subTest(path=path.parent.name + "/" + path.name):
                self.assertRegex(flat, r"[Nn]ever pro-rate")
                self.assertRegex(flat, r"[“\"]ask Adaptig[”\"]|[Aa]sk Adaptig")
        skill = " ".join(self.SKILL.read_text(encoding="utf-8").split())
        for needed in ('write "ask Adaptig" in the fee row and in every row that depends on it',
                       "A two-hour Shift session costs USD 750 and a one-hour Shape session costs USD 375",
                       "Ask for the count and the length of a session"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        # No figure was added to make the point: the skill and the command name only fees
        # that are on the fee page.
        import re
        on_page = {figure.replace("$", "").replace("USD ", "").replace(",", "")
                   for figure in re.findall(r"(?:\$|USD )\d+(?:,\d{3})*", self.FEES.read_text(encoding="utf-8"))}
        for path in (self.SKILL, self.COMMAND):
            named = {figure.replace("$", "").replace("USD ", "").replace(",", "")
                     for figure in re.findall(r"(?:\$|USD )\d+(?:,\d{3})*", path.read_text(encoding="utf-8"))}
            with self.subTest(path=path.name):
                self.assertLessEqual(named, on_page)

    def test_the_fee_page_keeps_exactly_the_figures_it_had(self):
        # No price, fee or figure may be added to the public fee page by this change.
        import re
        figures = sorted(set(re.findall(r"(?:[$€]|USD )\d+(?:,\d{3})*",
                                        self.FEES.read_text(encoding="utf-8"))))
        self.assertEqual(figures, ["$1,120", "$1,300", "$1,500", "$10", "$10,000", "$100",
                                   "$150", "$180", "$20", "$30", "$30,000", "$375", "$4,500",
                                   "$40", "$5,000", "$50", "$60", "$699", "$750", "$999",
                                   "USD 0", "USD 60", "€125", "€849"])

    def test_the_command_asks_for_them_and_keeps_the_price_rules(self):
        command = " ".join(self.COMMAND.read_text(encoding="utf-8").split())
        for needed in ("co-facilitators", "travel and venue for an in-person session (online only when the trainer names one), materials in either format",
                       "hours of delivery (their share when the delivery is split) and preparation", "never suggest one",
                       "the fee is used as it stands", "The price is the trainer's own",
                       "never goes into anything a client reads"):
            with self.subTest(command=needed):
                self.assertIn(needed, command)

    def test_a_cost_in_another_currency_gets_the_trainers_own_rate(self):
        command = " ".join((PLUGIN / "commands/price-workshop.md").read_text(encoding="utf-8").split())
        self.assertNotIn("Ask for an exchange rate only when converting USD fees", command)
        for needed in ("a cost of their own is in another currency than the price",
                       "The rate is always the trainer's", "never look one up or suggest one"):
            with self.subTest(command=needed):
                self.assertIn(needed, command)
        skill = " ".join((PLUGIN / "skills/pricing-explainer/SKILL.md").read_text(encoding="utf-8").split())
        for needed in ("A cost in another currency than the price needs the rate from the trainer",
                       "never look one up or suggest one", "needs your rate"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)


class ClientDeckTest(unittest.TestCase):
    """A trainer gets a short client deck in the brand, as a checked PDF with one page a slide."""

    SKILL = PLUGIN / "skills/client-presentation/SKILL.md"
    SPINE = PLUGIN / "skills/client-presentation/references/deck-spine.md"
    TEMPLATE = PLUGIN / "skills/client-presentation/assets/deck.html"
    COMMAND = PLUGIN / "commands/client-deck.md"
    BRAND = PLUGIN / "skills/explainer-one-pager/adaptig-brand"
    PDF = (b"%PDF-1.4\n1 0 obj << /Type /Pages /Count {n} >> endobj\n"
           b"2 0 obj\n<</Title {title}\n/Creator (A browser \\(headless\\))>>\nendobj\n"
           b"trailer\n<</Root 1 0 R\n/Info 2 0 R>>\n%%EOF\n")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "out"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def pdf(self, pages, title="(Checked text)"):
        """What the browser hands back: `pages` pages and, in its information, a title."""
        if title is None:
            return self.PDF.replace(b"{n}", str(pages).encode()).replace(b"/Title {title}\n", b"")
        return self.PDF.replace(b"{n}", str(pages).encode()).replace(b"{title}", title.encode("latin-1"))

    def deck(self, slides, **words):
        """A filled copy of the template, cut down or padded to `slides` slides."""
        import re
        text = re.sub(r"<!--.*?-->", "", self.TEMPLATE.read_text(encoding="utf-8"), flags=re.DOTALL)
        row = "<tr><td>09:00</td><td>Checked text</td><td>Checked text</td></tr>"
        text = re.sub(r"\{\{(\w+)\}\}", lambda slot: words.get(
            slot[1], row if slot[1].endswith("_ROWS") else "Checked text"), text)
        head, *sections = re.split(r"(?=<section\b)", text)
        tail = sections[-1].split("</section>", 1)[1]
        sections[-1] = sections[-1].split("</section>", 1)[0] + "</section>"
        sections = (sections * 4)[:slides]
        page = self.root / "deck.html"
        page.write_text(head + "\n".join(sections) + tail, encoding="utf-8")
        return page

    def publish(self, page, pages=None, browsers=("browser",), topic="Example client", title="own"):
        """Run the publisher on a deck, with the browser replaced by a PDF of `pages` pages.

        `title` is the title in that PDF as the PDF writes it: the deck's own when the
        slide check passed (the default), the check's words when it did not, None for no
        title at all.
        """
        if title == "own":
            title = "<FEFF" + PUB["own_title"](page).encode("utf-16-be").hex().upper() + ">"

        def render(found, html, pdf, deadline, **options):
            pdf.write_bytes(self.pdf(pages, title))
            return found[0]
        argv = ["publish.py", "--deck", "--topic", topic, "--out", str(self.out), str(page)]
        with patch.dict(PUB, {"find_browsers": lambda: list(browsers), "render_any": render}), \
                patch.object(sys, "argv", argv), \
                patch.object(sys, "stdout", new_callable=io.StringIO) as report:
            return PUB["main"](), report.getvalue()

    def run_main(self, page, render, *flags, topic="Example client"):
        """Run the publisher on `page` with `render` in place of every browser."""
        argv = ["publish.py", *flags, "--topic", topic, "--out", str(self.out), str(page)]
        with patch.dict(PUB, {"find_browsers": lambda: ["browser"], "render_any": render}), \
                patch.object(sys, "argv", argv), \
                patch.object(sys, "stdout", new_callable=io.StringIO) as report:
            return PUB["main"](), report.getvalue()

    def refused_before_any_browser(self, text, *named):
        def render(*args, **options):
            raise AssertionError("a browser was started for a file that differs from the template")
        page = self.root / "changed.html"
        page.write_text(text, encoding="utf-8")
        code, report = self.run_main(page, render, "--deck")
        self.assertEqual(code, 3, report)
        self.assertIn("REJECTED", report)
        self.assertIn("differs from the shipped template", report)
        for name in named:
            self.assertIn(name, report)
        self.assertFalse(self.out.exists(), "a refused deck reached the folder")
        return report

    def test_the_general_format_rule_keeps_what_the_notes_agreed(self):
        # The general rule sent a notes-only deck to the standard four hours when the
        # notes agreed two (Codex, round 17 of #10).
        skill = self.flat(self.SKILL)
        self.assertIn("**Lengths and group sizes** come from the proposal, or before there is one, "
                      "from what the call notes or the transcript record as agreed", skill)
        self.assertIn("only the ones they do not give come from `programme-formats.md`", skill)

    def test_a_deck_from_an_unpriced_proposal_goes_back_to_pricing(self):
        # A scope draft has no fee, so the contract cannot be filled in; the deck sends the
        # trainer to step 3 and a priced proposal first (Codex, round 16 of #10).
        self.assertIn("For a deck made from an unpriced scope draft, end with: \"Before the service "
                      "agreement, step 3, price it: `/adaptig-trainer:price-workshop`, then step 4 "
                      "again for the priced proposal: `/adaptig-trainer:proposal`\"", self.flat(self.COMMAND))
        step = self.flat(PLUGIN / "steps/client-deck/SKILL.md")
        for needed in ("For a deck made from an unpriced scope draft, end with: \"Before the service "
                       "agreement, step 3, price it:", "then step 4 again for the priced proposal:",
                       "For a deck made from a priced proposal, end with"):
            with self.subTest(step=needed):
                self.assertIn(needed, step)
        for path in (PLUGIN / "commands/start.md", PLUGIN / "steps/start/SKILL.md"):
            with self.subTest(path=path.parent.name):
                # Once the fee is set, the priced proposal is next (Codex, round 20 of #10).
                self.assertIn("agreed to an unpriced scope draft is at step 3 while the fee is open, "
                              "and at step 4 for the priced proposal once it is set", self.flat(path))

    def test_a_deck_from_the_call_notes_keeps_what_was_agreed(self):
        # An agreed two-hour Spark stays two hours on the slides; the standard format is
        # only for what the notes do not record (programme-formats.md; Codex, round 13 of #10).
        skill = self.flat(PLUGIN / "skills/client-presentation/SKILL.md")
        self.assertNotIn("It describes the workshop in the standard format from", skill)
        for needed in ("the format, length and group size the notes or the transcript record as agreed",
                       "only where they record none, the standard format from"):
            with self.subTest(needed=needed):
                self.assertIn(needed, skill)
        spine = self.flat(PLUGIN / "skills/client-presentation/references/deck-spine.md")
        self.assertNotIn("Slide 4 shows how the standard programme runs", spine)
        self.assertIn("the format, length and group size the call notes record as agreed", spine)

    def test_the_notes_card_keeps_the_agreed_format_apart_from_what_was_discussed(self):
        # Step 3 needs the session length and the deck needs the agreed format; a card
        # pasted alone must carry both (Codex, round 15 of #10).
        card = self.flat(PLUGIN / "skills/warm-outreach/references/discovery-call.md")
        self.assertIn("| Agreed format |", card)
        self.assertIn("kept apart from options that were only discussed", card)
        self.assertIn("the price (how many people, which programme, how many sessions and how long)", card)

    def test_a_first_meeting_deck_leads_back_to_the_call_not_to_the_contract(self):
        # A deck from the prospect brief alone has no agreed scope or price yet, so its
        # next step is the call recap, the price and the proposal (Codex, round 9 of #10).
        command = self.flat(self.COMMAND)
        first = ('For a deck made from the prospect brief alone, before a first meeting, end with: '
                 '"After the meeting, paste your notes or the transcript into step 2 for the recap '
                 'and the notes card: `/adaptig-trainer:discovery-call`, then step 3, price it: '
                 '`/adaptig-trainer:price-workshop`, and step 4, the proposal: `/adaptig-trainer:proposal`".')
        after = ('For a deck made from a priced proposal, end with: "Once they say yes: the service '
                 'agreement, `/adaptig-trainer:contract`')
        notes = ('For a deck made from the call notes before there is a proposal, end with: '
                 '"Next, step 3, price it: `/adaptig-trainer:price-workshop`, then step 4, the '
                 'proposal: `/adaptig-trainer:proposal`".')
        self.assertIn(notes, command)
        self.assertIn(first, command)
        self.assertIn(after, command)
        self.assertEqual(command.count("/adaptig-trainer:contract"), 1)
        step = self.flat(PLUGIN / "steps/client-deck/SKILL.md")
        self.assertIn("For a deck made from the prospect brief alone, before a first meeting", step)

    def test_a_deck_saved_with_a_byte_order_mark_is_the_same_deck(self):
        # Windows PowerShell 5.1 writes UTF-8 with a byte-order mark (Codex, round 20 of #10).
        def printed(found, html, pdf, deadline, **options):
            pdf.write_bytes(self.pdf(6, "(Checked text)"))
            return found[0]
        page = self.deck(6)
        page.write_text("\ufeff" + page.read_text(encoding="utf-8"), encoding="utf-8")
        code, report = self.run_main(page, printed, "--deck")
        self.assertNotIn("not one <html>", report)
        self.assertNotIn("differs from the shipped template", report)

    def test_an_emptied_slide_is_refused_before_any_browser(self):
        # A slide whose content was cleared still prints as a page: the footer and the
        # shape are not content (Codex, round 8 of #10).
        def never(*args, **options):
            raise AssertionError("a browser was started for a deck with an empty slide")
        text = self.deck(6).read_text(encoding="utf-8")
        start = text.index('<section class="slide">')
        emptied = text[:start] + '<section class="slide">\n  ' + text[text.index('<p class="foot">', start):]
        page = self.root / "emptied.html"
        page.write_text(emptied, encoding="utf-8")
        code, report = self.run_main(page, never, "--deck")
        self.assertEqual(code, 3, report)
        self.assertIn("slide 2 is empty", report)
        self.assertFalse(self.out.exists(), "a refused deck reached the folder")
        # An image with its source cleared paints nothing either (Codex, round 19 of #10).
        for img in ('<img alt="">', '<img src="" alt="Team photo">', '<img src="  " alt="">'):
            with self.subTest(img=img):
                page.write_text(text[:start] + f'<section class="slide">\n  {img}\n  '
                                + text[text.index('<p class="foot">', start):], encoding="utf-8")
                code, report = self.run_main(page, never, "--deck")
                self.assertEqual(code, 3, report)
                self.assertIn("slide 2 is empty", report)

    def test_a_link_on_a_slide_is_a_web_or_mail_address(self):
        text = self.deck(6).read_text(encoding="utf-8")
        for href in ("javascript:alert(1)", "java&#10;script:alert(1)",
                     # Round 29: what a browser reads as a path on the computer, or as nothing.
                     "https ://example.invalid", "https://", "https:// example.invalid",
                     "mailto:"):
            with self.subTest(href=href):
                changed = text.replace("</section>", f'<p><a href="{href}">More</a></p></section>', 1)
                self.assertNotEqual(changed, text)
                self.refused_before_any_browser(changed, "a link that is not a web or mail address")

    def test_a_link_as_the_browser_reads_it_passes(self):
        for href in ("https://example.com/a b", " https://example.com ", "ht&#9;tps://example.com",
                     "HTTPS://Example.com/Path", "mailto:someone@example.com", "http://example.com:8080/x"):
            with self.subTest(href=href):
                self.assertTrue(PUB["_plain_link"](__import__("html").unescape(href)))

    def test_the_browsers_copy_is_refused_from_its_first_byte(self):
        # A comment that mentions the end of the body, after it and inside it, moves nothing:
        # the publisher writes the copy from what it parsed, with the refusing title in it.
        page = self.deck(5, TITLE="A title of its own")
        text = page.read_text(encoding="utf-8").replace(
            "</body>", "<!-- the page ends with </body>, as every page does -->\n</body>")
        page.write_text(text + "\n<!-- nothing comes after </body> and </html> -->\n", encoding="utf-8")
        seen = {}

        def render(found, html, pdf, deadline, **options):
            seen["html"] = Path(html).read_text(encoding="utf-8")
            pdf.write_bytes(self.pdf(5, "(A title of its own)"))
            return found[0]
        code, report = self.run_main(page, render, "--deck")
        self.assertEqual(code, 0, report)
        copy, guard = seen["html"], PUB["deck_guard"]("A title of its own")
        refusing = f"<title>{PUB['SLIDE_CHECK']} {PUB['SLIDE_CHECK_NOT_RUN']}</title>"
        self.assertEqual(copy.count("<title>"), 1)
        self.assertIn(refusing, copy)
        self.assertLess(copy.index(refusing), copy.index("<body"))
        self.assertNotIn("<!--", copy)
        # The check is the last thing in the copy, after everything the page wrote.
        self.assertTrue(copy.endswith(guard))
        self.assertEqual(copy.index(guard), copy.rindex("</html>") + len("</html>"))
        self.assertNotIn("A title of its own", copy[:copy.index(guard)])
        # The script holds the deck's title and gives it back only when nothing was found.
        # It never sets the refusing title itself: that is in the file before it runs.
        self.assertIn('OWN = "A title of its own"', guard)
        self.assertIn('document.title = bad.length ? TOKEN + " " + bad.join(" ") : OWN;', guard)
        self.assertEqual(guard.count("document.title ="), 1)
        self.assertNotIn(PUB["SLIDE_CHECK_NOT_RUN"], guard)
        # A title cannot end the script early or carry markup into it.
        hostile = PUB["deck_guard"]('</script><script>document.title = "x"</script> & “quoted”')
        self.assertEqual(hostile.count("</script>"), 1)
        self.assertEqual(hostile.count("<script"), 1)
        # Without the passing title the same deck is saved nowhere.
        def unchecked(found, html, pdf, deadline, **options):
            pdf.write_bytes(self.pdf(5, f"({PUB['SLIDE_CHECK']} {PUB['SLIDE_CHECK_NOT_RUN']})"))
            return found[0]
        code, report = self.run_main(page, unchecked, "--deck")
        self.assertEqual(code, 3, report)
        self.assertEqual(len(list(self.out.glob("*.pdf"))), 1)

    def test_a_browser_that_did_not_run_the_check_hands_over_to_the_next(self):
        # A browser that prints but does not run the slide check has not judged the deck;
        # the next one is asked. An explicit verdict is final (Codex, round 15 of #10).
        page = self.deck(6)
        not_run = f"({PUB['SLIDE_CHECK']} {PUB['SLIDE_CHECK_NOT_RUN']})"
        full = f"({PUB['SLIDE_CHECK']} Slide 2 holds too much: it is taller than one page.)"
        argv = ["publish.py", "--deck", "--topic", "Example client", "--out", str(self.out), str(page)]
        for titles, code, tried in (({"first": not_run, "second": "(Checked text)"}, 0, ["first", "second"]),
                                    ({"first": full, "second": "(Checked text)"}, 3, ["first"]),
                                    ({"first": not_run, "second": not_run}, 3, ["first", "second"])):
            asked = []

            def render(browser, html, pdf, deadline, settle=False):
                asked.append(browser)
                pdf.write_bytes(self.pdf(6, titles[browser]))
            with self.subTest(first=titles["first"][:30], second=titles["second"][:30]), \
                    patch.dict(PUB, {"find_browsers": lambda: ["first", "second"], "render": render}), \
                    patch.object(sys, "argv", argv), \
                    patch.object(sys, "stdout", new_callable=io.StringIO) as report:
                self.assertEqual(PUB["main"](), code, report.getvalue())
                self.assertEqual(asked, tried)

    def test_a_deck_carries_the_templates_own_styles_and_nothing_else(self):
        text = self.deck(6).read_text(encoding="utf-8")
        clip = "@media print { .slide:nth-of-type(5) > * { clip-path: inset(50%); } }"
        for changed, named in (
                (text.replace("</head>", f"<style>{clip}</style></head>"), "a style element the template does not have"),
                (text.replace("</style>", clip + "</style>", 1), "the template's style block was changed"),
                (text.replace("</head>", '<link rel="stylesheet" href="own.css"></head>'), "own.css"),
                (text.replace("</section>", "<style>.foot { display: none; }</style></section>", 1), "<style>"),
                (text.replace("<body>", '<body><link rel="stylesheet" href="own.css">'), "<link>"),
                (text.replace('<ul class="points">', '<ul class="points" style="clip-path: inset(50%)">', 1),
                 "a style attribute the template does not have there: <ul style="),
                (text.replace("opacity:.7;", "opacity:0;"), "<img style="),
                (text.replace('<p class="eyebrow">', '<p class="eyebrow" style="width:24%">', 1), "<p style="),
                (text.replace('<ul class="points">', '<ul class="points" hidden>', 1), "<ul hidden>"),
                (text.replace('alt="">', 'alt="" width="0" height="0">', 1), "<img width>"),
                (text.replace("<body>", '<body class="dark">'), "<body class>"),
                (text.replace("</head>", '<base href="https://example.com/"></head>'), "<base"),
                (text.replace("</head>", '<meta http-equiv="refresh" content="0;url=other.html"></head>'), "<meta"),
                (text.replace("</ul>", "</ul><details><summary>More</summary>Kept back</details>", 1), "<details>"),
                (text.replace("</ul>", "</ul><template><p>Kept back</p></template>", 1), "<template>"),
                (text.replace('<div class="art">', '<div class="art">Venue to follow', 1), 'class="art"'),
                (text.replace("</li>", "", 1), "<li> is not closed"),
                (text.replace("<html", "<?xml version='1.0'?><html", 1), "<?")):
            with self.subTest(named=named):
                self.assertNotEqual(changed, text)
                report = self.refused_before_any_browser(changed, named)
                for route in ("explainer-one-pager", "own file"):
                    self.assertIn(route, report)
        # What a filled deck ordinarily holds passes: rows, inline tags, a link, a slide less,
        # Windows line ends, and the template's own style attributes where it has them.
        rows = ('<tr><td>09:00<br>15:00</td><td><strong>Start</strong> and <em>hello</em></td>'
                '<td><a href="https://example.com/agenda">The agenda</a></td></tr>')
        for kept in (text, text.replace("\n", "\r\n"), text.replace("Checked text\n    </tbody>", rows + "</tbody>"),
                     self.deck(5).read_text(encoding="utf-8"),
                     text.replace("<li>Checked text</li>", "<li>Checked <span class=\"accent\">text</span></li>", 1)):
            page = self.root / "kept.html"
            page.write_bytes(kept.encode("utf-8"))  # as written: the Windows line ends stay
            code, report = self.publish(page, pages=PUB["slide_count"](page))
            self.assertEqual(code, 0, report)
        skill, spine = self.flat(self.SKILL), self.flat(self.SPINE)
        for needed in ("do not restyle", "compares the file with the shipped template",
                       "their own file", "`explainer-one-pager`", "Close every element"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        self.assertIn("do not restyle", spine)
        self.assertIn("leave the style block and the links as they are", self.flat(self.TEMPLATE))

    def test_without_the_shipped_template_no_deck_is_checked_or_saved(self):
        page = self.deck(4)
        with patch.dict(PUB, {"SKILLS_DIR": self.root / "nowhere"}):
            with self.assertRaisesRegex(ValueError, "missing its deck template"):
                self.publish(page, pages=4)
        self.assertFalse(self.out.exists())

    def test_the_file_handed_over_without_a_browser_is_the_checked_page(self):
        page = self.deck(4, TITLE="A title of its own")
        page.write_text(page.read_text(encoding="utf-8") + "<!-- a note for the trainer -->", encoding="utf-8")
        code, report = self.publish(page, browsers=())
        self.assertEqual(code, 2, report)
        handed = next(self.out.glob("*.html")).read_text(encoding="utf-8")
        self.assertIn("<title>A title of its own</title>", handed)
        for absent in (PUB["SLIDE_CHECK"], "<script", "<!--", "../adaptig-brand/"):
            with self.subTest(absent=absent):
                self.assertNotIn(absent, handed)
        self.assertEqual(handed.count('<section class="slide'), 4)

    def test_the_template_uses_the_bundled_brand_kit_and_carries_no_second_copy(self):
        import re
        self.assertTrue(self.TEMPLATE.is_file(), "the deck template is missing")
        template = self.TEMPLATE.read_text(encoding="utf-8")
        references = re.findall(r"""(?:href=|src=|url\()["']\.\./adaptig-brand/([^"']+)["']""", template)
        for needed in ("fonts/fonts.css", "tokens.css", "logo/adaptig-wordmark.png"):
            self.assertIn(needed, references)
        self.assertTrue(any(ref.startswith("shapes/") for ref in references))
        for reference in references:
            with self.subTest(asset=reference):
                self.assertTrue((self.BRAND / reference).is_file())
        kit = {".woff2", ".woff", ".ttf", ".otf", ".png", ".jpg", ".svg"}
        own = [path.name for path in self.SKILL.parent.rglob("*") if path.suffix.lower() in kit]
        self.assertEqual(own, [], "the deck must use the bundled kit, not a second copy")
        palette = {"#f9f5ea", "#212124", "#fa5929", "#0a66db", "#30966b", "#abc9f5"}
        screen_only = {"#d9d4c7"}  # the surround of the one-pager, never printed
        self.assertLessEqual(set(re.findall(r"#[0-9a-f]{6}\b", template.lower())),
                             palette | screen_only)
        self.assertIn("size: 1280px 720px", template)
        self.assertEqual(PUB["slide_count"](self.TEMPLATE), 6)

    def test_a_filled_template_passes_the_publishers_checks(self):
        page = self.deck(6)
        self.assertEqual(PUB["page_problems"](page), [])
        self.assertEqual(PUB["slide_count"](page), 6)
        packed = PUB["inline_pack"](page)
        self.assertIn("data:font/woff2;base64,", packed)
        self.assertIn("data:image/png;base64,", packed)
        self.assertNotIn("../adaptig-brand/", packed)
        self.assertIn("{{CLIENT}}", PUB["page_problems"](self.TEMPLATE))

    def test_a_deck_is_saved_only_with_one_page_for_each_slide(self):
        page = self.deck(5)
        code, report = self.publish(page, pages=5)
        self.assertEqual(code, 0, report)
        (saved,) = self.out.glob("Example-client-Deck-*.pdf")
        self.assertIn(f"SAVED {saved}", report)
        self.assertIn("5 slides", report)
        code, report = self.publish(page, pages=6)
        self.assertEqual(code, 3, report)
        self.assertIn("REJECTED", report)
        self.assertIn("6pp for 5 slides", report)
        self.assertEqual(len(list(self.out.glob("*.pdf"))), 1, "a rejected deck reached the folder")

    def test_a_deck_outside_three_to_eight_slides_is_rejected_before_rendering(self):
        for slides in (2, 9):
            with self.subTest(slides=slides):
                result = subprocess.run(
                    [sys.executable, str(PUBLISHER), "--deck", "--topic", "Example client",
                     "--out", str(self.out), str(self.deck(slides))],
                    capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
                self.assertIn("REJECTED", result.stdout)
                self.assertIn("3 to 8 slides", result.stdout)
                self.assertFalse(self.out.exists())

    def test_a_deck_with_a_slot_left_in_it_reaches_nobody(self):
        page = self.deck(4)
        page.write_text(page.read_text(encoding="utf-8").replace("Checked text", "{{NEXT_STEP}}", 1),
                        encoding="utf-8")
        code, report = self.publish(page, pages=4)
        self.assertEqual(code, 3)
        self.assertIn("{{NEXT_STEP}}", report)
        self.assertFalse(self.out.exists())

    def test_without_a_browser_the_deck_is_handed_over_as_html(self):
        code, report = self.publish(self.deck(4), browsers=())
        self.assertEqual(code, 2)
        self.assertIn("FALLBACK", report)
        self.assertIn("MESSAGE The PDF could not be made", report)
        self.assertIn("Background graphics", report)
        self.assertEqual(list(self.out.glob("*.pdf")), [])
        html = next(self.out.glob("Example-client-Deck-*.html")).read_text(encoding="utf-8")
        self.assertIn("data:font/woff2;base64,", html)

    def test_deck_is_its_own_shape(self):
        for extra in (["--png"], ["--force"], ["--labels", "sheet,card"]):
            with self.subTest(flags=extra):
                result = subprocess.run(
                    [sys.executable, str(PUBLISHER), "--deck", *extra, "--topic", "Example",
                     "--out", str(self.out), str(self.deck(4)), str(self.deck(4))],
                    capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertFalse(self.out.exists())

    def test_the_skill_keeps_the_price_and_fact_rules(self):
        self.assertTrue(self.SKILL.is_file(), "client-presentation/SKILL.md is missing")
        self.assertTrue(self.SKILL.read_text(encoding="utf-8").startswith(
            '---\nname: "client-presentation"\n'))
        skill = self.flat(self.SKILL)
        for rule in ("notes card", "proposal", "assets/deck.html", "references/deck-spine.md",
                     "../explainer-one-pager/tools/publish.py", "--deck",
                     "Slide text first", "PowerPoint", "No Adaptig fee",
                     "only the price in the proposal", "Never invent",
                     "`explainer-one-pager`", "Drafts and files only",
                     "programme-formats.md", "trainer-details.md", "languages.md",
                     "`brand-voice`", "`branding-guidelines`"):
            with self.subTest(rule=rule):
                self.assertIn(rule, skill)
        spine = self.flat(self.SPINE)
        for slide in ("What we heard", "What your people will be able to do",
                      "How the workshop runs", "Where this leads", "Next step"):
            with self.subTest(slide=slide):
                self.assertIn(slide, spine)

    def test_the_command_and_the_steps_point_to_it(self):
        self.assertTrue(self.COMMAND.is_file(), "client-deck.md is missing")
        command = self.flat(self.COMMAND)
        for needed in ("adaptig-trainer:client-presentation", "notes card", "proposal",
                       "adaptig-trainer:explainer-one-pager",
                       "never an Adaptig fee", "`/adaptig-trainer:contract`"):
            with self.subTest(command=needed):
                self.assertIn(needed, command)
        self.assertIn("`/adaptig-trainer:client-deck`", self.flat(PLUGIN / "commands/proposal.md"))
        self.assertIn("`/adaptig-trainer:client-deck`",
                      (PLUGIN / "commands/start.md").read_text(encoding="utf-8"))
        self.assertIn("`/adaptig-trainer:client-deck`",
                      (PLUGIN.parents[1] / "README.md").read_text(encoding="utf-8"))
        build = runpy.run_path(str(PLUGIN.parents[1] / "tools/build_m365.py"))
        self.assertEqual(build["FOLD"].get("client-deck"), "client-presentation")

    def test_nothing_in_the_template_is_held_on_one_line_or_wider_than_the_slide(self):
        import re
        template = re.sub(r"<!--.*?-->|/\*.*?\*/", "", self.TEMPLATE.read_text(encoding="utf-8"),
                          flags=re.DOTALL)
        self.assertNotIn("nowrap", template, "a cell that cannot wrap pushes the table past the slide")
        self.assertIn("overflow-wrap: anywhere", template)
        rows = re.search(r"\.rows\s*\{([^}]*)\}", template).group(1)
        self.assertIn("table-layout: fixed", rows)
        self.assertIn("width: 100%", rows)
        self.assertIn("two time zones", self.flat(self.SPINE))

    def test_the_deck_is_printed_with_a_width_check_that_fails_closed(self):
        page = self.deck(4)
        seen = {}

        def render(found, html, pdf, deadline, **options):
            seen["html"] = Path(html).read_text(encoding="utf-8")
            seen["options"] = options
            pdf.write_bytes(self.pdf(4, "(Checked text)"))
            return found[0]
        argv = ["publish.py", "--deck", "--topic", "Example client", "--out", str(self.out), str(page)]
        with patch.dict(PUB, {"find_browsers": lambda: ["browser"], "render_any": render}), \
                patch.object(sys, "argv", argv), \
                patch.object(sys, "stdout", new_callable=io.StringIO):
            self.assertEqual(PUB["main"](), 0)
        guard = PUB["deck_guard"](PUB["own_title"](page))
        self.assertTrue(seen["html"].endswith(guard))
        # A deck settles before the print, and a browser that gives no verdict hands over.
        self.assertEqual(set(seen["options"]), {"settle", "unread"})
        self.assertIs(seen["options"]["settle"], True)
        # Until the check has run under print and found nothing, the copy's title refuses
        # it: the publisher writes that title into the copy, and no script has to run for it.
        self.assertIn(f'TOKEN = "{PUB["SLIDE_CHECK"]}"', guard)
        self.assertIn(f'<title>{PUB["SLIDE_CHECK"]} {PUB["SLIDE_CHECK_NOT_RUN"]}</title>', seen["html"])
        for measured in ("getBoundingClientRect", "scrollWidth", "section.slide", ".art"):
            with self.subTest(measured=measured):
                self.assertIn(measured, guard)
        # The file a trainer is handed when no browser works carries no check and no script.
        handed = PUB["render_copy"](PUB["Page"].read(page), page)
        self.assertNotIn(PUB["SLIDE_CHECK"], handed)
        self.assertNotIn("<script", handed)

    def test_a_one_pager_is_printed_as_before_without_the_width_check(self):
        page = self.root / "sheet.html"
        page.write_text("<!doctype html><html lang='en'><body><p>Checked text</p></body></html>",
                        encoding="utf-8")
        seen = {}

        def render(found, html, pdf, deadline, **options):
            seen["html"] = Path(html).read_text(encoding="utf-8")
            seen["options"] = options
            pdf.write_bytes(self.PDF.replace(b"{n}", b"1"))
            return found[0]
        argv = ["publish.py", "--topic", "Example", "--labels", "sheet", "--out", str(self.out), str(page)]
        with patch.dict(PUB, {"find_browsers": lambda: ["browser"], "render_any": render}), \
                patch.object(sys, "argv", argv), \
                patch.object(sys, "stdout", new_callable=io.StringIO):
            self.assertEqual(PUB["main"](), 0)
        self.assertNotIn(PUB["SLIDE_CHECK"], seen["html"])
        self.assertNotIn("<script", seen["html"])
        self.assertEqual(seen["options"], {})

    def test_a_refused_deck_says_it_may_be_too_wide(self):
        code, report = self.publish(self.deck(5), pages=6)
        self.assertEqual(code, 3, report)
        self.assertIn("wider than the slide", report)
        self.assertIn("taller than one page", report)

    def test_where_this_leads_lists_only_programmes_outside_the_proposal(self):
        step = PLUGIN / "steps/client-deck/SKILL.md"
        programme = PLUGIN / "skills/warm-outreach/references/next-programme.md"
        for path in (self.COMMAND, self.SKILL, self.SPINE, self.TEMPLATE, programme, step):
            flat = self.flat(path)
            for needed in ("not in this proposal", "not already bought", "not declined", "nothing is left"):
                with self.subTest(path=path.parent.name + "/" + path.name, rule=needed):
                    self.assertIn(needed, flat)
        for path in (self.COMMAND, step):
            flat = self.flat(path)
            with self.subTest(path=path.parent.name + "/" + path.name):
                self.assertNotIn("where this leads: Shift for a small group of champions and Shape for "
                                 "the leadership team, marked", flat)
                self.assertIn("A proposal for Shift never shows Shift as what comes next", flat)
        # The same holds wherever a next programme is offered: the proposal itself, the
        # private note under the client report, and the follow-up after the workshop.
        for path in (PLUGIN / "skills/workshop-proposal/SKILL.md",
                     PLUGIN / "skills/workshop-proposal/references/proposal-spine.md"):
            with self.subTest(path=path.name):
                self.assertIn("programme this proposal offers", self.flat(path))
        for path in (PLUGIN / "skills/survey-report/SKILL.md", PLUGIN / "skills/warm-outreach/SKILL.md",
                     PLUGIN / "commands/share-workshop.md", PLUGIN / "steps/share-workshop/SKILL.md", programme):
            with self.subTest(path=path.parent.name + "/" + path.name):
                self.assertIn("in a proposal they already have", self.flat(path))

    def test_a_prospect_brief_is_enough_for_a_first_meeting_deck(self):
        command = self.flat(self.COMMAND)
        self.assertNotIn("Ask once for the notes or the proposal only when you have neither", command)
        for needed in ("prospect brief", "only when you have none of the three",
                       "only facts that have a source"):
            with self.subTest(command=needed):
                self.assertIn(needed, command)
        skill = self.flat(self.SKILL)
        self.assertNotIn("With neither notes nor a proposal, ask for one of them once", skill)
        self.assertNotIn("No notes and no proposal: ask for one of them", skill)
        for needed in ("With none of the three, ask for one of them once",
                       "No notes, no proposal and no prospect brief: ask for one of them",
                       "shows only facts that have a source",
                       "written on the slide as a question for the client"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        self.assertIn("written on the slide as a question to the client", self.flat(self.SPINE))

    def test_without_python_the_deck_falls_back_to_self_contained_html_or_text(self):
        skill = self.flat(self.SKILL)
        self.assertNotIn("No Python or no browser: hand over the publisher's HTML", skill)
        for needed in ("No browser: hand over the publisher's HTML and its message",
                       "No Python, but the app can write files",
                       "self-contained HTML", "Never hand over the scratch copy of the template",
                       "state that no branded file could be made"):
            with self.subTest(needed=needed):
                self.assertIn(needed, skill)


    def test_a_marker_word_passes_only_in_the_quote_and_in_a_confirmed_client_name(self):
        name = "<span data-confirmed-name>TBD Logistics</span>"
        page = self.deck(6, CLIENT=name, FOOT=f"A Trainer · {name}",
                         HEARD_QUOTE="It finally cleared my TODO.", HEARD_QUOTE_WHO="Head of operations")
        self.assertEqual(PUB["page_problems"](page), [])
        code, report = self.publish(page, pages=6)
        self.assertEqual(code, 0, report)
        self.assertIn("SAVED", report)
        for slot, left in (("HEARD_QUOTE", "{{HEARD_QUOTE}}"), ("HEARD_QUOTE", "TBD"),
                           ("HEARD_QUOTE_WHO", "TBD"), ("CLIENT", "TBD"), ("CLIENT", "TBD Logistics"),
                           ("HEARD_TITLE", "From TODO list to done"),
                           ("NEXT_STEP", "Workshop venue: TBD with the client")):
            with self.subTest(slot=slot, left=left):
                code, report = self.publish(self.deck(6, **{slot: left}), pages=6)
                self.assertEqual(code, 3, report)
                self.assertIn("REJECTED", report)
                self.assertIn("reword", report)
        self.assertEqual(len(list(self.out.glob("*.pdf"))), 1, "a refused deck reached the folder")
        skill = self.flat(self.SKILL)
        for needed in ("data-confirmed-name", "only when the trainer has confirmed",
                       "reword it", "Never change the client's own words"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)

    def test_the_title_and_the_file_name_take_the_plain_name_never_the_mark(self):
        name = "<span data-confirmed-name>TBD Logistics</span>"
        self.assertIn("<title>{{TITLE}}</title>", self.TEMPLATE.read_text(encoding="utf-8"))
        page = self.deck(6, CLIENT=name, TITLE="TBD Logistics — AI workshop")
        code, report = self.publish(page, pages=6, topic="TBD Logistics")
        self.assertEqual(code, 0, report)
        self.assertEqual([path.name[:18] for path in self.out.glob("*.pdf")], ["TBD-Logistics-Deck"])
        for words, topic, because in (
                (dict(CLIENT=name, TITLE=name), "Example client", "markup in the title"),
                (dict(CLIENT=name, TITLE=f"Deck for {name}"), "Example client", "markup in the title"),
                (dict(TITLE="TBD Logistics — AI workshop"), "Example client", "still carries TBD"),
                (dict(CLIENT=name, TITLE="Venue TBD"), "Example client", "still carries TBD"),
                (dict(), "TBD Logistics", "--topic"),
                (dict(CLIENT=name), "TODO deck", "--topic"),
                (dict(CLIENT=name), name, "--topic")):
            with self.subTest(words=words, topic=topic):
                code, report = self.publish(self.deck(6, **words), pages=6, topic=topic)
                self.assertEqual(code, 3, report)
                self.assertIn("REJECTED", report)
                self.assertIn(because, report)
        self.assertEqual(len(list(self.out.glob("*.pdf"))), 1, "a refused deck reached the folder")
        skill = self.flat(self.SKILL)
        for needed in ("only where the name stands in the text of a slide",
                       "The title of the file and the topic you give the publisher take the plain name"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        self.assertNotIn("each time it stands on a slide", skill)
        self.assertIn("never in the title", self.flat(self.TEMPLATE))

    def test_the_slide_check_judges_the_deck_as_it_is_printed(self):
        guard = PUB["deck_guard"]("Own title")
        # The verdict is made when the browser switches to print, with the print styles
        # in force, and nowhere else: a check on the screen layout proves nothing about
        # the page. The deck's own title is set only there, and only with no finding.
        self.assertIn('window.matchMedia("print")', guard)
        self.assertIn("if (!media.matches) return;", guard)
        self.assertNotIn('addEventListener("load"', guard)
        self.assertNotIn("beforeprint", guard)
        self.assertEqual(guard.count("document.title ="), 1)
        self.assertLess(guard.index("if (!media.matches) return;"), guard.index("document.title ="))
        self.assertIn('document.title = bad.length ? TOKEN + " " + bad.join(" ") : OWN;', guard)
        # Hidden or blanked in any way, on the slide or on what holds it; and in its place.
        for needed in ("display", "visibility", "opacity", "clipPath", "filter", "maskImage",
                       "contentVisibility", "parentElement", "is not in its place",
                       "getClientRects", "scrollWidth > PAGE_W", "rect.top < box.top - 1",
                       # A slide is blank too when what is on it is hidden.
                       "has something hidden on it"):
            with self.subTest(guard=needed):
                self.assertIn(needed, guard)
        skill = self.flat(self.SKILL)
        for needed in ("as it is printed", "No script"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)

    def test_a_deck_is_saved_only_on_the_verdict_the_printed_pdf_carries(self):
        token = PUB["SLIDE_CHECK"]
        deck = self.deck(6)
        # The right number of pages is not enough: the title has to be the deck's own again.
        for title, because in ((f"({token} {PUB['SLIDE_CHECK_NOT_RUN']})", "did not run under the print styles"),
                               (f"({token} Slide 5 is hidden: delete a slide the deck does not need.)",
                                "Slide 5 is hidden"),
                               (f"({token} Slide 2 holds too much: it is taller than one page. "
                                "Slide 5 is not in its place: a style pushes it off its page, or something "
                                "stands before it.)", "Slide 5 is not in its place"),
                               (f"({token})", "did not run under the print styles"),
                               ("<FEFF" + (token + " Slide 1 is hidden.").encode("utf-16-be").hex().upper() + ">",
                                "Slide 1 is hidden"),
                               (None, "carries no title"),
                               ("(Some other title)", "is not the deck's own"),
                               ("(file:///tmp/deck.html)", "is not the deck's own")):
            with self.subTest(title=title):
                code, report = self.publish(deck, pages=6, title=title)
                self.assertEqual(code, 3, report)
                self.assertIn("REJECTED", report)
                self.assertIn(because, report)
                self.assertIn("as it is printed", report)
        self.assertEqual(list(self.out.glob("*")), [], "a refused deck reached the folder")
        self.assertEqual(len(list(self.root.glob("*.rejected.pdf"))), 8)
        name = "<span data-confirmed-name>TBD Logistics</span>"
        for own, title in (("Checked text", "(Checked text)"),
                           ("  A deck (for a\n client) &amp; more ", "(A deck \\(for a client\\) & more)"),
                           ("TBD Logistics — 提案", "<FEFF" + "TBD Logistics — 提案".encode("utf-16-be").hex() + ">")):
            with self.subTest(title=title):
                self.assertEqual(PUB["own_title"](self.deck(6, TITLE=own, CLIENT=name)), " ".join(own.replace("&amp;", "&").split()))
                code, report = self.publish(self.deck(6, TITLE=own, CLIENT=name), pages=6, title=title)
                self.assertEqual(code, 0, report)
        # A deck with no title of its own could not get it back: it is stopped before the browser.
        untitled = self.root / "untitled.html"
        untitled.write_text(self.deck(6).read_text(encoding="utf-8").replace(
            "<title>Checked text</title>", "<title> </title>"), encoding="utf-8")
        self.assertIn("<title> </title>", untitled.read_text(encoding="utf-8"))
        code, report = self.publish(untitled, pages=6)
        self.assertEqual(code, 3, report)
        self.assertIn("has no title", report)

    def test_the_title_of_a_pdf_is_read_from_its_information(self):
        page = self.root / "t.pdf"
        for written, title in (("(Checked text)", "Checked text"),
                               ("(A deck \\(for a client\\) \\\\ 2026)", "A deck (for a client) \\ 2026"),
                               ("(Caf\\351)", "Café"),
                               ("<FEFF00540042004400200063006C00690065006E0074>", "TBD client"),
                               ("<feff 0054 0042 0044>", "TBD")):
            with self.subTest(written=written):
                page.write_bytes(self.pdf(6, written))
                self.assertEqual(PUB["pdf_title"](page), title)
        page.write_bytes(self.pdf(6, None))
        self.assertIsNone(PUB["pdf_title"](page))
        # A title somewhere else in the file, a bookmark for one, is not the document's.
        page.write_bytes(b"%PDF-1.4\n1 0 obj << /Type /Pages /Count 6 >> endobj\n"
                         b"3 0 obj\n<</Title (A bookmark)>>\nendobj\n%%EOF\n")
        self.assertIsNone(PUB["pdf_title"](page))

    def test_a_deck_with_a_script_is_refused_before_rendering(self):
        text = self.deck(6).read_text(encoding="utf-8")
        page = self.root / "scripted.html"
        for scripted in (text.replace("</body>", "<script>document.title = 'x'</script></body>"),
                         text.replace("<body>", '<body onbeforeprint="hide()">'),
                         text.replace("<body>", "<body ONLOAD=hide()>"),
                         text.replace('<section class="slide', '<section onclick="x()" class="slide', 1)):
            with self.subTest(scripted=scripted[-60:]):
                self.assertNotEqual(scripted, text)
                page.write_text(scripted, encoding="utf-8")
                code, report = self.publish(page, pages=6)
                self.assertEqual(code, 3, report)
                self.assertIn("script", report)
        self.assertFalse(self.out.exists())
        # A word that only looks like a handler, in the text or in a class, is no script.
        page.write_text(text.replace("Checked text", "Switch it on = done, onward", 1)
                        .replace('<section class="slide', '<section class="onward slide', 1),
                        encoding="utf-8")
        code, report = self.publish(page, pages=6)
        self.assertEqual(code, 0, report)
        # An attribute the template does not have is refused as that, not as a script.
        page.write_text(text.replace('<section class="slide', '<section data-on="1" class="slide', 1),
                        encoding="utf-8")
        code, report = self.publish(page, pages=6)
        self.assertEqual(code, 3, report)
        self.assertNotIn("carries a script", report)
        self.assertIn("<section data-on>", report)

    def test_a_hidden_slide_is_refused_before_rendering(self):
        text = self.deck(6).read_text(encoding="utf-8")
        page = self.root / "hidden.html"
        for hide in ('<section hidden class="slide', '<section style="display: none" class="slide',
                     '<section style="color:red;visibility:hidden" class="slide'):
            with self.subTest(hide=hide):
                parts = text.split('<section class="slide')
                page.write_text('<section class="slide'.join(parts[:5]) + hide + '<section class="slide'.join(parts[5:]),
                                encoding="utf-8")
                code, report = self.publish(page, pages=6)
                self.assertEqual(code, 3, report)
                self.assertIn("slide 5 is hidden", report)
                self.assertIn("delete", report)
        self.assertFalse(self.out.exists())
        # Any other attribute the template lacks is refused too, whatever it says.
        page.write_text(text.replace('<section class="slide', '<section aria-hidden="false" class="slide', 1),
                        encoding="utf-8")
        code, report = self.publish(page, pages=6)
        self.assertEqual(code, 3, report)
        self.assertIn("<section aria-hidden>", report)
        self.assertEqual(self.publish(self.deck(6), pages=6)[0], 0)

    def test_the_slide_check_is_made_slide_by_slide_and_cannot_be_cancelled_out(self):
        guard = PUB["deck_guard"]("Own title")
        for needed in ("getComputedStyle", "is hidden", "taller than one page",
                       "not the size of one page", "wider than the slide", "is not in its place"):
            with self.subTest(guard=needed):
                self.assertIn(needed, guard)
        # The reasons are joined on one line: a line break inside a string of the script
        # would not parse, and no slide would be checked.
        self.assertIn('bad.join(" ")', guard)
        self.assertNotIn('join("\n', guard)
        # The verdict does not rest on the number of pages, so a hidden slide beside one
        # that spilled cannot cancel out: six pages for six slides is refused on the
        # verdict, and a wrong number of pages is refused with a good one.
        code, report = self.publish(self.deck(6), pages=6, title=(
            f"({PUB['SLIDE_CHECK']} Slide 4 holds too much: it is taller than one page. "
            "Slide 5 is hidden: delete a slide the deck does not need.)"))
        self.assertEqual(code, 3, report)
        self.assertIn("Slide 4 holds too much", report)
        self.assertIn("Slide 5 is hidden", report)
        code, report = self.publish(self.deck(6), pages=7)
        self.assertEqual(code, 3, report)
        self.assertIn("7pp for 6 slides", report)
        for needed in ("is hidden or pushed off its page", "only in print",
                       "taller than one page", "wider than the slide"):
            with self.subTest(report=needed):
                self.assertIn(needed, report)
        skill = self.flat(self.SKILL)
        self.assertIn("Delete a slide the deck does not need; never hide it", skill)
        self.assertIn("never hidden", self.flat(self.SPINE))

    def test_a_question_for_the_client_may_stand_on_a_first_meeting_slide(self):
        skill = self.flat(self.SKILL)
        self.assertNotIn('No "draft", no open question, no gap marker', skill)
        for needed in ("no question that is for the trainer", "A question for the client is different",
                       "goes on the slide as a discovery question", "Write it to the client",
                       "or, before a first meeting, a sourced fact about them or a question for them"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        spine = self.flat(self.SPINE)
        self.assertIn("written on the slide as a question to the client", spine)
        self.assertIn("A note or a question for the trainer stays in the chat", spine)
        command = self.flat(self.COMMAND)
        self.assertIn("on the slide as a question for the client", command)
        self.assertIn("or, before a first meeting, a sourced fact about them or a question for them", command)


class ClientReportTest(unittest.TestCase):
    """Survey results the trainer supplies become a one-page client report and a private note."""

    SKILL = PLUGIN / "skills/survey-report/SKILL.md"
    SPINE = PLUGIN / "skills/survey-report/references/report-spine.md"
    TEMPLATE = PLUGIN / "skills/survey-report/assets/report.html"
    COMMAND = PLUGIN / "commands/client-report.md"
    BRAND = PLUGIN / "skills/explainer-one-pager/adaptig-brand"
    PDF = b"%PDF-1.4\n1 0 obj << /Type /Pages /Count {n} >> endobj\n%%EOF\n"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "out"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    ROW = '<tr><td>How useful was it?</td><td class="result">4.4 of 5</td><td class="answers">14 answers</td></tr>'

    def report(self):
        """A filled copy of the report template."""
        import re
        text = re.sub(r"\{\{(\w+)\}\}", lambda slot: self.ROW if slot[1].endswith("_ROWS") else "Checked text",
                      self.TEMPLATE.read_text(encoding="utf-8"))
        page = self.root / "report.html"
        page.write_text(text, encoding="utf-8")
        return page

    def filled(self, **words):
        """A copy of the report template with the given slots filled and the rest checked text."""
        import re
        text = re.sub(r"\{\{(\w+)\}\}", lambda slot: words.get(
            slot[1], self.ROW if slot[1].endswith("_ROWS") else "Checked text"),
                      self.TEMPLATE.read_text(encoding="utf-8"))
        page = self.root / "report.html"
        page.write_text(text, encoding="utf-8")
        return page

    def publish(self, page, pages=1, browsers=("browser",), topic="Example client"):
        """Run the publisher on a report, with the browser replaced by a PDF of `pages` pages."""
        def render(found, html, pdf, deadline):
            pdf.write_bytes(self.PDF.replace(b"{n}", str(pages).encode()))
            return found[0]
        argv = ["publish.py", "--report", "--topic", topic,
                "--out", str(self.out), str(page)]
        with patch.dict(PUB, {"find_browsers": lambda: list(browsers), "render_any": render}), \
                patch.object(sys, "argv", argv), \
                patch.object(sys, "stdout", new_callable=io.StringIO) as report:
            return PUB["main"](), report.getvalue()

    def run_main(self, page, render, *flags, topic="Example client"):
        argv = ["publish.py", *flags, "--topic", topic, "--out", str(self.out), str(page)]
        with patch.dict(PUB, {"find_browsers": lambda: ["browser"], "render_any": render}), \
                patch.object(sys, "argv", argv), \
                patch.object(sys, "stdout", new_callable=io.StringIO) as report:
            return PUB["main"](), report.getvalue()

    def one_page(self, found, html, pdf, deadline, **options):
        pdf.write_bytes(self.PDF.replace(b"{n}", b"1"))
        return found[0]

    def test_only_the_report_mode_holds_a_page_to_the_report_template(self):
        # `--labels report` names an ordinary one-pager, as it did before the survey report
        # existed; the survey report asks for its check with --report (Codex, round 7 of #10).
        text = self.report().read_text(encoding="utf-8")
        page = self.root / "own.html"
        page.write_text(text.replace("</head>", "<style>h1 { color: #000; }</style></head>"),
                        encoding="utf-8")
        code, report = self.run_main(page, self.one_page, "--labels", "report")
        self.assertEqual(code, 0, report)
        self.assertIn("SAVED", report)
        self.assertNotIn("differs from the shipped template", report)
        code, report = self.run_main(page, self.one_page, "--report")
        self.assertEqual(code, 3, report)
        self.assertIn("differs from the shipped template", report)
        for flags in (("--report", "--labels", "report"), ("--report", "--png"),
                      ("--report", "--deck"), ("--report", "--carousel")):
            with self.subTest(flags=flags), patch.object(sys, "stderr", new_callable=io.StringIO) as said:
                code, report = self.run_main(page, self.one_page, *flags)
                self.assertEqual(code, 1, report + said.getvalue())

    def test_a_table_holds_rows_and_cells_not_loose_text(self):
        # Text loose in a <tbody> is moved above the table by the browser and the header
        # is left over an empty body; it was saved (Codex, round 18 of #10).
        def never(*args, **options):
            raise AssertionError("no browser runs for a page that breaks its table")
        for rows, because in (("4.4 of 5, 14 answers", "loose in a table"),
                              ("<p>4.4 of 5</p>", "loose in a table"),
                              ("<tr>How useful was it?<td>4.4 of 5</td></tr>", "loose in a table row"),
                              ("<tr><p>4.4 of 5</p></tr>", "loose in a table row")):
            with self.subTest(rows=rows):
                code, report = self.run_main(self.filled(SCORE_ROWS=rows), never, "--report")
                self.assertEqual(code, 3, report)
                self.assertIn(because, report)
        code, report = self.run_main(self.filled(), self.one_page, "--report")
        self.assertEqual(code, 0, report)
        # The header and the table itself too (Codex, round 19 of #10).
        text = self.filled().read_text(encoding="utf-8")
        for old, new in (("<thead>", "<thead>4.4 of 5"), ("<table class=\"matrix\">", "<table class=\"matrix\">4.4 of 5"),
                         ("<thead>", "<thead><p>4.4 of 5</p>")):
            with self.subTest(table=new):
                page = self.root / "loose.html"
                page.write_text(text.replace(old, new, 1), encoding="utf-8")
                code, report = self.run_main(page, never, "--report")
                self.assertEqual(code, 3, report)
                self.assertIn("loose in a table", report)
        two = self.ROW + '<tr><td colspan="2">Asked after the day</td><td class="answers">9 answers</td></tr>'
        code, report = self.run_main(self.filled(SCORE_ROWS=two), self.one_page, "--report")
        self.assertEqual(code, 0, report)

    def test_a_theme_follows_the_same_count_as_a_quote(self):
        # Paraphrasing the one attendee's comment still says what they wrote (Codex,
        # round 19 of #10).
        skill = self.flat(self.SKILL)
        self.assertIn("there is no quote and no theme from that workshop either", skill)
        self.assertNotIn("the same holds: themes, no quote", skill)
        for path in (self.SKILL, self.SPINE, self.COMMAND,
                     PLUGIN / "skills/linkedin-workshop-post/SKILL.md",
                     PLUGIN / "skills/warm-outreach/references/next-programme.md"):
            with self.subTest(path=path.parent.name + "/" + path.name):
                self.assertIn("only from a workshop with at least five different people", self.flat(path))
                # And from a question that five of them answered (Codex, round 21 of #10).
                self.assertIn("and a question at least five of them answered", self.flat(path))

    def test_a_reused_quote_needs_five_people_on_its_question(self):
        # Ten in the workshop and one on the comment question: the post quoted that one
        # (Codex, round 22 of #10).
        for path, needed in (
                (self.COMMAND, "(and only from a question at least five of them answered)"),
                (self.SPINE, "(and only from a question at least five of them answered)"),
                (PLUGIN / "skills/linkedin-workshop-post/SKILL.md", "(and only from a question at least five of them answered)"),
                (PLUGIN / "skills/warm-outreach/references/next-programme.md",
                 "in the workshop it came from and a question at least five of them answered"),
                (PLUGIN / "skills/warm-outreach/SKILL.md", "five distinct respondents and a question at least five of them answered, unless those participants agreed to be quoted"),
                (PLUGIN / "skills/workshop-proposal/SKILL.md", "five distinct respondents and a question at least five of them answered")):
            with self.subTest(path=path.parent.name + "/" + path.name):
                self.assertIn(needed, self.flat(path))

    def test_outreach_keeps_the_participants_own_yes_to_be_quoted(self):
        # The report and next-programme let participants who agreed be quoted; outreach
        # said "or no quotes" whatever they said (Codex, round 25 of #10).
        outreach = self.flat(PLUGIN / "skills/warm-outreach/SKILL.md")
        self.assertNotIn("or no quotes", outreach)
        self.assertIn("unless those participants agreed to be quoted", outreach)
        self.assertIn("The client's yes is needed as well for anyone outside it", outreach)

    def test_a_public_score_from_raw_results_keeps_the_report_rules(self):
        # No report, six anonymous submissions: they could be three people, and the post
        # rule leaned on what a report would have left out (Codex, round 26 of #10).
        post = self.flat(PLUGIN / "skills/linkedin-workshop-post/SKILL.md")
        self.assertIn("from raw results with no report, the client report's rules decide", post)
        self.assertIn("a score only for a question at least five different people answered, counted as for quotes", post)
        self.assertIn("six answers can be three people", post)

    def test_spans_stay_in_their_row_group(self):
        # rowspan="0" runs to the end of its row group, and a header's span never reaches
        # the body (Codex, round 32 of #10).
        shipped = PUB["Page"].read(self.TEMPLATE)
        cell = "<td>x</td>"
        for name, rows, refused in (
                ("a span to the end of the body, then three", '<tr><td rowspan="0">x</td>' + cell * 2 + "</tr><tr>" + cell * 3 + "</tr>", True),
                ("a span to the end of the body, then two", '<tr><td rowspan="0">x</td>' + cell * 2 + "</tr><tr>" + cell * 2 + "</tr>", False),
                ("a span past the last row", '<tr><td rowspan="9">x</td>' + cell * 2 + "</tr><tr>" + cell * 2 + "</tr>", False)):
            with self.subTest(rows=name):
                found = PUB["template_problems"](PUB["Page"].read(self.filled(SCORE_ROWS=rows)), shipped)
                self.assertEqual(any("more cells than the table has columns" in problem for problem in found), refused, found)
        table = ('<table><thead><tr><th rowspan="2">Q</th><th>A</th><th>B</th></tr></thead>'
                 "<tbody><tr><td>1</td><td>2</td><td>3</td></tr></tbody></table>")
        page = PUB["Page"].read(self.write_page(table))
        self.assertEqual(PUB["_column_problems"](next(node for node in page.root.walk() if node.tag == "table")), [])

    def write_page(self, body):
        page = self.root / "table.html"
        page.write_text(f"<!doctype html><html><head><title>t</title></head><body>{body}</body></html>", encoding="utf-8")
        return page

    def test_shape_needs_leaders_asking(self):
        # An employee in an all-staff Spark asking which tool is allowed is not a leadership
        # signal (Codex, round 32 of #10).
        flat = self.flat(self.SKILL)
        self.assertIn("questions from leaders about rules, risk, tools or direction point to Shape", flat)
        self.assertIn("the same questions from staff are not a reason to offer Shape", flat)

    def test_a_row_with_more_cells_than_columns_is_refused(self):
        # A fourth cell under three headers was clipped in the PDF, which still had one
        # page (Codex, round 31 of #10).
        shipped = PUB["Page"].read(self.TEMPLATE)
        cell = "<td>x</td>"
        for name, rows, refused in (
                ("four cells", "<tr>" + cell * 4 + "</tr>", True),
                ("three cells", "<tr>" + cell * 3 + "</tr>", False),
                ("two cells", "<tr>" + cell * 2 + "</tr>", False),
                ("a span of two and one", '<tr><td colspan="2">x</td>' + cell + "</tr>", False),
                ("a span of three and one", '<tr><td colspan="3">x</td>' + cell + "</tr>", True),
                ("a row span carried", '<tr><td rowspan="2">x</td>' + cell * 2 + "</tr><tr>" + cell * 2 + "</tr>", False),
                ("a row span carried and three more", '<tr><td rowspan="2">x</td>' + cell * 2 + "</tr><tr>" + cell * 3 + "</tr>", True)):
            with self.subTest(rows=name):
                found = PUB["template_problems"](PUB["Page"].read(self.filled(SCORE_ROWS=rows)), shipped)
                self.assertEqual(any("more cells than the table has columns" in problem for problem in found), refused, found)

    def test_the_style_block_is_compared_as_the_browser_reads_it(self):
        # A non-breaking space before a rule's brace is not white space to CSS: the score
        # cards stacked, and the check had read it as a space (Codex, round 31 of #10).
        shipped = PUB["Page"].read(self.TEMPLATE)
        text = self.report().read_text(encoding="utf-8")
        head, rest = text.split("</style>", 1)
        at = head.rindex(" {")
        page = self.root / "nbsp.html"
        page.write_text(head[:at] + "\u00a0{" + head[at + 2:] + "</style>" + rest, encoding="utf-8")
        self.assertTrue(PUB["template_problems"](PUB["Page"].read(page), shipped))
        page.write_text(head[:at] + "\n  {" + head[at + 2:] + "</style>" + rest, encoding="utf-8")
        self.assertEqual(PUB["template_problems"](PUB["Page"].read(page), shipped), [])

    def test_a_theme_that_still_points_to_its_writer_is_left_out(self):
        # Five answered, one described an incident the client knows: retold in other
        # words it still names its writer (Codex, round 28 of #10).
        needed = "A theme that still points to who wrote it (the same incident, role, place or project) is left out too"
        for path in (self.SKILL, self.SPINE, self.COMMAND, PLUGIN / "steps/client-report/SKILL.md",
                     PLUGIN / "skills/linkedin-workshop-post/SKILL.md",
                     PLUGIN / "skills/warm-outreach/references/next-programme.md",
                     PLUGIN / "skills/warm-outreach/SKILL.md"):
            with self.subTest(path=path.parent.name + "/" + path.name):
                self.assertIn(needed, self.flat(path))

    def test_a_change_needs_the_same_scale_before_and_after(self):
        # 4 of 5 before, 5 of 10 after, reported as a rise (Codex, round 27 of #10).
        flat = self.flat(self.SKILL)
        self.assertIn("the same question on the same scale, scored the same way", flat)
        self.assertIn("each with its own scale", flat)

    def test_a_matched_change_needs_one_pair_for_each_person(self):
        # Five stable identifiers, but some answered twice at one time: the averages moved
        # with who answered more, not with anyone changing (Codex, round 24 of #10).
        self.assertIn("one answer before and one after", self.flat(self.SKILL))
        self.assertIn("a person who answered more than once at either time is not matched", self.flat(self.SKILL))

    def test_no_recommendation_without_a_result_to_rest_on(self):
        # Every question under five people and no comment to share: there was nothing to
        # name, and the skill still asked for a recommendation (Codex, round 24 of #10).
        needed = "When no result in the report can carry a recommendation, there is none"
        for path in (self.SKILL, self.COMMAND, PLUGIN / "steps/client-report/SKILL.md", self.SPINE):
            with self.subTest(path=path.parent.name + "/" + path.name):
                self.assertIn(needed, self.flat(path))

    def test_each_score_shown_apart_passes_the_count_on_its_own(self):
        # Twelve before and one after: showing both gives the one answer away (Codex,
        # round 23 of #10).
        self.assertIn("each score only when it passes the five-people rule on its own", self.flat(self.SKILL))

    def test_a_matched_change_needs_five_matched_people(self):
        # Eight before, eight after, two matched: the change describes two people (Codex,
        # round 22 of #10).
        self.assertIn("only when at least five different people can be matched", self.flat(self.SKILL))

    def test_any_result_left_out_takes_its_total_with_it(self):
        # A result left out because it singles out a role is given back by the total as
        # surely as one left out for too few people (Codex, round 19 of #10).
        for path in (self.SKILL, self.SPINE):
            with self.subTest(path=path.name):
                self.assertIn("was left out, for any reason", self.flat(path))

    def test_what_they_will_do_next_counts_people_too(self):
        # "1 of 1 said they will try reports" gives away an optional answer (Codex,
        # round 18 of #10).
        section = self.flat(self.SKILL).split("## What changed, and what they will do next", 1)[1]
        section = section.split("## The private note", 1)[0]
        for needed in ("The same rule as for scores", "fewer than five different people",
                       "no count, no summary and no recommendation built on it",
                       "never on a result the report left out"):
            with self.subTest(needed=needed):
                self.assertIn(needed, section)

    def test_a_file_saved_with_a_byte_order_mark_is_the_same_page(self):
        # Windows PowerShell 5.1 writes UTF-8 with a byte-order mark; the template was
        # refused for it (Codex, round 20 of #10).
        page = self.root / "bom.html"
        page.write_text("\ufeff" + self.filled().read_text(encoding="utf-8"), encoding="utf-8")
        code, report = self.run_main(page, self.one_page, "--report")
        self.assertEqual(code, 0, report)

    def test_a_change_is_claimed_only_from_the_same_people(self):
        # Different people before and after can make the whole difference (Codex, round 20
        # of #10).
        skill = self.flat(self.SKILL)
        for needed in ("answers that can be matched to the same person before and after",
                       "give the two scores as two groups"):
            with self.subTest(needed=needed):
                self.assertIn(needed, skill)

    def test_a_proposal_keeps_the_count_rules_without_a_report(self):
        # A proposal drafted straight from a survey export must not show "0 of 1 found it
        # useful" (Codex, round 20 of #10).
        proposal = self.flat(PLUGIN / "skills/workshop-proposal/SKILL.md")
        for needed in ("even when there is no report",
                       "a score or a count only for a question at least five different people answered"):
            with self.subTest(needed=needed):
                self.assertIn(needed, proposal)

    def test_a_report_keeps_the_templates_one_page_wrapper(self):
        # The brand styles hang on <div class="page">. A report without it, with two, or
        # with text beside it was handed over (Codex, round 10 of #10).
        def never(*args, **options):
            raise AssertionError("a browser was started for a report without its page wrapper")
        text = self.report().read_text(encoding="utf-8")
        start, end = text.index("<body>") + len("<body>"), text.index("</body>")
        wrapper = text[start:end]
        page = self.root / "unwrapped.html"
        for name, body in (("no wrapper", "\n<p>10 responses</p>\n"),
                           ("two wrappers", wrapper + wrapper),
                           ("text beside it", "\nResults" + wrapper)):
            with self.subTest(name):
                page.write_text(text[:start] + body + text[end:], encoding="utf-8")
                code, report = self.run_main(page, never, "--report")
                self.assertEqual(code, 3, report)
                self.assertIn('the template\'s one <div class="page">', report)
                self.assertFalse(self.out.exists(), "a refused report reached the folder")
        # Unused sections inside the wrapper may still go.
        inner = wrapper[:wrapper.index('<div class="sources">')] + "</div>\n"
        page.write_text(text[:start] + inner + text[end:], encoding="utf-8")
        code, report = self.run_main(page, self.one_page, "--report")
        self.assertEqual(code, 0, report)

    def test_an_emptied_report_frame_is_refused(self):
        # The one frame alone is a blank report (Codex, round 12 of #10).
        def never(*args, **options):
            raise AssertionError("a browser was started for an empty report")
        text = self.report().read_text(encoding="utf-8")
        start, end = text.index("<body>") + len("<body>"), text.index("</body>")
        page = self.root / "blank.html"
        page.write_text(text[:start] + '\n<div class="page"></div>\n' + text[end:], encoding="utf-8")
        code, report = self.run_main(page, never, "--report")
        self.assertEqual(code, 3, report)
        self.assertIn("the template's <h1> with its headline", report)
        self.assertFalse(self.out.exists(), "a refused report reached the folder")

    def test_a_file_url_in_the_words_is_text_and_one_that_loads_is_refused(self):
        # Only what loads something is a local file URL: an attribute, a style sheet, a
        # script. A participant may write about one (Codex, round 12 of #10).
        text = self.report().read_text(encoding="utf-8")
        page = self.root / "words.html"
        page.write_text(text.replace("</h1>", "</h1><p>I learned what a file:///C:/notes URL is.</p>", 1),
                        encoding="utf-8")
        copy = PUB["render_copy"](PUB["Page"].read(page), page)
        self.assertIn("file:///C:/notes", copy)
        page.write_text(text.replace("</h1>", '</h1><p><img src="file:///C:/photo.png" alt="Room"></p>', 1),
                        encoding="utf-8")
        with self.assertRaises(ValueError):
            PUB["render_copy"](PUB["Page"].read(page), page)
        # Alt text and an address that only carries the words in its query are words too
        # (Codex, round 13 of #10); an address that is a local file is refused.
        for words in (text.replace('alt="Adaptig"', 'alt="Adaptig, not a file:///C:/logo path"', 1),
                      text.replace("</h1>", '</h1><p><a href="https://example.com/?from=file:///C:/x">Read</a></p>', 1)):
            with self.subTest(words=words[:0] or "text"):
                page.write_text(words, encoding="utf-8")
                PUB["render_copy"](PUB["Page"].read(page), page)
        for loads in ('<p><img src=" FILE:///C:/photo.png" alt="Room"></p>',
                      '<p><a href="fi&#9;le:///C:/notes.html">Notes</a></p>'):
            with self.subTest(loads=loads):
                page.write_text(text.replace("</h1>", "</h1>" + loads, 1), encoding="utf-8")
                with self.assertRaises(ValueError):
                    PUB["render_copy"](PUB["Page"].read(page), page)

    def test_every_copy_of_the_rule_counts_people_not_answers(self):
        for path in (self.SKILL, PLUGIN / "skills/survey-report/references/report-spine.md",
                     PLUGIN / "skills/warm-outreach/SKILL.md",
                     PLUGIN / "skills/warm-outreach/references/next-programme.md",
                     PLUGIN / "skills/linkedin-workshop-post/SKILL.md"):
            with self.subTest(path=path.parent.name + "/" + path.name):
                self.assertNotIn("fewer than five answers", self.flat(path).lower())

    def test_a_total_or_the_full_table_never_gives_back_a_result_left_out(self):
        # "9 of 10" for one workshop and "9 of 11" for all of them tells the client what the
        # lone answer in the other was; the full table sent from the chat is read by the
        # client too (Codex, round 16 of #10).
        skill = self.flat(self.SKILL)
        spine = self.flat(PLUGIN / "skills/survey-report/references/report-spine.md")
        rule = "no total for that question either"
        for name, text in (("skill", skill), ("spine", spine)):
            with self.subTest(text=name):
                self.assertIn(rule, text)
        self.assertIn("holding only what passed the same rules as the page", skill)

    def test_no_result_gives_away_one_persons_answer(self):
        # "0 of 1 found it useful" after a one-to-one session names nobody and still says
        # what that person answered (Codex, round 15 of #10).
        skill = self.flat(self.SKILL)
        for needed in ("Fewer than five different people answered a question: no score and no count on the page",
                       "Say in the chat what was left out and why",
                       # Five rows can be one person answering five times (Codex, round 17 of #10).
                       "counted as for quotes: five answers are not five people",
                       "ask the trainer once whether each person could answer only once"):
            with self.subTest(needed=needed):
                self.assertIn(needed, skill)
        for path, needed in ((PLUGIN / "skills/warm-outreach/references/next-programme.md",
                              "never a result the report left out"),
                             (PLUGIN / "skills/warm-outreach/SKILL.md", "never a result the report left out"),
                             (PLUGIN / "skills/linkedin-workshop-post/SKILL.md", "never a result the report left out")):
            with self.subTest(path=path.parent.name):
                self.assertIn(needed, self.flat(path))

    def test_other_teams_may_still_get_more_spark(self):
        # "More Spark for other teams" and "never the programme they just finished" no
        # longer contradict each other (Codex, round 12 of #10).
        skill = self.flat(self.SKILL)
        self.assertNotIn("Offer never the programme the client already has", skill)
        self.assertEqual(skill.count("more Spark for other teams that asked is fine"), 2)
        reference = self.flat(PLUGIN / "skills/warm-outreach/references/next-programme.md")
        self.assertIn("More Spark for other teams that asked is fine", reference)
        self.assertNotIn("Never the programme they just finished, already have or declined", reference)
        outreach = self.flat(PLUGIN / "skills/warm-outreach/SKILL.md")
        self.assertNotIn("Never a programme the client just finished", outreach)
        self.assertIn("Never a programme the same team just finished or already has", outreach)
        self.assertIn("more Spark for other teams that asked is fine", outreach)
        for path in (PLUGIN / "commands/share-workshop.md", PLUGIN / "steps/share-workshop/SKILL.md"):
            with self.subTest(path=path.name):
                share = self.flat(path)
                self.assertNotIn("Never offer the programme the client has just finished", share)
                self.assertIn("Never offer the programme the same team has just finished or already has", share)
                self.assertIn("more Spark for other teams that asked is fine", share)

    def test_shift_candidates_come_from_the_room_not_from_the_survey(self):
        # A named survey export must not pick people for Shift: candidates are the ones
        # the trainer saw in the room (next-programme.md; Codex, round 10 of #10).
        skill = self.flat(self.SKILL)
        self.assertNotIn("people who are clearly ahead or ask how to go further point to Shift, "
                         "with them as the first candidates", skill)
        for needed in ("candidates for Shift come only from what the trainer saw in the room",
                       "never from who wrote an answer, a named survey export included"):
            with self.subTest(needed=needed):
                self.assertIn(needed, skill)

    def test_a_link_in_a_report_is_a_web_or_mail_address(self):
        def never(*args, **options):
            raise AssertionError("a browser was started for a report with a link that runs something")
        text = self.report().read_text(encoding="utf-8")
        page = self.root / "linked.html"
        for href in ("javascript:alert(1)", "JaVaScRiPt:alert(1)", "java&#9;script:alert(1)",
                     "&#32;javascript:alert(1)", "data:text/html,alert(1)", "vbscript:x",
                     "file:///etc/passwd", "notes.html", "#scores"):
            with self.subTest(href=href):
                page.write_text(text.replace("</h1>", f'</h1><p><a href="{href}">Read more</a></p>', 1),
                                encoding="utf-8")
                code, report = self.run_main(page, never, "--report")
                self.assertEqual(code, 3, report)
                self.assertIn("a link that is not a web or mail address", report)
        for href in ("https://example.com/survey", "http://example.com", "mailto:hello@example.com"):
            with self.subTest(href=href):
                page.write_text(text.replace("</h1>", f'</h1><p><a href="{href}">Read more</a></p>', 1),
                                encoding="utf-8")
                code, report = self.run_main(page, self.one_page, "--report")
                self.assertEqual(code, 0, report)

    def test_a_slot_split_by_inline_markup_is_still_a_slot(self):
        def never(*args, **options):
            raise AssertionError("a browser was started for a report that still has a slot")
        text = self.report().read_text(encoding="utf-8")
        page = self.root / "split.html"
        page.write_text(text.replace("</h1>", "</h1><p>{{NEXT_<strong>STEP</strong>}}</p>", 1),
                        encoding="utf-8")
        code, report = self.run_main(page, never, "--report")
        self.assertEqual(code, 3, report)
        self.assertIn("{{NEXT_STEP}}", report)

    def test_a_report_carries_the_templates_own_styles_and_nothing_else(self):
        def never(*args, **options):
            raise AssertionError("a browser was started for a file that differs from the template")
        text = self.report().read_text(encoding="utf-8")
        page = self.root / "changed.html"
        for changed, named in (
                (text.replace("</head>", "<style>@media print { .said { display: none; } }</style></head>"),
                 "a style element the template does not have"),
                (text.replace("</style>", ".sources { position: absolute; left: -999mm; }</style>", 1),
                 "the template's style block was changed"),
                (text.replace("</head>", '<link rel="stylesheet" href="own.css"></head>'), "own.css"),
                (text.replace("<blockquote data-quote>", '<blockquote data-quote style="display:none">', 1),
                 "<blockquote style="),
                (text.replace('<div class="sources">', '<div class="sources" hidden>'), "<div hidden>"),
                (text.replace("opacity:.6;", "opacity:0;"), "<img style="),
                (text.replace("</h1>", "</h1><details>Kept back</details>", 1), "<details>"),
                (text.replace("</li>", "", 1), "<li> is not closed")):
            with self.subTest(named=named):
                self.assertNotEqual(changed, text)
                page.write_text(changed, encoding="utf-8")
                code, report = self.run_main(page, never, "--report")
                self.assertEqual(code, 3, report)
                for needed in ("REJECTED", "differs from the shipped template", named,
                               "explainer-one-pager", "own file"):
                    self.assertIn(needed, report)
        self.assertFalse(self.out.exists(), "a refused report reached the folder")
        # The copy the browser prints is written by the publisher from what it parsed.
        seen = {}

        def render(found, html, pdf, deadline):
            seen["html"] = Path(html).read_text(encoding="utf-8")
            pdf.write_bytes(self.PDF.replace(b"{n}", b"1"))
            return found[0]
        page.write_bytes((text.replace("\n", "\r\n") + "<!-- a note -->").encode("utf-8"))
        code, report = self.run_main(page, render, "--report")
        self.assertEqual(code, 0, report)
        for absent in ("<!--", "<script", "../adaptig-brand/"):
            self.assertNotIn(absent, seen["html"])
        self.assertIn("<title>Checked text</title>", seen["html"])
        skill, spine = self.flat(self.SKILL), self.flat(self.SPINE)
        for needed in ("do not restyle", "compares the file with the shipped template",
                       "their own file", "`explainer-one-pager`", "Close every element"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        self.assertIn("do not restyle", spine)
        self.assertIn("leave the style block and the links as they are", self.flat(self.TEMPLATE))

    def test_the_general_one_pager_is_published_as_before_with_styles_of_its_own(self):
        # Only the deck and the survey report are held to their template in this change.
        page = self.root / "sheet.html"
        page.write_text("<!doctype html><html lang='en'><head><title>A sheet</title>"
                        "<style>.note { display: none; }</style></head><body>"
                        '<p style="color: red">Checked text</p><p hidden>Kept back</p><ul><li>One<li>Two</ul>'
                        "</body></html>", encoding="utf-8")
        seen = {}

        def render(found, html, pdf, deadline):
            seen["html"] = Path(html).read_text(encoding="utf-8")
            pdf.write_bytes(self.PDF.replace(b"{n}", b"1"))
            return found[0]
        code, report = self.run_main(page, render, "--labels", "sheet")
        self.assertEqual(code, 0, report)
        self.assertIn("SAVED", report)
        self.assertEqual(seen["html"], page.read_text(encoding="utf-8"))

    def test_a_marked_client_name_of_only_a_marker_word_names_nobody(self):
        for name in ("TBD", "TODO"):
            with self.subTest(name=name):
                page = self.filled(CLIENT=f"<span data-confirmed-name>{name}</span>",
                                   TITLE=f"{name} — workshop results")
                code, report = self.publish(page, topic=f"{name} results")
                self.assertEqual(code, 3, report)
                self.assertIn("REJECTED", report)
        self.assertFalse(self.out.exists(), "a report for a client called TBD reached the folder")
        skill = self.flat(self.SKILL)
        for needed in ("nothing but such a word", "On any other element the mark is refused",
                       "refused everywhere, inside a quote too"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)

    def test_the_template_is_the_bundled_one_pager_layout_with_no_second_brand_kit(self):
        import re
        self.assertTrue(self.TEMPLATE.is_file(), "the report template is missing")
        template = self.TEMPLATE.read_text(encoding="utf-8")
        references = re.findall(r"""(?:href=|src=|url\()["']\.\./adaptig-brand/([^"']+)["']""", template)
        for needed in ("fonts/fonts.css", "tokens.css", "layout/one-pager-a4.css",
                       "logo/adaptig-wordmark.png"):
            self.assertIn(needed, references)
        for reference in references:
            with self.subTest(asset=reference):
                self.assertTrue((self.BRAND / reference).is_file())
        self.assertLessEqual(sum(ref.startswith("shapes/") for ref in references), 1)
        kit = {".woff2", ".woff", ".ttf", ".otf", ".png", ".jpg", ".svg", ".css"}
        own = [path.name for path in self.SKILL.parent.rglob("*") if path.suffix.lower() in kit]
        self.assertEqual(own, [], "the report must use the bundled kit, not a second copy")
        palette = {"#f9f5ea", "#212124", "#fa5929", "#0a66db", "#30966b", "#abc9f5"}
        self.assertLessEqual(set(re.findall(r"#[0-9a-f]{6}\b", template.lower())), palette)

    def test_every_score_on_the_page_has_a_place_for_its_number_of_answers(self):
        import re
        template = self.TEMPLATE.read_text(encoding="utf-8")
        slots = set(re.findall(r"\{\{(\w+)\}\}", template))
        self.assertIn("RESPONSES", slots)
        scores = sorted(slot for slot in slots if re.fullmatch(r"SCORE_\d", slot))
        self.assertGreaterEqual(len(scores), 2)
        for score in scores:
            with self.subTest(score=score):
                self.assertIn(score + "_N", slots)
        self.assertIn("ABOUT_RESULTS", slots)
        # A quote has no slot for who said it, and nothing on the page asks for a participant.
        self.assertEqual([slot for slot in slots if "WHO" in slot or "PARTICIPANT_NAME" in slot], [])

    def test_a_filled_report_passes_the_publishers_checks(self):
        page = self.report()
        self.assertEqual(PUB["page_problems"](page), [])
        packed = PUB["inline_pack"](page)
        self.assertIn("data:font/woff2;base64,", packed)
        self.assertIn("data:image/png;base64,", packed)
        self.assertNotIn("../adaptig-brand/", packed)
        self.assertIn("{{CLIENT}}", PUB["page_problems"](self.TEMPLATE))

    def test_a_report_is_saved_only_as_one_page(self):
        page = self.report()
        code, report = self.publish(page, pages=1)
        self.assertEqual(code, 0, report)
        (saved,) = self.out.glob("Example-client-Report-*.pdf")
        self.assertIn(f"SAVED {saved}", report)
        code, report = self.publish(page, pages=2)
        self.assertEqual(code, 3, report)
        self.assertIn("REJECTED", report)
        self.assertEqual(len(list(self.out.glob("*.pdf"))), 1, "a rejected report reached the folder")

    def test_a_report_with_a_slot_left_in_it_reaches_nobody(self):
        page = self.report()
        page.write_text(page.read_text(encoding="utf-8").replace("Checked text", "{{SCORE_1_N}}", 1),
                        encoding="utf-8")
        code, report = self.publish(page)
        self.assertEqual(code, 3)
        self.assertIn("{{SCORE_1_N}}", report)
        self.assertFalse(self.out.exists())

    def test_the_skill_never_invents_a_number_and_shows_n_beside_every_score(self):
        self.assertTrue(self.SKILL.is_file(), "survey-report/SKILL.md is missing")
        self.assertTrue(self.SKILL.read_text(encoding="utf-8").startswith(
            '---\nname: "survey-report"\n'))
        skill = self.flat(self.SKILL)
        for rule in ("Never invent a number", "number of answers beside every score",
                     "A blank answer is not a zero", "response rate only when",
                     "small group", "never an average of averages",
                     "No comparison with other clients",
                     "one or several workshops", "Read every response yourself"):
            with self.subTest(rule=rule):
                self.assertIn(rule, skill)

    def test_no_participant_is_named_in_what_the_client_reads(self):
        skill = self.flat(self.SKILL)
        for rule in ("Never name a participant", "Quotes carry no name",
                     "a name inside a quote", "Take out the columns that identify a person"):
            with self.subTest(rule=rule):
                self.assertIn(rule, skill)

    def test_the_private_note_on_the_next_step_stays_in_the_chat(self):
        skill = self.flat(self.SKILL)
        for rule in ("private note", "in the chat only", "next-programme.md",
                     "No price", "Never offer again what the same team just had or already has",
                     "more Spark for other teams that asked is fine",
                     "walk them through the results"):
            with self.subTest(rule=rule):
                self.assertIn(rule, skill)
        spine = self.flat(self.SPINE)
        for part in ("Responses", "Scores", "What participants said", "What they will do next",
                     "Recommendation", "About these results", "The private note"):
            with self.subTest(part=part):
                self.assertIn(part, spine)

    def test_the_report_reuses_the_one_pager_publisher_and_sends_nothing(self):
        skill = self.flat(self.SKILL)
        for needed in ("assets/report.html", "references/report-spine.md",
                       "../explainer-one-pager/tools/publish.py", "--report",
                       "`explainer-one-pager`", "`brand-voice`", "languages.md",
                       "trainer-details.md", "Drafts and files only", "Report text first"):
            with self.subTest(needed=needed):
                self.assertIn(needed, skill)
        self.assertNotIn("--deck", skill)

    def test_the_command_and_the_steps_point_to_it(self):
        self.assertTrue(self.COMMAND.is_file(), "client-report.md is missing")
        command = self.flat(self.COMMAND)
        for needed in ("adaptig-trainer:survey-report", "never invent a number",
                       "number of answers beside every score", "private note",
                       "never name a participant", "`/adaptig-trainer:share-workshop`"):
            with self.subTest(command=needed):
                self.assertIn(needed, command)
        root = PLUGIN.parents[1]
        self.assertIn("`/adaptig-trainer:client-report`", self.flat(PLUGIN / "commands/prep-workshop.md"))
        self.assertIn("`/adaptig-trainer:client-report`", self.flat(PLUGIN / "commands/share-workshop.md"))
        self.assertIn("`/adaptig-trainer:client-report`",
                      (PLUGIN / "commands/start.md").read_text(encoding="utf-8"))
        self.assertIn("`/adaptig-trainer:client-report`", (root / "README.md").read_text(encoding="utf-8"))
        steps = runpy.run_path(str(root / "tools/build_steps.py"))
        self.assertEqual(steps["SAY"].get("client-report"), "Write the client report")
        self.assertIn("`client-report`", " ".join(steps["NOTE"].split()))
        build = runpy.run_path(str(root / "tools/build_m365.py"))
        self.assertEqual(build["FOLD"].get("client-report"), "survey-report")

    def test_a_score_needs_a_count_the_results_themselves_show(self):
        skill = self.flat(self.SKILL)
        for gone in ("the question was required", "only when the results show that every respondent answered",
                     "until the trainer gives the count for that question"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, skill)
        for needed in ("the number of answers to that question",
                       "The count must be one the results themselves show",
                       'A question marked "required" proves nothing',
                       "never use the total as a question's count",
                       "A score without one is left out of the report"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        spine = self.flat(self.SPINE)
        self.assertIn("the answers to that question, not the responses to the survey", spine)
        self.assertIn("a count the results themselves show", spine)
        command = self.flat(self.COMMAND)
        self.assertIn("the number of answers to that question", command)
        self.assertIn("a count the results themselves show", command)
        self.assertIn('"required" proves nothing', command)
        self.assertIn("as the results themselves show it", self.flat(PLUGIN.parents[1] / "README.md"))

    def test_responses_across_workshops_are_not_called_people(self):
        import re
        skill = self.flat(self.SKILL)
        for needed in ("Responses are not people",
                       "the same person may have answered after each one",
                       'call the total "responses"',
                       "only when the trainer confirms that nobody is counted twice"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        spine = self.flat(self.SPINE)
        self.assertIn('`{{RESPONSES_LABEL}}` ("responses"', spine)
        # No example on the page writes a count of people for several workshops.
        several = spine.split("## Several workshops of one client", 1)[1].split("## ", 1)[0]
        self.assertIn('labelled "responses"', several)
        self.assertNotIn("people answered", re.sub(r'never "people answered"', "", several))

    def test_a_response_rate_is_never_made_across_workshops(self):
        skill = self.flat(self.SKILL)
        for needed in ("A response rate for each workshop", "No rate for all the workshops together"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        spine = self.flat(self.SPINE)
        self.assertIn("no rate for all of them together", spine)

    def test_a_participants_own_words_with_a_marker_word_are_published(self):
        self.assertEqual(self.TEMPLATE.read_text(encoding="utf-8").count("<blockquote data-quote>"), 3)
        page = self.filled(QUOTE_1="I used AI to write a TODO list", QUOTE_2="It finally cleared my TODO.")
        self.assertEqual(PUB["page_problems"](page), [])
        code, report = self.publish(page)
        self.assertEqual(code, 0, report)
        self.assertIn("SAVED", report)
        for slot, left in (("QUOTE_1", "{{QUOTE_1}}"), ("QUOTE_1", "TBD"), ("QUOTE_1", "TODO: add a quote"),
                           ("NEXT_1", "Turn the TODO list into prompts"), ("CLIENT", "TBD Logistics")):
            with self.subTest(slot=slot, left=left):
                code, report = self.publish(self.filled(**{slot: left}))
                self.assertEqual(code, 3, report)
                self.assertIn("REJECTED", report)
        self.assertEqual(len(list(self.out.glob("*.pdf"))), 1, "a refused report reached the folder")
        skill = self.flat(self.SKILL)
        for needed in ("Never change a participant's words to get the page past the check",
                       "data-confirmed-name", "reword it"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)

    def test_a_marker_inside_a_longer_quote_is_published_and_a_placeholder_is_not(self):
        page = self.filled(QUOTE_1="I learned to put [TODO] in a prompt",
                           QUOTE_2="We swapped the lorem ipsum dolor in our mock-ups for real copy",
                           QUOTE_3="I write (TBD) where I do not know the answer yet")
        self.assertEqual(PUB["page_problems"](page), [])
        code, report = self.publish(page)
        self.assertEqual(code, 0, report)
        for left in ("[TODO]", "“TBD”.", "Lorem ipsum dolor sit amet, consectetur adipiscing elit.",
                     "TODO: add a quote", "{{QUOTE_2}}"):
            with self.subTest(left=left):
                code, report = self.publish(self.filled(QUOTE_2=left))
                self.assertEqual(code, 3, report)
        skill = self.flat(self.SKILL)
        for needed in ("only when the whole quote is a placeholder", "one or two sentences"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)

    def test_the_reports_title_and_file_name_take_the_plain_name_never_the_mark(self):
        name = "<span data-confirmed-name>TBD Logistics</span>"
        self.assertIn("<title>{{TITLE}}</title>", self.TEMPLATE.read_text(encoding="utf-8"))
        code, report = self.publish(self.filled(CLIENT=name, TITLE="TBD Logistics — workshop results"),
                                    topic="TBD Logistics results")
        self.assertEqual(code, 0, report)
        for words, topic, because in (
                (dict(CLIENT=name, TITLE=f"{name} — workshop results"), "Example client", "markup in the title"),
                (dict(TITLE="TBD Logistics — workshop results"), "Example client", "still carries TBD"),
                (dict(), "TBD Logistics results", "--topic")):
            with self.subTest(words=words, topic=topic):
                code, report = self.publish(self.filled(**words), topic=topic)
                self.assertEqual(code, 3, report)
                self.assertIn(because, report)
        self.assertEqual(len(list(self.out.glob("*.pdf"))), 1, "a refused report reached the folder")
        skill = self.flat(self.SKILL)
        for needed in ("only where the name stands in the text of the page",
                       "The title of the file and the topic you give the publisher take the plain name"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        self.assertNotIn("each time it stands on the page", skill)
        self.assertIn("never in the title", self.flat(self.TEMPLATE))

    def test_distinct_respondents_need_a_per_person_identifier_or_the_trainers_word(self):
        skill = self.flat(self.SKILL)
        for gone in ("each row carries an identifier and none repeats",
                     "how many different people the rows show"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, skill)
        for needed in ("A response ID, a row number or a timestamp is not a person",
                       "an identifier that stays the same each time one person answers",
                       "(a participant ID, an email address, a login)",
                       "or when the trainer confirms one answer per person",
                       "six submissions from three people",
                       "With neither, use no quote from that workshop"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        root = PLUGIN.parents[1]
        for path in [PLUGIN / name for name in self.QUOTE_RULES] + [root / "README.md"]:
            with self.subTest(path=path.name, parent=path.parent.name):
                text = self.flat(path)
                self.assertIn("never a response ID, a row number or a timestamp", text)
                self.assertNotIn("verified from the results", text)
        # Nothing anywhere still takes an identifier of a submission for a person.
        for path in list(PLUGIN.rglob("*.md")) + [root / "README.md"]:
            with self.subTest(path=str(path.relative_to(root))):
                text = self.flat(path)
                self.assertNotIn("each row carries an identifier", text)
                self.assertNotIn("verified from the results", text)

    QUOTE_RULES = ("skills/survey-report/SKILL.md", "skills/survey-report/references/report-spine.md",
                   "commands/client-report.md", "skills/warm-outreach/references/next-programme.md",
                   "skills/workshop-proposal/SKILL.md", "skills/linkedin-workshop-post/SKILL.md")

    def test_quotes_need_five_distinct_respondents_in_their_own_workshop(self):
        skill = self.flat(self.SKILL)
        for needed in ("Five distinct respondents, or no quotes",
                       "Five responses are not enough",
                       "or when the trainer confirms one answer per person",
                       "When it cannot be verified, or it is under five",
                       "Count each workshop on its own, never the report's total",
                       "do not show which workshop a comment came from"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        spine = self.flat(self.SPINE)
        self.assertNotIn("Quotes are not marked with their workshop", spine)
        for needed in ("applied to each workshop on its own, not to the total",
                       "Taking its label off does not make its quote safe"):
            with self.subTest(spine=needed):
                self.assertIn(needed, spine)
        root = PLUGIN.parents[1]
        for path in [PLUGIN / name for name in self.QUOTE_RULES] + [root / "README.md"]:
            with self.subTest(path=path.name, parent=path.parent.name):
                text = self.flat(path)
                self.assertIn("five distinct respondents", text)
                self.assertNotIn("fewer than five responses", text)
        # Nothing anywhere still counts forms for the quote rule.
        for path in list(PLUGIN.rglob("*.md")) + [root / "README.md"]:
            with self.subTest(path=str(path.relative_to(root))):
                self.assertNotIn("fewer than five responses", self.flat(path))

    def test_a_quote_is_screened_for_what_would_show_who_wrote_it(self):
        skill = self.flat(self.SKILL)
        for needed in ("Screen the words themselves", "a role, a shift, a team of one, a location, a project, an event",
                       "night shift", "Leave that quote out and summarise its theme",
                       "only when what is left identifies neither the writer nor the person named"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        root = PLUGIN.parents[1]
        for path in [PLUGIN / name for name in self.QUOTE_RULES] + [root / "README.md"]:
            with self.subTest(path=path.name, parent=path.parent.name):
                self.assertIn("work out who wrote it", self.flat(path))

    def test_people_and_a_response_rate_need_one_answer_per_person(self):
        skill = self.flat(self.SKILL)
        self.assertNotIn('Write "people answered" for one workshop', skill)
        for needed in ('the word is "responses" everywhere',
                       "only when the trainer confirms one answer per person",
                       "whether each person could answer only once",
                       "and confirmed one answer per person", "Never a rate over 100%",
                       "A count of forms does not show it"):
            with self.subTest(skill=needed):
                self.assertIn(needed, skill)
        spine = self.flat(self.SPINE)
        self.assertNotIn('"people answered" for one workshop', spine)
        self.assertNotIn('"people answered" only for one workshop', spine)
        for needed in ("confirmed one answer per person", '"14 responses"', "never over 100%"):
            with self.subTest(spine=needed):
                self.assertIn(needed, spine)
        command = self.flat(self.COMMAND)
        for needed in ("confirmed one answer per person", "never a rate over 100%"):
            with self.subTest(command=needed):
                self.assertIn(needed, command)
        readme = self.flat(PLUGIN.parents[1] / "README.md")
        self.assertIn("confirm that each person answered once", readme)

    def test_no_cell_of_the_report_can_push_past_the_page(self):
        import re
        template = re.sub(r"<!--.*?-->|/\*.*?\*/", "", self.TEMPLATE.read_text(encoding="utf-8"),
                          flags=re.DOTALL)
        self.assertNotIn("nowrap", template, "a cell that cannot wrap is cut off at the page edge")
        self.assertIn("overflow-wrap: anywhere", template)
        self.assertIn("table-layout: fixed", template)

    def test_without_python_the_report_falls_back_to_self_contained_html_or_text(self):
        skill = self.flat(self.SKILL)
        self.assertNotIn("No Python or no browser: hand over the publisher's HTML", skill)
        for needed in ("No browser: hand over the publisher's HTML and its message",
                       "No Python, but the app can write files",
                       "self-contained HTML", "Never hand over the scratch copy of the template",
                       "state that no branded file could be made"):
            with self.subTest(needed=needed):
                self.assertIn(needed, skill)


if __name__ == "__main__":
    unittest.main()
