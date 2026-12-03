#!/usr/bin/env python3
"""Render a page and put it where THIS user will find it.

Three shapes come out of the same publisher:

  * PDF  (default)  -- the A4 one-pager, gated on being exactly one page.
  * PNG  (--png)    -- a social post at exact pixel size, gated on the headline fitting.
  * PDF  (--deck)   -- a short client deck, one 16:9 page a slide, gated on every slide
                       fitting its page.

Works from any folder and on any surface the skill ships to:

  * Claude Code / a real computer  -> the system Downloads folder (macOS, Windows, Linux)
  * Cowork (Linux VM)              -> the current task folder or an explicit --out
  * Claude app / claude.ai sandbox -> /mnt/user-data/outputs, so the file is handed
                                      back in the conversation

The draft can live outside the plugin. Bundled brand references and approved local
assets are embedded before rendering or delivering HTML.

Usage:
    publish.py --topic "AI Agents Explained" --labels sheet,card sheet.html card.html
    publish.py --topic "..." --out /some/folder sheet.html      # override the location
    publish.py --png --topic "AI for Surgeons" cover.html
    publish.py --png --carousel --topic "..." 1.html 2.html 3.html
    publish.py --png --size 1x1 --topic "..." cover.html        # square instead of 4:5
    publish.py --deck --topic "Example Ltd" deck.html           # a client deck, 3 to 8 slides

Rendering is headless: no window appears, and nothing is opened for the user afterwards.
Every line printed is for the agent to relay: SURFACE, FOLDER, SAVED <path>.

SAVED means rendered, gated and delivered — and only that. Where no browser could be
found, or none finished in time, nothing is rendered at all, so the HTML source is handed
over under a different token, FALLBACK <path>, which an agent must never report as a
finished file, followed by one MESSAGE line to pass to the trainer as written. That copy
carries the brand pack embedded inside it, so the user can open and print it anywhere
without hunting for a folder of assets — but it is still source, still ungated.

Every shape is GATED, and a page that fails its gate reaches nobody. A PDF that is not
exactly one page, a social page whose headline ran past the type floor, and a deck
whose slides are not each exactly one page (a hidden slide, a slide taller than its
page, a slide with something wider than itself: the slide check finds each one by
itself, see DECK_GUARD) are all REJECTED and kept beside the source HTML for inspection;
the exit code is 3 and the user's folder is untouched. A page that still carries a
template slot ({{HEADLINE}}) or review wording ("ready for your review", "draft
material", "unconfirmed", "TBD", "TODO", "lorem ipsum") is REJECTED before any
rendering: that belongs in the chat reply, never on the page. The words are refused
wherever they stand in the page's own text, a title, a byline and a schedule cell
included; nothing is guessed from the words around them. Two elements are read
differently, and only when they are marked: a quotation (data-quote) is somebody's own
words and is refused only when it was never filled in, and a client's name that the
trainer has confirmed (data-confirmed-name) may hold such a word. See page_problems.

Rendering fails fast. Each browser launch gets ATTEMPT_SECONDS and the whole run
TOTAL_SECONDS; a browser that hangs is skipped, the next one found is tried, and when
none works the HTML is handed over with a print-it-yourself MESSAGE (exit 2).
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import datetime as dt
import html as html_parser
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator, Sequence
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

# The two shapes the user picks between: a compact information sheet, or a visually
# relaxed info card. The label goes in the filename so someone holding both can tell
# them apart without opening either.
VERSION_LABELS = {"sheet": "Sheet", "card": "Card"}

# Social sizes, in the words a person uses for them. 4:5 is the default everywhere;
# 1:1 exists only because someone asked for a square.
SIZES = {"4x5": (1080, 1350), "1x1": (1080, 1080)}

# A client deck is short: fewer than three slides is a one-pager, more than eight is a
# presentation nobody asked for. Each slide is one <section class="slide"> in the HTML.
DECK_SLIDES = (3, 8)

# A deck is saved only when every slide is exactly one page, and that is decided slide by
# slide, not by adding pages up: a total hides a slide that spilled onto a second page
# beside a slide that was hidden. So the deck is printed with this check added to the
# copy that goes to the browser, never to a file that is handed over. For each
# <section class="slide"> it asks: is it shown, is its box exactly one page, and is
# everything on it inside that box (the footer, a fixed strip, included)? It fails
# closed. Until the script has run and found every slide in order, the copy carries
# DECK_FAIL_PAGES more pages, which is more than a deck can have slides, so no missing
# page elsewhere can bring the total back to the number of slides. The first of those
# pages names each slide and what is wrong with it.
DECK_PAGE = (1280, 720)
DECK_FAIL_PAGES = DECK_SLIDES[1] + 2
DECK_GUARD = """
<style>
body::after { content: "The slide check did not run, so this deck cannot be saved.";
  display: block; box-sizing: border-box; break-before: page; page-break-before: always;
  height: %(fail)dpx; padding: 40px; white-space: pre-line; font: 24px/1.4 sans-serif; }
body[data-width="ok"]::after { content: none; display: none; }
body[data-width="wide"]::after { content: attr(data-wide); }
</style>
<script>
(function () {
  var PAGE_W = %(width)d, PAGE_H = %(height)d;
  function check() {
    var bad = [];
    var slides = document.querySelectorAll("section.slide");
    for (var i = 0; i < slides.length; i++) {
      var name = "Slide " + (i + 1);
      var style = window.getComputedStyle(slides[i]);
      var box = slides[i].getBoundingClientRect();
      if (style.display === "none" || style.visibility !== "visible" ||
          parseFloat(style.opacity) === 0 || (!box.width && !box.height)) {
        bad.push(name + " is hidden: delete a slide the deck does not need.");
        continue;
      }
      if (box.height > PAGE_H + 1) {
        bad.push(name + " holds too much: it is taller than one page.");
        continue;
      }
      if (box.height < PAGE_H - 1 || Math.abs(box.width - PAGE_W) > 1) {
        bad.push(name + " is not the size of one page.");
        continue;
      }
      var parts = slides[i].querySelectorAll("*");
      for (var j = 0; j < parts.length; j++) {
        var part = parts[j];
        if (part.closest(".art")) continue;  // the shape is cropped at the edge on purpose
        var rect = part.getBoundingClientRect();
        if (!rect.width && !rect.height) continue;
        var outside = rect.right > box.right + 1 || rect.left < box.left - 1 ||
                      rect.bottom > box.bottom + 1;
        var spills = part.clientWidth > 0 && part.scrollWidth > part.clientWidth + 1;
        var overfull = part.classList.contains("foot") &&
                       part.scrollHeight > part.clientHeight + 1;
        if (outside || spills || overfull) {
          bad.push(name + ": something is wider than the slide, or the footer holds too much.");
          break;
        }
      }
    }
    if (bad.length) {
      document.body.setAttribute("data-wide", bad.join("\\n"));
      document.body.setAttribute("data-width", "wide");
    } else {
      document.body.setAttribute("data-width", "ok");
    }
  }
  window.addEventListener("load", function () {
    check();  // a verdict before the print, then again once the fonts are in
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(check);
  });
})();
</script>
""" % {"fail": DECK_FAIL_PAGES * DECK_PAGE[1], "width": DECK_PAGE[0], "height": DECK_PAGE[1]}
# Long enough for the embedded fonts to load and the check to measure again.
DECK_SETTLE = "--virtual-time-budget=3000"

WINDOWS_DOWNLOADS_GUID = "{374DE290-123F-4565-9164-39C4925E467B}"

# The brand pack sits beside tools/ in both layouts we ship:
#   plugin:  <plugin>/tools/publish.py  +  <plugin>/adaptig-brand/
#   zip:     <skill>/tools/publish.py   +  <skill>/adaptig-brand/
BRAND_DIR = Path(__file__).resolve().parent.parent / "adaptig-brand"

BROWSERS = {
    "Darwin": [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ],
    "Windows": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        # Edge ships with Windows, so this path is the reason the skill works on a
        # machine where nothing has been installed.
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    ],
    "Linux": [],  # resolved from PATH below
}
LINUX_BROWSER_NAMES = ["google-chrome", "google-chrome-stable", "chromium",
                       "chromium-browser", "microsoft-edge", "brave-browser", "msedge"]

# A headless print of one A4 page takes a few seconds. Brave on macOS was seen sitting on
# one for six minutes (180 s x 2 attempts) and then failing with no file at all, so every
# launch is capped and the whole run has a budget well under a minute. A browser that
# hangs is not retried: the next browser found is tried instead, and when none works the
# HTML is handed over with a message telling the trainer how to print it themselves.
ATTEMPT_SECONDS = 20
TOTAL_SECONDS = 55
MIN_ATTEMPT_SECONDS = 4

# Left in a page, these reach the client. Slots and review status belong in the chat
# reply to the trainer.
_SLOT = re.compile(r"\{\{\s*[A-Za-z0-9_]+\s*\}\}")
_PHRASES = (r"ready for your review|review before use|\bdraft material\b|"
            r"\b(?:priced|scope|unpriced) draft\b|not approved (?:adaptig )?curriculum|"
            r"供審閱|草稿版|供审阅")
# In the page's own text these are refused wherever they stand. "TBD", "TODO" and "lorem
# ipsum" are ordinary words too, but nothing here guesses from the words around them
# whether one is a placeholder: "Venue: TBD with the client" reads like a sentence and
# is an unfilled venue. A trainer whose own line needs such a word rewords it.
_REVIEW_WORDING = re.compile(rf"{_PHRASES}|lorem ipsum|\b(?:TBD|TODO)\b", re.IGNORECASE)
_PHRASE = re.compile(_PHRASES, re.IGNORECASE)
_STATUS = r"unconfirmed|not supplied|not confirmed|to be confirmed|待確認|未確認|待定|待确认|未确认"
_STATUS_LINE = re.compile(
    rf"^\s*(?:{_STATUS})[.。\s]*$|[—–(:（：]\s*(?:{_STATUS})\s*[)）]?[.。\s]*$",
    re.IGNORECASE,
)
_STATUS_WORD = re.compile(_STATUS, re.IGNORECASE)

# Two elements are read differently, and only when the page marks them.
#   data-quote            somebody's own words, as the template marks them. A participant
#                         writes "I used AI for my TODO list", and a quote is never
#                         reworded for this check. It is refused only when it was never
#                         filled in: see _QUOTE_EMPTY.
#   data-confirmed-name   the client's name, set by the skill only when the trainer has
#                         confirmed a name that holds such a word ("TBD Logistics").
QUOTE_MARK = "data-quote"
NAME_MARK = "data-confirmed-name"
NAME_LENGTH = 60
_WORD = r"(?:TBD|TODO)"
_ORDER = r"(?:add|insert|fill|confirm|check|replace|write|update|verify|ask|get|find|decide|remove|fix)"
# A marker that is not part of a longer sentence somebody said: the marker and nothing
# else, a marker as a label ("TODO: add a quote", "[TBD]"), an order to whoever fills the
# page in ("TODO add a quote"), or filler text. Each pattern has one group: the marker.
_QUOTE_EMPTY = [re.compile(pattern, re.IGNORECASE) for pattern in (
    rf"^\W*({_WORD})\W*$",
    rf"^\W*({_WORD})\s*[:：]",
    rf"[\[(（【]\s*({_WORD})\s*(?:[:：][^\])）】]*)?[\])）】]",
    rf"^\W*(TODO)\s+{_ORDER}\b",
    r"^\W*(lorem ipsum)\W*$",
    r"(lorem ipsum) dolor",
)]
_OPEN_TAG = re.compile(r"""<(\w+)((?:\s+[\w:.-]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'>]+))?)*)\s*/?>""")
_ATTRIBUTE = re.compile(r"""([\w:.-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?""")
_BLOCK_TAG = re.compile(r"</?(?:address|article|div|h[1-6]|li|p|td|th|dt|dd|section|br)\b[^>]*>",
                        re.IGNORECASE)
_LANG = re.compile(r"""<html\b[^>]*\blang\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_BODY_CLASS = re.compile(r"""<body\b[^>]*\bclass\s*=\s*["']([^"']*)["']""", re.IGNORECASE)
_SESSIONS = Path("/sessions")
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_NON_TEXT = re.compile(r"<(script|style)\b.*?</\1\s*>", re.DOTALL | re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")
_SLIDE = re.compile(r"""<section\b[^>]*\bclass\s*=\s*["'](?:[^"']*\s)?slide(?:\s[^"']*)?["']""",
                    re.IGNORECASE)


class BrowserFailed(RuntimeError):
    """No usable PDF or PNG came out of a browser in the time allowed."""


# ---- Where the file goes -------------------------------------------------------------

def downloads_dir() -> Path:
    """The system Downloads folder, honouring a relocated one where we can read it."""
    system = platform.system()

    if system == "Windows":
        try:
            import winreg  # type: ignore[import-not-found]  # Windows-only

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as key:
                raw, _ = winreg.QueryValueEx(key, WINDOWS_DOWNLOADS_GUID)
            # The registry value is stored unexpanded, e.g. %USERPROFILE%\Downloads.
            path = Path(os.path.expandvars(raw))
            if path.parent.exists():
                path.mkdir(parents=True, exist_ok=True)
                return path
        except Exception:
            pass  # relocated-folder lookup failed; fall through to the default

    elif system == "Linux":
        xdg = shutil.which("xdg-user-dir")
        if xdg:
            try:
                out = subprocess.run([xdg, "DOWNLOAD"], capture_output=True,
                                     text=True, timeout=10).stdout.strip()
                if out and out != str(Path.home()):
                    path = Path(out)
                    path.mkdir(parents=True, exist_ok=True)
                    return path
            except Exception:
                pass

    path = Path.home() / "Downloads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def cowork_folder(sources: list[Path]) -> Path | None:
    """Match the source or cwd to the task mount. Never choose an unrelated mount."""
    mounts = [folder.resolve() for mnt in _SESSIONS.glob("*/mnt")
              for folder in mnt.iterdir() if folder.is_dir()]
    matches = {mount for source in sources for mount in mounts
               if source.resolve().is_relative_to(mount)}
    if not matches:
        cwd = Path.cwd().resolve()
        matches = {mount for mount in mounts if cwd.is_relative_to(mount)}
    return next(iter(matches)) if len(matches) == 1 else None


def output_dir(explicit: str | None, sources: list[Path]) -> tuple[Path, str]:
    """Return the destination and a truthful handover label."""
    override = explicit or os.environ.get("ADAPTIG_OUTPUT_DIR")
    if override:
        path = Path(override).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path, "explicit"

    if _SESSIONS.is_dir():
        mount = cowork_folder(sources)
        if mount is None:
            raise ValueError("Choose the output folder for this Cowork task with --out.")
        return mount, "cowork-folder"

    sandbox_out = Path("/mnt/user-data/outputs")
    if sandbox_out.is_dir():
        return sandbox_out, "claude-app"
    return downloads_dir(), "downloads"


def windows_browsers() -> list[str]:
    """Look in system and per-user install roots, including relocated Program Files."""
    apps = ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe",
            "BraveSoftware/Brave-Browser/Application/brave.exe",
            "Chromium/Application/chrome.exe")
    return [str(Path(root) / app)
            for var in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")
            if (root := os.environ.get(var)) for app in apps]


# ---- Rendering -----------------------------------------------------------------------

def find_browsers() -> list[str]:
    """Every Chromium-family browser we can drive headless, in order of preference."""
    found: list[str] = []
    system = platform.system()
    candidates = BROWSERS.get(system, [])
    if system == "Windows":
        candidates = windows_browsers() + candidates
    for candidate in candidates:
        if Path(candidate).exists() and candidate not in found:
            found.append(candidate)
    for name in LINUX_BROWSER_NAMES + (["chrome", "brave"] if system == "Windows" else []):
        path = shutil.which(name)
        if path and path not in found:
            found.append(path)
    return found


def find_browser() -> str | None:
    """The preferred browser, or None."""
    browsers = find_browsers()
    return browsers[0] if browsers else None


def _attributes(tag: re.Match) -> dict[str, str]:
    """The attributes of an opening tag, names in lower case."""
    return {m.group(1).lower(): m.group(2) or m.group(3) or m.group(4) or ""
            for m in _ATTRIBUTE.finditer(tag.group(2))}


def _lift(markup: str, mark: str, into: list[str]) -> str:
    """Take every element that carries the attribute `mark` out of the markup.

    What each one holds is added to `into`, and a line break is left in its place. The
    attribute has to be on the tag itself: the same letters in a class or in the text
    mark nothing.
    """
    out, position = [], 0
    for tag in _OPEN_TAG.finditer(markup):
        if tag.start() < position or mark not in _attributes(tag):
            continue
        close = re.compile(rf"</{re.escape(tag.group(1))}\s*>", re.IGNORECASE).search(markup, tag.end())
        if close is None:
            continue
        into.append(markup[tag.end():close.start()])
        out.append(markup[position:tag.start()] + "<br>")
        position = close.end()
    return "".join(out) + markup[position:]


def _lines(markup: str) -> list[str]:
    """The visible text of some markup, one string for each block of it."""
    return [html_parser.unescape(_TAG.sub("", block)) for block in _BLOCK_TAG.split(markup)]


def _markers(line: str, patterns: list[re.Pattern]) -> list[str]:
    return [m.group(1) for pattern in patterns for m in pattern.finditer(line)]


def _only_wording(line: str) -> list[str]:
    """Review wording that is all a line holds: a quotation that is only "Draft material"."""
    wording = [m.group(0).strip() for pattern in (_PHRASE, _STATUS_WORD)
               for m in pattern.finditer(line)]
    rest = _STATUS_WORD.sub("", _PHRASE.sub("", line))
    return wording if wording and not re.search(r"\w", rest) else []


def page_problems(html: Path) -> list[str]:
    """Template slots, review wording or placeholders left in the page's visible text.

    A slot is refused wherever it is. In the page's own text, review wording and the
    marker words are refused wherever they stand (_REVIEW_WORDING): a title, a byline
    and a schedule cell included. Two marked elements are read differently:

    - a quotation (QUOTE_MARK) is somebody's own words. A marker word inside a longer
      sentence stays. The quote is refused when it was never filled in: a slot, a
      marker and nothing else, a marker as a label or an order, filler text, or review
      wording and nothing else.
    - a confirmed client name (NAME_MARK) may hold a marker word. It is one short name,
      the same wherever it stands, and never a label, a note or a sentence.
    """
    try:
        text = html.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    text = _COMMENT.sub(" ", text)
    found = [m.group(0) for m in _SLOT.finditer(text)]
    visible = _NON_TEXT.sub(" ", text)
    names: list[str] = []
    quotes: list[str] = []
    visible = _lift(_lift(visible, NAME_MARK, names), QUOTE_MARK, quotes)
    for line in _lines(visible):
        found.extend(m.group(0).strip() for m in _REVIEW_WORDING.finditer(line))
        found.extend(m.group(0).strip() for m in _STATUS_LINE.finditer(line))
    for quote in quotes:
        for line in _lines(quote):
            found.extend(_markers(line, _QUOTE_EMPTY))
            found.extend(_only_wording(line))
    plain = [" ".join(html_parser.unescape(_TAG.sub("", name)).split()) for name in names]
    for name, written in zip(names, plain):
        found.extend(m.group(0).strip() for m in _PHRASE.finditer(written))
        found.extend(m.group(0).strip() for m in _STATUS_LINE.finditer(written))
        found.extend(_markers(written, _QUOTE_EMPTY[1:]))
        if _BLOCK_TAG.search(name) or len(written) > NAME_LENGTH or re.search(r"[:：]", written):
            found.append(f"{NAME_MARK} on more than a name")
    if len({written.casefold() for written in plain}) > 1:
        found.append(f"{NAME_MARK} on more than one name")
    return sorted(set(found))


_SECTION = re.compile(r"<section\b[^>]*>", re.IGNORECASE)


def hidden_slides(html: Path) -> list[int]:
    """The numbers of the slides the source itself hides: `hidden`, or a style that does.

    A slide the deck does not need is deleted. A hidden one would still be counted, and
    the check in the browser refuses any way of hiding it; this one names it at once.
    """
    text = _COMMENT.sub(" ", html.read_text(encoding="utf-8", errors="replace"))
    hidden, number = [], 0
    for section in _SECTION.finditer(text):
        tag = _OPEN_TAG.fullmatch(section.group(0))
        attributes = _attributes(tag) if tag else {}
        if "slide" not in attributes.get("class", "").split():
            continue
        number += 1
        style = attributes.get("style", "").lower()
        if "hidden" in attributes or re.search(r"display\s*:\s*none|visibility\s*:\s*hidden", style):
            hidden.append(number)
    return hidden


def slide_count(html: Path) -> int:
    """How many slides a deck has: its <section class="slide"> elements, comments aside."""
    text = _COMMENT.sub(" ", html.read_text(encoding="utf-8", errors="replace"))
    return len(_SLIDE.findall(text))


def slug(text: str) -> str:
    """Filename-safe, human-readable, hyphen-separated. Keeps the words legible."""
    cleaned = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE).strip()
    cleaned = re.sub(r"[\s_]+", "-", cleaned)
    return re.sub(r"-{2,}", "-", cleaned).strip("-") or "One-Pager"


def target_path(folder: Path, topic: str, label: str, stamp: str, suffix: str = ".pdf") -> Path:
    """<Topic>-<Sheet|Card>-<YYYYMMDD>.pdf, never silently overwriting.

    BOTH parts go through slug(). The label reaches this function from the model via
    --labels, so an unslugged one carries `/` and `..` straight into the path and the
    file lands outside the folder the user was told about.
    """
    base = f"{slug(topic)}-{slug(label)}-{stamp}"
    path = folder / f"{base}{suffix}"
    n = 2
    while path.exists():
        path = folder / f"{base}-{n}{suffix}"
        n += 1
    return path


@contextlib.contextmanager
def prepared_html(html: Path, photos: list[Path], guard: str = "") -> Iterator[Path]:
    """Render the same portable page that is used for HTML fallback.

    `guard` is markup for the browser's copy only (see DECK_GUARD). It goes in just
    before the closing body tag and never into a file that is handed over.
    """
    text = inline_pack(html, photos)
    if guard:
        end = text.lower().rfind("</body>")
        text = text + guard if end < 0 else text[:end] + guard + text[end:]
    handle, name = tempfile.mkstemp(dir=html.parent, suffix=".html",
                                    prefix=f"{html.stem}.__publish__-")
    tmp = Path(name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(text)
        yield tmp
    finally:
        tmp.unlink(missing_ok=True)


# ---- The no-browser hand-off ---------------------------------------------------------
#
# Rendering needs a browser. Where there is none the HTML itself is handed over, and it
# has to be a file the user can actually open, print or screenshot — on its own, wherever
# it lands. Copying the pack next to it does not achieve that: the templates link
# `../adaptig-brand/...`, so a pack sitting *beside* the HTML in Downloads is one folder
# off, and it would drop 5.9 MB — 4.9 MB of it shapes the page never uses — into the
# user's folder on every run. Rewriting the links to absolute `file://` paths is worse
# again: it works only on this machine and prints the home directory into a file the user
# may forward. So the assets the page actually references are embedded in it. A one-pager
# comes out around 700 KB and a social page around 500 KB — one file, no folder to keep
# it next to, and it survives being emailed.

_MIME = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp", ".avif": "image/avif",
    ".svg": "image/svg+xml", ".ico": "image/x-icon",
    ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf",
    ".otf": "font/otf", ".css": "text/css", ".js": "text/javascript",
}

# A guard, not a budget: every brand asset is well under this. It stops one oversized
# reference — a phone photo the agent copied in beside its HTML — from turning the
# hand-off into a file too big to mail.
INLINE_MAX_BYTES = 4 * 1024 * 1024

_SCHEME = re.compile(r"^(?:[a-zA-Z][\w+.\-]*:|//|#)")
_BRAND_SEGMENT = re.compile(r"^(?:\.\.?/)*adaptig-brand/")
_LINK_TAG = re.compile(r"""<link\b[^>]*\brel\s*=\s*["']?stylesheet["']?[^>]*>""",
                       re.IGNORECASE)
_SCRIPT_TAG = re.compile(
    r"""<script\b[^>]*\bsrc\s*=\s*["']([^"']+)["'][^>]*>\s*</script\s*>""",
    re.IGNORECASE)
_HREF_VALUE = re.compile(r"""\bhref\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_URL_REF = re.compile(r"""(url\(\s*["']?)([^"')]+)(["']?\s*\))""", re.IGNORECASE)
_CSS_IMPORT = re.compile(
    r"""@import\s+(?:url\(\s*)?["']?([^"')\s;]+)["']?\s*\)?\s*;""", re.IGNORECASE)


_PHOTO_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif"}
_IMAGE_TYPES = _PHOTO_TYPES | {".svg", ".ico"}
_CSS_ASSET_TYPES = _IMAGE_TYPES | {".woff2", ".woff", ".ttf", ".otf"}
_SRC_REF = re.compile(r"""(\bsrc\s*=\s*["'])([^"']+)(["'])""", re.IGNORECASE)


def _asset(ref: str, base: Path, draft: Path, allowed: set[str],
           photos: dict[str, Path]) -> Path | None:
    """Resolve local references within the approved roots or an explicitly named photo."""
    ref = ref.strip()
    if ref.lower().startswith("data:") or ref.startswith("#"):
        return None
    if ref.lower().startswith("file:") and ref not in photos and photos:
        uri = urlsplit(ref)
        if not uri.netloc:
            ref = Path(url2pathname(uri.path)).resolve().as_uri()
    if ref in photos and photos[ref].suffix.lower() in allowed:
        resolved = photos[ref]
    else:
        if _SCHEME.match(ref):
            raise ValueError("use bundled or draft assets, or pass an approved local image with --photo")
        clean = unquote(ref.split("#", 1)[0].split("?", 1)[0])
        brand = _BRAND_SEGMENT.match(clean)
        if brand:
            root = BRAND_DIR.resolve()
            candidate = root / clean[brand.end():]
        else:
            root = BRAND_DIR.resolve() if base.is_relative_to(BRAND_DIR.resolve()) else draft
            candidate = base / clean
        resolved = candidate.resolve()
        if not resolved.is_relative_to(root):
            raise ValueError("asset is outside the brand pack or draft folder")
    if resolved.suffix.lower() not in allowed:
        raise ValueError("unsupported local asset type")
    if not resolved.is_file() or resolved.stat().st_size > INLINE_MAX_BYTES:
        raise ValueError("asset is missing or too large to embed (limit 4 MB per asset)")
    return resolved


def _data_uri(path: Path) -> str:
    return f"data:{_MIME[path.suffix.lower()]};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def inline_pack(html: Path, approved_photos: Sequence[Path] = ()) -> str:
    """Embed portable assets. Never copy an unresolved local path into a handover."""
    if not BRAND_DIR.is_dir():
        raise ValueError("the plugin is missing its bundled brand pack")
    text = html.read_text(encoding="utf-8")
    draft = html.resolve().parent
    photos = {}
    for path in approved_photos:
        path = path.resolve()
        if path.suffix.lower() not in _PHOTO_TYPES:
            raise ValueError("--photo requires a PNG, JPEG, GIF, WebP or AVIF image")
        photos[path.as_uri()] = path

    def inline_urls(content: str, base: Path) -> str:
        def url(match: re.Match[str]) -> str:
            target = _asset(match.group(2), base, draft, _CSS_ASSET_TYPES, photos)
            return f'url("{_data_uri(target)}")' if target else match.group(0)
        return _URL_REF.sub(url, content)

    def inline_css(content: str, base: Path, depth: int = 0) -> str:
        def imported(match: re.Match[str]) -> str:
            if depth >= 4:
                raise ValueError("stylesheet imports exceed four levels")
            target = _asset(match.group(1), base, draft, {".css"}, {})
            if target is None:
                raise ValueError("stylesheet imports must refer to a local CSS file")
            return inline_css(target.read_text(encoding="utf-8"), target.parent, depth + 1)
        return _CSS_IMPORT.sub(imported, inline_urls_except_imports(content, base))

    def inline_urls_except_imports(content: str, base: Path) -> str:
        # The CSS import's URL names a stylesheet, not a font or an image.
        parts = []
        cursor = 0
        for match in _CSS_IMPORT.finditer(content):
            parts.extend((inline_urls(content[cursor:match.start()], base), match.group(0)))
            cursor = match.end()
        return "".join(parts) + inline_urls(content[cursor:], base)

    def stylesheet(match: re.Match[str]) -> str:
        href = _HREF_VALUE.search(match.group(0))
        target = _asset(href.group(1), draft, draft, {".css"}, {}) if href else None
        if target is None:
            return match.group(0)
        css = inline_css(target.read_text(encoding="utf-8"), target.parent)
        return f"<style>\n{css}\n</style>"

    def script(match: re.Match[str]) -> str:
        target = _asset(match.group(1), draft, draft, {".js"}, {})
        if target is None:
            return match.group(0)
        code = target.read_text(encoding="utf-8")
        return "<script>\n" + re.sub(r"</script", lambda m: "<\\/" + m.group(0)[2:],
                                     code, flags=re.IGNORECASE) + "\n</script>"

    def attribute(match: re.Match[str]) -> str:
        target = _asset(match.group(2), draft, draft, _IMAGE_TYPES, photos)
        return match.group(1) + _data_uri(target) + match.group(3) if target else match.group(0)

    text = _LINK_TAG.sub(stylesheet, text)
    text = _SCRIPT_TAG.sub(script, text)
    text = _SRC_REF.sub(attribute, text)
    text = inline_css(text, draft)
    # Reject leftover file URLs in links and unsupported resource attributes such as srcset.
    if re.search(r"""file:\s*[/\\]""", html_parser.unescape(text), re.IGNORECASE):
        raise ValueError("a local file URL is still present; use --photo for an approved image")
    return text


def write_new_text(folder: Path, topic: str, label: str, stamp: str,
                   suffix: str, text: str) -> Path:
    """Write `text` to a file this call creates, never to one that was already there.

    target_path picks a free name, but a name that is free when it is checked can be
    taken by the time it is written. Opening "x" is the check and the write in one step;
    a lost race just takes the next name.
    """
    for _ in range(5):
        dest = target_path(folder, topic, label, stamp, suffix=suffix)
        try:
            with open(dest, "x", encoding="utf-8") as out:
                out.write(text)
            return dest
        except FileExistsError:
            continue
    raise RuntimeError(f"could not find a free filename in {folder}")


def _sandbox_flags() -> list[str]:
    """--no-sandbox only where Chrome refuses to start without it.

    That is running as root, which happens in a container and essentially nowhere else.
    On a normal account the flag buys nothing and turns off the renderer sandbox while
    we point the browser at model-authored HTML.
    """
    euid = getattr(os, "geteuid", None)  # absent on Windows
    return ["--no-sandbox"] if euid is not None and euid() == 0 else []


def _stop(proc: subprocess.Popen) -> None:
    """Kill the browser and the helper processes it started (its own process group)."""
    if proc.poll() is None:
        try:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=3, check=True)
        except (OSError, subprocess.SubprocessError):
            with contextlib.suppress(OSError):
                proc.kill()


def _pdf_finished(pdf: Path, last_size: list[int]) -> bool:
    """A complete PDF whose size has stopped changing: some builds write it and then
    never exit, and the file is all we asked for."""
    try:
        size = pdf.stat().st_size
        if size <= 0 or size != last_size[0]:
            last_size[0] = size
            return False
        with pdf.open("rb") as stream:
            stream.seek(max(0, size - 1024))
            return b"%%EOF" in stream.read()
    except OSError:
        return False


def _browser_run(browser: str, flags: list[str], timeout: float,
                 finished_pdf: Path | None = None) -> subprocess.CompletedProcess:
    """One headless launch, in a profile directory of its own, hard-capped at `timeout`.

    Chrome serialises on its default profile's SingletonLock, so a second launch that
    reuses that profile blocks until the first lets go — the documented macOS hang of
    1 Sep 2026 (180 s). A fresh --user-data-dir per invocation removes the contention
    outright; it is deleted when the run returns. The browser runs in its own process
    group so a hung run is killed with every helper it spawned.
    """
    profile = tempfile.mkdtemp(prefix="adaptig-chrome-")
    try:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
               "--no-default-browser-check", *_sandbox_flags(),
               f"--user-data-dir={profile}", *flags]
        extra = {"start_new_session": True} if os.name == "posix" else {}
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                encoding="utf-8", errors="replace", **extra)
        stop_at = time.monotonic() + timeout
        last_size = [-1]
        try:
            while True:
                try:
                    out, err = proc.communicate(timeout=0.25)
                    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)
                except subprocess.TimeoutExpired:
                    pass
                if finished_pdf is not None and _pdf_finished(finished_pdf, last_size):
                    _stop(proc)
                    return subprocess.CompletedProcess(cmd, 0, "", "")
                if time.monotonic() >= stop_at:
                    raise subprocess.TimeoutExpired(cmd, timeout)
        finally:
            if proc.returncode is None:
                _stop(proc)
                with contextlib.suppress(subprocess.TimeoutExpired, OSError, ValueError):
                    proc.communicate(timeout=3)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def _seconds_left(deadline: float) -> float:
    return deadline - time.monotonic()


def _launch(browser: str, flags: list[str], produces: Path, what: str, deadline: float,
            finished_pdf: Path | None = None) -> subprocess.CompletedProcess:
    """One capped attempt. A hang is not retried on the same browser: it hangs again.

    A hung run can leave a truncated file behind, so the artefact it was asked for is
    removed — otherwise the caller's `exists()` check passes on a half-written file.
    """
    budget = min(ATTEMPT_SECONDS, _seconds_left(deadline))
    if budget < MIN_ATTEMPT_SECONDS:
        raise BrowserFailed(f"no time left to try {Path(browser).name}")
    try:
        return _browser_run(browser, flags, budget, finished_pdf)
    except subprocess.TimeoutExpired:
        produces.unlink(missing_ok=True)
        raise BrowserFailed(f"{Path(browser).name} did not finish {what} "
                            f"within {budget:.0f} s") from None
    except OSError as error:
        produces.unlink(missing_ok=True)
        raise BrowserFailed(f"{Path(browser).name} could not start: {error}") from None


def render(browser: str, html: Path, pdf: Path, deadline: float | None = None,
           settle: bool = False) -> None:
    deadline = deadline if deadline is not None else time.monotonic() + TOTAL_SECONDS
    flags = ["--no-pdf-header-footer", f"--print-to-pdf={pdf}", html.resolve().as_uri()]
    if settle:
        flags.insert(0, DECK_SETTLE)
    proc = _launch(browser, flags, pdf, "printing the PDF", deadline, finished_pdf=pdf)
    if not pdf.exists() and _seconds_left(deadline) >= MIN_ATTEMPT_SECONDS:
        # Older builds spell the header flag differently; retry once before failing.
        flags[flags.index("--no-pdf-header-footer")] = "--print-to-pdf-no-header"
        proc = _launch(browser, flags, pdf, "printing the PDF", deadline, finished_pdf=pdf)
    if not pdf.exists():
        raise BrowserFailed(f"{Path(browser).name} produced no PDF: "
                            f"{(proc.stderr or proc.stdout or '').strip()[:300]}")


def render_any(browsers: list[str], html: Path, pdf: Path, deadline: float,
               settle: bool = False) -> str:
    """Print with the first browser that works inside the budget; return which one.

    `settle` lets the page finish loading its fonts and running its script before the
    print; only a deck asks for it.
    """
    reasons = []
    for browser in browsers:
        if _seconds_left(deadline) < MIN_ATTEMPT_SECONDS:
            reasons.append("the time budget ran out")
            break
        try:
            render(browser, html, pdf, deadline, settle)
            return browser
        except BrowserFailed as error:
            pdf.unlink(missing_ok=True)
            reasons.append(str(error))
    raise BrowserFailed("; ".join(reasons) or "no browser to try")


def page_count(pdf: Path) -> int:
    """Read the page tree's /Count when it is visible; fall back to counting page objects."""
    data = pdf.read_bytes()
    counts = [int(c) for c in re.findall(rb"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)", data)]
    counts += [int(c) for c in re.findall(rb"/Count\s+(\d+)[^>]*?/Type\s*/Pages\b", data)]
    if counts:
        return max(counts)
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", data))


# ---- Screenshots ---------------------------------------------------------------------

def png_size(png: Path) -> tuple[int, int]:
    """(width, height) from the PNG header. No image library: the IHDR chunk puts both
    as big-endian 32-bit integers at bytes 16..24, and every PNG starts that way."""
    header = png.read_bytes()[:24]
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"{png.name} is not a PNG")
    return (int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big"))


def _shot_flags(width: int, height: int) -> list[str]:
    """The flags specific to a screenshot pass. The headless/sandbox/profile flags come
    from _browser_run, so the screenshot and the DOM dump are taken of the same page, at
    the same size, after the same settling time."""
    return [
        "--hide-scrollbars",
        "--force-device-scale-factor=1",
        f"--window-size={width},{height}",
        # Long enough for the webfonts to load and fit.js to finish measuring.
        "--virtual-time-budget=3000",
    ]


def screenshot(browser: str, html: Path, png: Path, width: int, height: int,
               deadline: float | None = None) -> str:
    """Screenshot the page at exact size AND return its serialised DOM from the SAME
    browser run (--screenshot and --dump-dom together), so the marks fit.js leaves on
    <body> describe the very render that was captured. One run, not two, because the
    PNG-size assertion below is the load-bearing check and must apply to the DOM it is
    read alongside."""
    flags = [*_shot_flags(width, height), f"--screenshot={png}", "--dump-dom",
             html.resolve().as_uri()]
    deadline = deadline if deadline is not None else time.monotonic() + TOTAL_SECONDS
    proc = _launch(browser, flags, png, "taking the screenshot", deadline)
    dom = proc.stdout or ""
    if not png.exists():
        raise BrowserFailed(f"{Path(browser).name} produced no PNG: "
                           f"{(proc.stderr or proc.stdout or '').strip()[:400]}")
    got = png_size(png)
    if got != (width, height):
        raise RuntimeError(f"{html.name} rendered at {got[0]}x{got[1]}, not "
                           f"{width}x{height} — the template's page box was changed, or "
                           f"the browser ignored --window-size")
    return dom


_FIT_DONE = re.compile(r"""<body[^>]*\bdata-fit\s*=\s*["']done["']""", re.IGNORECASE)
_OVERFLOW = re.compile(r"""<body[^>]*\bdata-overflow\s*=\s*["']1["']""", re.IGNORECASE)


def fit_failure(dom: str, force: bool = False) -> str | None:
    """Why this page must not be delivered, or None if it may be.

    Two different failures, and telling them apart is the point. `data-fit="done"`
    missing means fit.js never ran at all — a fonts or script problem, and the headline
    was never measured. `data-overflow="1"` means it was measured and did not fit even
    at the type floor, which is a word count problem and nothing else.
    """
    if not _FIT_DONE.search(dom):
        return ("fit.js never ran, so the headline was never measured — check that the "
                "template's links to the brand pack are intact")
    if _OVERFLOW.search(dom) and not force:
        return ("headline did not fit — cut words, never the type, then run again")
    return None


def carousel_pdf(browser: str, pages: list[Path], pdf: Path,
                 width: int, height: int) -> None:
    """One PDF holding the rendered slides, one slide per page, at their own size.

    A LinkedIn carousel is a document post, so the slides have to arrive as pages of a
    PDF rather than as separate images. They are already rendered: this only stacks
    them, so nothing can differ between the PNG a trainer posts to Instagram and the
    page they upload to LinkedIn.
    """
    images = "\n".join(f'  <img src="{page.resolve().as_uri()}" alt="">'
                        for page in pages)
    # The wrapper is scaffolding, and it is built in scratch space, not in the folder
    # the finished PDF goes to: the user's Downloads must never see a `__carousel__.html`
    # appear, however briefly. The slides are referenced by absolute file:// URI, so
    # where the wrapper sits makes no difference to what renders.
    with tempfile.TemporaryDirectory(prefix="adaptig-carousel-") as scratch:
        wrapper = Path(scratch) / "__carousel__.html"
        wrapper.write_text(
            "<!doctype html><meta charset=\"utf-8\"><style>\n"
            f"@page {{ size: {width}px {height}px; margin: 0 }}\n"
            "html, body { margin: 0; padding: 0; background: #fff }\n"
            f"img {{ display: block; width: {width}px; height: {height}px;\n"
            "  page-break-after: always; break-after: page }\n"
            "img:last-child { page-break-after: auto; break-after: auto }\n"
            f"</style>\n{images}\n", encoding="utf-8")
        render(browser, wrapper, pdf, time.monotonic() + TOTAL_SECONDS)
        pages_out = page_count(pdf)
        if pages_out != len(pages):
            raise RuntimeError(f"the carousel PDF came out {pages_out} pages long for "
                               f"{len(pages)} slides — nothing was delivered")


# ---- Main ----------------------------------------------------------------------------

def hand_over_html(pairs: list[tuple[str, str]], args, folder: Path, stamp: str,
                   why: str) -> int:
    """No PDF or PNG could be made: leave the HTML where the user will find it, and say
    in one line what to do with it.

    No silent failure and no half-delivery. What is handed over is NOT a finished
    deliverable, so it does not get the SAVED token an agent reports as delivered.
    It is, however, a file the user can open and print themselves: the brand pack is
    embedded (see inline_pack), not linked.
    """
    if args.png:
        made, advice = "image", "Open it in your browser and take a screenshot at 1080 pixels wide."
    elif args.deck:
        made, advice = "PDF", ("Open it in your browser and choose Print > Save as PDF "
                               "(margins: None, Background graphics on, no headers and footers).")
    else:
        made, advice = "PDF", ("Open it in your browser and choose Print > Save as PDF "
                               "(A4, no headers and footers).")
    for html, label in pairs:
        source = Path(html)
        page = inline_pack(source, args.photo)
        dest = write_new_text(folder, args.topic, label, stamp, ".html", page)
        print(f"FALLBACK {dest}  (HTML source, not a checked {made})")
        print(f"MESSAGE The {made} could not be made on this computer, so your page is saved "
              f"as {dest.name} in {dest.parent}. {advice}")
    print(f"NO_BROWSER {why}")
    return 2


def deliver_pngs(args, browsers: list[str], folder: Path,
                 labels: list[str], stamp: str) -> int:
    """The --png half: screenshot, gate, then hand over. Mirrors the PDF half exactly —
    every page is rendered and checked in a scratch folder, and only pages that passed
    are copied into the user's own."""
    width, height = SIZES[args.size]

    with tempfile.TemporaryDirectory() as scratch_name:
        scratch = Path(scratch_name)
        passed: list[tuple[str, Path]] = []
        bad = 0

        deadline = time.monotonic() + TOTAL_SECONDS
        browser = browsers[0]
        for index, (html, label) in enumerate(zip(args.html, labels), start=1):
            shot = scratch / f"page-{index:02d}.png"
            reasons: list[str] = []
            dom = None
            for candidate in browsers:
                try:
                    with prepared_html(Path(html), args.photo) as src:
                        dom = screenshot(candidate, src, shot, width, height, deadline)
                    browser = candidate
                    break
                except BrowserFailed as error:
                    shot.unlink(missing_ok=True)
                    reasons.append(str(error))
                except RuntimeError as error:  # wrong size or missing pack: not a browser problem
                    print(f"error: {error}", file=sys.stderr)
                    return 1
            if dom is None:
                # A post or carousel is handed over whole: pages that already passed
                # are still only in scratch space.
                return hand_over_html(list(zip(args.html, labels)), args,
                                      folder, stamp, "; ".join(reasons))
            browsers = [browser] + [b for b in browsers if b != browser]

            reason = fit_failure(dom, force=args.force)
            if reason:
                bad += 1
                # Through target_path like every other file we write: a second run on
                # the same page used to overwrite the first render, which is exactly
                # the artefact someone is comparing against.
                source = Path(html).resolve()
                kept = target_path(source.parent, source.stem, label, stamp,
                                   suffix=".rejected.png")
                shutil.copy2(shot, kept)
                print(f"REJECTED {html}  ({reason}). Nothing was delivered; "
                      f"the render is at {kept}")
                continue
            passed.append((label, shot))

        for label, shot in passed:
            dest = target_path(folder, args.topic, label, stamp, suffix=".png")
            shutil.copy2(shot, dest)
            print(f"SAVED {dest}  ({width}x{height}, "
                  f"{dest.stat().st_size // 1024} KB)")

        if args.carousel:
            if bad:
                # A carousel with a hole in it is not a carousel. The PNGs that passed
                # are still worth having; the document post is not.
                print(f"SKIPPED the carousel PDF — {bad} of {len(args.html)} slides "
                      f"were rejected, and a document post cannot be missing a page")
            else:
                pdf = target_path(folder, args.topic, "Carousel", stamp, suffix=".pdf")
                try:
                    carousel_pdf(browser, [shot for _, shot in passed], pdf,
                                 width, height)
                except RuntimeError as error:
                    print(f"error: {error}", file=sys.stderr)
                    pdf.unlink(missing_ok=True)
                    return 1
                print(f"SAVED {pdf}  ({len(passed)}pp, "
                      f"{pdf.stat().st_size // 1024} KB)")

    print(f"BROWSER {Path(browser).name}")
    return 3 if bad else 0


def has_hong_kong_font() -> bool:
    fc_list = shutil.which("fc-list")
    if not fc_list:
        return False
    try:
        result = subprocess.run([fc_list, ":lang=zh-hk", "family"], check=True,
                                capture_output=True, timeout=5)
        return bool(result.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("html", nargs="+", help="HTML files, in the order they come out")
    ap.add_argument("--topic", required=True, help="what the page is about")
    ap.add_argument("--date", help="YYYY-MM-DD; defaults to today")
    ap.add_argument("--labels",
                    help="comma-separated version keys matching the HTML files; "
                         "defaults to sheet,card for a PDF and Post for a social image")
    ap.add_argument("--out", help="folder to write into (overrides surface detection)")
    ap.add_argument("--force", action="store_true",
                    help="deliver a social image whose headline overflowed; --png only, "
                         "and never available for a one-pager")
    ap.add_argument("--png", action="store_true",
                    help="screenshot each page at exact pixel size instead of printing a PDF")
    ap.add_argument("--size", choices=sorted(SIZES),
                    help="social size: 4x5 (1080x1350) or 1x1 (1080x1080); inferred from the template")
    ap.add_argument("--html-only", action="store_true", help="deliver portable HTML without rendering")
    ap.add_argument("--photo", type=Path, action="append", default=[],
                    help="approved local photo referenced by its file URI; repeat for multiple photos")
    ap.add_argument("--carousel", action="store_true",
                    help="the pages are one carousel: number them and stack them into a PDF too")
    ap.add_argument("--deck", action="store_true",
                    help="one HTML file is a client deck: print one 16:9 page for each slide")
    args = ap.parse_args()

    if args.deck and (args.png or args.carousel or args.force or args.labels
                      or len(args.html) != 1):
        print("! --deck takes one HTML file and no --png, --carousel, --force or --labels: "
              "a deck is one PDF with one page for each slide", file=sys.stderr)
        return 1

    if args.carousel and not args.png:
        print("! --carousel only applies to --png", file=sys.stderr)
        return 1

    if args.force and not args.png:
        # The docstring has always said "never for a one-pager"; the flag did not.
        # A two-page one-pager is not a judgement call the caller gets to override.
        print("! --force only applies to --png. A PDF that is not exactly one page is "
              "not a one-pager: cut content, do not shrink the type, then run again",
              file=sys.stderr)
        return 1

    stamp = (dt.date.fromisoformat(args.date) if args.date
             else dt.date.today()).strftime("%Y%m%d")

    if args.labels:
        labels: list[str] = [
            VERSION_LABELS[k.strip().lower()] if k.strip().lower() in VERSION_LABELS
            else k.strip().title()
            for k in args.labels.split(",")
        ]
    elif args.carousel:
        # The slide number is part of the name, because a folder of social images is
        # sorted by name and the order is the whole point of a carousel.
        labels = [f"Carousel-{n}" for n in range(1, len(args.html) + 1)]
    elif args.png:
        labels = ["Post"] * len(args.html)
    elif args.deck:
        labels = ["Deck"]
    else:
        labels = ["Sheet", "Card"]

    if len(labels) < len(args.html):
        print(f"! {len(args.html)} files but {len(labels)} labels — pass --labels",
              file=sys.stderr)
        return 1

    problems = {html: page_problems(Path(html)) for html in args.html}
    if any(problems.values()):
        for html, found in problems.items():
            if found:
                print(f"REJECTED {html}  (still carries {', '.join(found)} — fill or remove "
                      f"every slot, and keep review status and gaps for the chat reply; "
                      f"reword a line of your own that holds TBD, TODO or lorem ipsum; "
                      f"nothing was delivered)")
        return 3

    slides = slide_count(Path(args.html[0])) if args.deck else 0
    if args.deck and not DECK_SLIDES[0] <= slides <= DECK_SLIDES[1]:
        print(f"REJECTED {args.html[0]}  ({slides} slides; a client deck is "
              f"{DECK_SLIDES[0]} to {DECK_SLIDES[1]} slides, each one "
              f'<section class="slide"> — cut or merge slides; nothing was delivered)')
        return 3

    if args.deck:
        hidden = hidden_slides(Path(args.html[0]))
        if hidden:
            which = ", ".join(f"slide {number}" for number in hidden)
            print(f"REJECTED {args.html[0]}  ({which} is hidden — delete a slide the deck "
                  f"does not need, never hide it; nothing was delivered)")
            return 3

    sources = [Path(path) for path in args.html]
    languages = []
    sizes = set()
    for source in sources:
        text = source.read_text(encoding="utf-8")
        lang = _LANG.search(text)
        if lang:
            languages.append(lang.group(1).lower())
        cls = _BODY_CLASS.search(text)
        sizes.add("1x1" if cls and "square" in cls.group(1).split() else "4x5")
        inline_pack(source, args.photo)  # Validate all references before writing any output.
    if args.png:
        if len(sizes) != 1 or (args.size and args.size not in sizes):
            raise ValueError("social template size and --size must agree across all pages")
        args.size = next(iter(sizes))

    folder, surface = output_dir(args.out, sources)
    print(f"SURFACE {surface}")
    print(f"FOLDER {folder}")
    pairs = list(zip(args.html, labels))
    if args.html_only:
        return hand_over_html(pairs, args, folder, stamp, "HTML-only export requested")
    if (platform.system() == "Linux" and any(lang.split("-")[0] == "zh" for lang in languages)
            and not has_hong_kong_font()):
        return hand_over_html(pairs, args, folder, stamp,
                              "no Hong Kong Chinese font was found on this renderer")
    browsers = find_browsers()

    if not browsers:
        return hand_over_html(list(zip(args.html, labels)), args, folder, stamp,
                              "no Chromium-family browser (Chrome, Edge, Brave or "
                              "Chromium) was found")

    if args.png:
        return deliver_pngs(args, browsers, folder, labels, stamp)

    # Render to a scratch file and GATE on the page count before anything reaches the
    # user's folder. A two-page "one-pager" must never land in Downloads, and the agent
    # must never have to delete a failed attempt out of the user's own files. A deck is
    # gated on one page for each slide, with the verdict made slide by slide in the
    # browser (DECK_GUARD): a failed slide adds more pages than a deck has slides.
    expected = slides if args.deck else 1
    bad = 0
    deadline = time.monotonic() + TOTAL_SECONDS
    pairs = list(zip(args.html, labels))
    for index, (html, label) in enumerate(pairs):
        failed = None
        with prepared_html(Path(html), args.photo, DECK_GUARD if args.deck else "") as src:
            with tempfile.TemporaryDirectory() as scratch:
                tmp_pdf = Path(scratch) / "render.pdf"
                # A browser that fails or hangs costs at most ATTEMPT_SECONDS; when none
                # works inside TOTAL_SECONDS the HTML is handed over instead.
                try:
                    used = render_any(browsers, src, tmp_pdf, deadline,
                                      **({"settle": True} if args.deck else {}))
                    browsers = [used] + [b for b in browsers if b != used]
                except BrowserFailed as error:
                    failed = str(error)
                if failed is None:
                    pages = page_count(tmp_pdf)
                    if pages != expected:
                        bad += 1
                        source = Path(html).resolve()
                        kept = target_path(source.parent, source.stem, label, stamp,
                                           suffix=".rejected.pdf")
                        shutil.copy2(tmp_pdf, kept)
                        if args.deck:
                            print(f"REJECTED {kept}  ({pages}pp for {slides} slides — every "
                                  f"slide must be exactly one page: a slide is hidden, holds "
                                  f"too much (it is taller than one page), or has something "
                                  f"on it wider than the slide; the page after the slides in "
                                  f"this file names each one; nothing was delivered; delete "
                                  f"a hidden slide, cut or shorten what is on a full one, do "
                                  f"not shrink the type, then run again)")
                        else:
                            print(f"REJECTED {kept}  ({pages}pp, expected 1 — nothing was "
                                  f"delivered; cut content, do not shrink the type, then run again)")
                        continue
                    pdf = target_path(folder, args.topic, label, stamp)
                    shutil.copy2(tmp_pdf, pdf)
        if failed is not None:
            return hand_over_html(pairs[index:], args, folder, stamp, failed)
        what = f"{slides} slides, one page each" if args.deck else f"{pages}pp"
        print(f"SAVED {pdf}  ({what}, {pdf.stat().st_size // 1024} KB)")

    print(f"BROWSER {Path(browsers[0]).name}")
    return 3 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        raise SystemExit(1)
