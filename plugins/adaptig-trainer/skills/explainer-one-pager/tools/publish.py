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
    publish.py --report --topic "Example Ltd results" report.html          # the survey report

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
whose slides are not each exactly one page (a slide hidden or pushed off its page, a
slide taller than its page, a slide with something wider than itself: the slide check
finds each one by itself, and it judges the deck as it is printed, see DECK_GUARD) are
all REJECTED and kept beside the source HTML for inspection; the exit code is 3 and the
user's folder is untouched. A page that still carries a template slot ({{HEADLINE}}) or
review wording ("ready for your review", "draft material", "unconfirmed", "TBD",
"TODO", "lorem ipsum") is REJECTED before any rendering: that belongs in the chat
reply, never on the page. The words are refused wherever they stand in the page's own
text, a title, a byline and a schedule cell included; nothing is guessed from the words
around them. Two elements are read differently, and only when they are marked: a
quotation (data-quote) is somebody's own words and is refused only when the whole of
it is a placeholder or it holds a slot, and a client's name that the trainer has
confirmed (data-confirmed-name) may hold such a word, though it is never that word
alone. A mark is honoured on the element made for it (the template's quote element, a
<span> in the text) and on no other, and it covers that one quote or that one name,
never what stands around it. The document title, text attributes such as alt, and
--topic (it becomes the file name) are plain text: no mark works there, and markup
written there is refused. See page_problems.

A page is parsed once, and every decision is made on that tree, never on a search of
the file's text (see Page). A client deck (--deck) and a survey report (--report) keep
to the template this plugin ships: the template's own style block and links, unchanged,
and nothing else that styles. Any difference is REJECTED before any rendering, and
named (see template_problems). The browser is then given the publisher's own writing of
the page it checked, not the file (see render_copy), and a deck's copy carries a
refusing title from its first byte, which only a slide check that ran and passed
replaces with the deck's own. Any other one-pager is published as it is written.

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
import json
import os
import platform
import re
import unicodedata
import urllib.parse
import xml.parsers.expat
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zlib
from collections.abc import Iterator, Sequence
from html.parser import HTMLParser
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
# copy that goes to the browser, never to a file that is handed over.
#
# The check judges what is printed. A style can hide a slide in print only, or show it
# on screen only, so a verdict made on the screen layout proves nothing about the page.
# Chromium tells a page that it is switching to print (the "print" media query changes)
# once the print styles are in force and the pages are laid out. The check runs there
# and nowhere else. For each <section class="slide"> it asks, with the print styles
# applied: is it shown (no display, visibility, opacity, filter, clip or mask on it or
# on what holds it that blanks it), does it start its own page at the page's left edge,
# is its box exactly one page, is everything on it shown too (a slide whose parts are
# all hidden is a blank page), and is everything on it inside that box (the footer, a
# fixed strip, included)?
#
# By then the browser has counted the pages, so the verdict cannot be a page more or
# less. It travels in the PDF's title, which the browser reads after the check.
#
# The copy is refused from its first byte. The publisher writes the copy itself
# (render_copy), and the <title> it writes is SLIDE_CHECK and "not run": no script has
# to start for that, and nothing in the page can stop it. The deck's own title is in no
# element of the copy. It is a string inside this script, which is the last thing in
# the copy, after everything the page wrote. Only a check that ran under print and found
# nothing sets it; a check that found something sets the reasons. The publisher reads
# the title of the PDF (slide_verdict) and saves the deck only when it is the deck's own,
# letter for letter. So it fails closed: a script that never started, a browser that
# never reports the switch to print, that writes no title, or that writes some other
# title, saves no deck.
#
# This check is the second line. The first is that a deck carries no style of its own
# to hide anything with (template_problems), so nothing is added here for one more way
# of hiding: a new way is closed there, by what the page may carry.
DECK_PAGE = (1280, 720)
SLIDE_CHECK = "adaptig-slide-check:"
SLIDE_CHECK_NOT_RUN = "not run"
DECK_GUARD = """
<script>
(function () {
  var PAGE_W = %(width)d, PAGE_H = %(height)d, TOKEN = "%(token)s", OWN = %(own)s;
  var media = window.matchMedia("print");
  function blanked(slide) {
    // On the slide or on anything that holds it: what paints nothing, or cuts it away.
    for (var part = slide; part && part.nodeType === 1; part = part.parentElement) {
      var style = window.getComputedStyle(part);
      if (style.display === "none" || style.visibility !== "visible" ||
          parseFloat(style.opacity) < 1 ||
          (style.filter && style.filter !== "none") ||
          (style.clipPath && style.clipPath !== "none") ||
          (style.clip && style.clip !== "auto") ||
          (style.maskImage && style.maskImage !== "none") ||
          (style.webkitMaskImage && style.webkitMaskImage !== "none") ||
          (style.contentVisibility && style.contentVisibility !== "visible")) return true;
    }
    return false;
  }
  function written(part) {
    // Does the element hold text of its own, not only other elements?
    for (var node = part.firstChild; node; node = node.nextSibling) {
      if (node.nodeType === 3 && /\\S/.test(node.nodeValue)) return true;
    }
    return false;
  }
  function check() {
    if (!media.matches) return;  // only the print layout counts; until then, refused
    var bad = [], wide = false;
    // Something wider than the page makes the browser shrink every page to fit, so the
    // pages are no longer PAGE_H high and a slide's place cannot be read off its top.
    var shrunk = document.documentElement.scrollWidth > PAGE_W + 1;
    var next = 0;  // where the next slide has to start: the top of the page after the last
    var slides = document.querySelectorAll("section.slide");
    for (var i = 0; i < slides.length; i++) {
      var name = "Slide " + (i + 1);
      var box = slides[i].getBoundingClientRect();
      if (blanked(slides[i]) || (!box.width && !box.height)) {
        bad.push(name + " is hidden: delete a slide the deck does not need.");
        if (box.width || box.height) next = null;
        continue;
      }
      var top = box.top + window.scrollY, left = box.left + window.scrollX;
      var edge = Math.round(top / PAGE_H) * PAGE_H;
      var placed = Math.abs(left) <= 1 &&
                   Math.abs(top - (next === null ? edge : next)) <= 1;
      next = placed ? Math.ceil((top + box.height - 1) / PAGE_H) * PAGE_H : null;
      if (!shrunk && !placed) {
        bad.push(name + " is not in its place: a style pushes it off its page, or something stands before it.");
        continue;
      }
      if (box.height > PAGE_H + 1 || slides[i].getClientRects().length > 1) {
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
        if (/^(style|script|template|br|wbr)$/i.test(part.tagName) ||
            (part.namespaceURI !== "http://www.w3.org/1999/xhtml" && !/^svg$/i.test(part.tagName))) continue;
        var rect = part.getBoundingClientRect();
        var look = window.getComputedStyle(part);
        if (look.display === "none" || look.visibility !== "visible" || parseFloat(look.opacity) === 0 ||
            (look.contentVisibility && look.contentVisibility !== "visible") ||
            (!rect.width && !rect.height && written(part))) {
          bad.push(name + " has something hidden on it: delete what the slide does not need.");
          break;
        }
        if (!rect.width && !rect.height) continue;
        var outside = rect.right > box.right + 1 || rect.left < box.left - 1 ||
                      rect.bottom > box.bottom + 1 || rect.top < box.top - 1;
        var spills = part.clientWidth > 0 && part.scrollWidth > part.clientWidth + 1;
        var overfull = part.classList.contains("foot") &&
                       part.scrollHeight > part.clientHeight + 1;
        if (outside || spills || overfull) {
          bad.push(name + ": something is wider than the slide, or the footer holds too much.");
          wide = true;
          break;
        }
      }
    }
    if (shrunk && !wide) bad.push("Something is wider than the page, so every slide is shrunk to fit.");
    document.title = bad.length ? TOKEN + " " + bad.join(" ") : OWN;
  }
  if (media.addEventListener) media.addEventListener("change", check);
  else if (media.addListener) media.addListener(check);
})();
</script>
"""


def deck_guard(own: str) -> str:
    """The slide check for one deck, holding the title it gives back when nothing is found.

    The title is written as a script string in which no character can end the string or
    the script: json.dumps escapes quotes, line ends and everything outside ASCII, and
    the three characters HTML reads are escaped here.
    """
    held = json.dumps(own)
    for character in "<>&":
        held = held.replace(character, f"\\u{ord(character):04x}")
    return (DECK_GUARD % {"width": DECK_PAGE[0], "height": DECK_PAGE[1], "token": SLIDE_CHECK,
                          "own": held}).strip()


# Long enough for the embedded fonts to load before the browser prints.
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
            r"\bdraft for (?:discussion|review|comments?|feedback|approval|sign-?off)\b|"
            r"\b(?:discussion|working|internal) draft\b|\bfor discussion only\b|"
            r"\b(?:priced|scope|unpriced) draft\b|not approved (?:adaptig )?curriculum|"
            r"供審閱|草稿版|供审阅")
# In the page's own text these are refused wherever they stand. "TBD", "TODO" and "lorem
# ipsum" are ordinary words too, but nothing here guesses from the words around them
# whether one is a placeholder: "Venue: TBD with the client" reads like a sentence and
# is an unfilled venue. A trainer whose own line needs such a word rewords it.
_REVIEW_WORDING = re.compile(rf"{_PHRASES}|lorem ipsum|\b(?:TBD|TODO)\b", re.IGNORECASE)
_PHRASE = re.compile(_PHRASES, re.IGNORECASE)
# A draft label in the page's own text: "DRAFT: Results", "[Draft]", "Results (draft)",
# "Status: draft", a cell that says only "Draft", or DRAFT in capitals anywhere. "Draft
# your first prompt" and "the draft proposal" are ordinary words, and a marked quote is
# somebody's words: neither is read here.
_DRAFT_LABEL = re.compile(
    r"(?:^|[\[(（【])\s*(?P<a>draft)\b(?=\s*(?:[:：–—\])）】]|-\s|$))"
    r"|(?:[—–(:（：]|\s-)\s*(?P<b>draft)(?=\s*[)）]?[.。\s]*$)"
    r"|(?-i:\b(?P<c>DRAFT)\b)", re.IGNORECASE)


def _drafts(text: str) -> list[str]:
    return [m.group("a") or m.group("b") or m.group("c") for m in _DRAFT_LABEL.finditer(text)]


def _only_draft(text: str) -> list[str]:
    """The label, when a marked quote or name is a draft label and nothing else."""
    return [] if re.search(r"\w", _DRAFT_LABEL.sub(" ", text)) else _drafts(text)
_STATUS = r"unconfirmed|not supplied|not confirmed|to be confirmed|待確認|未確認|待定|待确认|未确认"
_STATUS_LINE = re.compile(
    rf"^\s*(?:{_STATUS})[.。\s]*$|[—–(:（：]\s*(?:{_STATUS})\s*[)）]?[.。\s]*$",
    re.IGNORECASE,
)
_STATUS_WORD = re.compile(_STATUS, re.IGNORECASE)

# Two elements are read differently, and only when the page marks them.
#   data-quote            somebody's own words, as the template marks them. A participant
#                         writes "I used AI for my TODO list" or "I put [TODO] in a
#                         prompt", and a quote is never reworded for this check. It is
#                         refused only when the whole of it is a placeholder, or when
#                         it holds a slot: see _quote_problems.
#   data-confirmed-name   the client's name, set by the skill only when the trainer has
#                         confirmed a name that holds such a word ("TBD Logistics").
# A mark is honoured on the element made for it and on no other. data-quote: the quote
# elements the templates provide, a <blockquote> (the survey report) and the <p> directly
# inside <div class="quote"> (the deck). data-confirmed-name: an inline <span> in the
# text of the body. On a heading, a cell, a slide or the body the mark is refused and
# what the element holds is read as the page's own text, so a mark can never wave
# through what it was not made for. A mark covers one quote or one name: text with
# inline tags only, and no longer than a quote (one or two sentences) or a name is.
QUOTE_MARK = "data-quote"
NAME_MARK = "data-confirmed-name"
NAME_LENGTH = 60
QUOTE_LENGTH = 400
_WORD = r"(?:TBD|TODO)"
_ORDER = r"(?:add|insert|fill|confirm|check|replace|write|update|verify|ask|get|find|decide|remove|fix)"
# A whole quote that is a label for whoever fills the page in: the marker alone ("TBD",
# "[TODO]"), or the marker and nothing but an instruction to fill in the quote itself:
# "TODO: quote", "TODO: a quote from the sales team", "TBD: add a quote from the room",
# "TODO: insert the client's words here", "TODO: fill in later". The whole of the rest
# has to be that instruction: anything more, a place the quote or comment goes
# included, makes it somebody's words ("TODO: Add a comment to the shared document.",
# "TODO: Verify source links."). Group 1: the marker; "rest": what follows it.
_LABEL = re.compile(rf"^\W*({_WORD})\b\s*[\])）】]?\s*(?:[:：]|[\-–—])?\s*(?P<rest>.*)$", re.IGNORECASE | re.DOTALL)
_FILL = r"(?:add|insert|fill(?:\s+(?:it\s+)?in)?|replace(?:\s+(?:it|this))?(?:\s+with)?|paste|put(?:\s+in)?)"
_WHOSE = r"(?:(?:the\s+)?(?:client|participant|person|someone|their)(?:'s|’s|s'|s)?\s+)"
_FROM = r"from(?:\s+(?!(?:to|into|in|on|for|at)\b)[\w'’-]+){1,4}"
_LABEL_START = re.compile(
    rf"(?:{_FILL}\s+)?(?:(?:a|an|the|one|some|real)\s+)*{_WHOSE}?(?:own\s+)?"
    rf"(?:quotes?|placeholder|comment|words)(?:\s+(?:here|later|{_FROM}))*\W*$"
    rf"|{_FILL}\s+(?:(?:it|this|one)\s+)?(?:here|later)\W*$",
    re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?。！？]\s+\w")
_DRAFT_FILL = re.compile(r"^\W*?(?:[\[(（【]\s*(draft|placeholder)\s*[\])）】]\s*[:：\-–—]?|"
                         r"(draft|placeholder)\s*(?:[:：]|\s[\-–—]))\s*(?P<rest>.*)$",
                         re.IGNORECASE | re.DOTALL)


def _label(whole: str) -> str | None:
    """The marker, when a whole quote is a label for whoever fills the page in."""
    found = _LABEL.match(whole)
    if found is not None:
        marker = found.group(1)
    else:
        # "Draft: insert a participant quote here", "[Placeholder] paste a quote here".
        found = _DRAFT_FILL.match(whole)
        if found is None:
            return None
        marker = found.group(1) or found.group(2)
    rest = found.group("rest").strip()
    if not re.search(r"\w", rest):
        return marker
    if _LABEL_START.match(rest) and not _SENTENCE_END.search(rest):
        return marker
    return None
# The words of the filler passage. A quote made of nothing else is filler; a sentence
# that mentions "lorem ipsum" is somebody's words.
_FILLER = frozenset(
    "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor "
    "incididunt ut labore et dolore magna aliqua enim ad minim veniam quis nostrud "
    "exercitation ullamco laboris nisi aliquip ex ea commodo consequat duis aute irure in "
    "reprehenderit voluptate velit esse cillum eu fugiat nulla pariatur excepteur sint "
    "occaecat cupidatat non proident sunt culpa qui officia deserunt mollit anim id est "
    "laborum".split())
# A note where a name should be: a label, a marker in brackets, filler text.
_NAME_NOTE = re.compile(rf"^\W*({_WORD})\s*(?:[:：]|\s{_ORDER}\b)|[\[(（【]\s*({_WORD})\b|"
                        r"^\W*(lorem ipsum)\W*$|(lorem ipsum) dolor", re.IGNORECASE)
_INLINE_TAGS = frozenset("a abbr b bdi bdo br cite code dfn em i kbd mark q s small span strong sub sup "
                         "u var wbr".split())
# Plain-text places. The browser shows what is written there letter for letter, a tag
# included, so no mark works there and markup is refused. A confirmed name may stand
# there as plain text, and only when the body marks that exact name.
TEXT_ATTRIBUTES = ("alt", "title", "aria-label", "aria-description", "aria-roledescription",
                   "aria-valuetext", "placeholder", "label", "summary", "value", "srcdoc")
_MARKUP = re.compile(r"</?[a-zA-Z][^<>]*>")
# Text a style writes onto the page: the strings of a `content` declaration.
_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_CONTENT = re.compile(r"\bcontent\s*:([^;}]*)", re.IGNORECASE)
_CSS_STRING = re.compile(r""""((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)'""", re.DOTALL)
_SESSIONS = Path("/sessions")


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


# ---- The page, parsed ----------------------------------------------------------------
#
# Everything the publisher decides about a page, it decides on this tree: the title, the
# slides, the marks, what the page still carries. It never looks for "<title>" or
# "</body>" in the file's text, where the same letters in a comment, an attribute or a
# style are nothing to a browser. A deck and a survey report go one step further: the
# browser is not given the file at all. It is given what the publisher writes out again
# from this tree (render_copy), so a page cannot mean one thing to the check and another
# to the browser.

_VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
_RAW_TEXT = frozenset(("script", "style"))
MAX_DEPTH = 200
_FOREIGN = frozenset(("svg", "math"))
_HTML_AGAIN = frozenset(("foreignobject", "annotation-xml"))


class Node:
    """One element: its tag, its attributes, and the text and elements it holds, in order."""

    def __init__(self, tag: str, attrs: Sequence[tuple[str, str | None]] = (),
                 parent: Node | None = None):
        self.tag, self.parent = tag, parent
        self.attrs: dict[str, str] = {}
        for name, value in attrs:
            self.attrs.setdefault(name, value or "")  # of two, a browser keeps the first
        self.children: list[Node | str] = []

    def classes(self) -> list[str]:
        return self.attrs.get("class", "").split()

    def elements(self) -> list[Node]:
        return [child for child in self.children if isinstance(child, Node)]

    def walk(self) -> Iterator[Node]:
        """Every element under this one, in the order it is written."""
        for child in self.elements():
            yield child
            yield from child.walk()

    def text(self) -> str:
        """All the text under the element, a line break read as a space."""
        return "".join(child if isinstance(child, str) else " " if child.tag == "br" else child.text()
                       for child in self.children)

    def loose_text(self) -> str:
        """The text the element holds itself, not inside an element of its own."""
        return "".join(child for child in self.children if isinstance(child, str)).strip()

    def within(self, *tags: str) -> bool:
        node = self.parent
        while node is not None:
            if node.tag in tags:
                return True
            node = node.parent
        return False


class Page(HTMLParser):
    """An HTML page as a tree of Node, with what a browser would have to repair.

    `problems` names every element that is not closed or is closed out of turn, and
    every declaration that is not the doctype. A browser rebuilds such a page by rules
    of its own; a page that has to match its template (template_problems) is refused
    for them, so its tree here is the tree the browser builds.
    """

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.root = Node("")
        self._open = [self.root]
        self.problems: list[str] = []
        self.feed(text)
        self.close()
        self.problems.extend(f"<{node.tag}> is not closed" for node in reversed(self._open[1:]))
        del self._open[1:]

    @classmethod
    def read(cls, html: Path) -> Page:
        """Parse a file. One that cannot be read, or is not UTF-8, is an error, never a clean page.

        A byte-order mark (Windows PowerShell 5.1 writes one with -Encoding UTF8) is not text.
        """
        return cls(html.read_text(encoding="utf-8-sig"))

    def handle_starttag(self, tag, attrs):
        if len(self._open) > MAX_DEPTH:
            raise ValueError("the page nests its elements too deeply to be checked")
        if len({name for name, _ in attrs}) < len(attrs):
            self.problems.append(f"<{tag}> sets an attribute twice")
        node = Node(tag, attrs, self._open[-1])
        self._open[-1].children.append(node)
        if tag not in _VOID:
            self._open.append(node)

    def handle_startendtag(self, tag, attrs):
        # "<div/>" opens a div in HTML: the slash closes nothing. Inside SVG or MathML a
        # browser honours it, as XML does ("<circle r='1'/>"), until a foreignObject
        # turns back to HTML.
        foreign = tag in _FOREIGN or self._foreign()
        self.handle_starttag(tag, attrs)
        if foreign and tag not in _VOID:
            self._open.pop()

    def _foreign(self) -> bool:
        for node in reversed(self._open):
            if node.tag in _HTML_AGAIN:
                return False
            if node.tag in _FOREIGN:
                return True
        return False

    def handle_endtag(self, tag):
        depth = next((at for at in range(len(self._open) - 1, 0, -1) if self._open[at].tag == tag), 0)
        if tag in _VOID or not depth:
            self.problems.append(f"</{tag}> closes nothing")
            return
        self.problems.extend(f"<{node.tag}> is not closed" for node in reversed(self._open[depth + 1:]))
        del self._open[depth:]

    def handle_data(self, data):
        held = self._open[-1].children
        if held and isinstance(held[-1], str):
            held[-1] += data
        else:
            held.append(data)

    def handle_decl(self, decl):
        if not decl.lower().startswith("doctype"):
            self.problems.append(f"<!{decl[:30]}>")

    def handle_pi(self, data):
        self.problems.append(f"<?{data[:30]}>")

    def unknown_decl(self, data):
        self.problems.append(f"<![{data[:30]}]>")

    def find(self, tag: str) -> Node | None:
        """The first element with this tag, as a browser picks the title or the body."""
        return next((node for node in self.root.walk() if node.tag == tag), None)

    @property
    def lang(self) -> str:
        html = self.find("html")
        return html.attrs.get("lang", "") if html else ""

    @property
    def body(self) -> Node:
        return self.find("body") or self.root

    def title(self) -> str | None:
        """The text of the title, or None when the page has none."""
        title = self.find("title")
        return None if title is None else title.text()

    def slides(self) -> list[Node]:
        """The slides of a deck: each <section> with the class "slide"."""
        return [node for node in self.root.walk() if node.tag == "section" and "slide" in node.classes()]

    def markup(self, rewrite=None, title: str | None = None) -> str:
        """The page written out again from the tree: no comment, nothing left open.

        Text and attribute values are escaped, so a browser reads back exactly the
        tree that was checked. `rewrite` may change an element on its way out: it
        returns the tag, the attributes and, for a style, its text. `title` replaces
        the text of the title.
        """
        out = ["<!doctype html>\n"]

        def write(node: Node) -> None:
            for child in node.children:
                if isinstance(child, str):
                    out.append(html_parser.escape(child, quote=False))
                    continue
                tag, attrs, raw = rewrite(child) if rewrite else (child.tag, child.attrs, None)
                if raw is None and tag in _RAW_TEXT:
                    raw = child.text()
                out.append(f"<{tag}" + "".join(f' {name}="{html_parser.escape(value)}"'
                                               for name, value in attrs.items()) + ">")
                if tag in _VOID:
                    continue
                if raw is not None:
                    if re.search(rf"</{tag}", raw, re.IGNORECASE):
                        raise ValueError(f"a {tag} holds its own closing tag")
                    out.append(raw)
                elif tag == "title" and title is not None:
                    out.append(html_parser.escape(title, quote=False))
                else:
                    write(child)
                out.append(f"</{tag}>")

        write(self.root)
        return "".join(out)


_BLOCKS = frozenset("address article blockquote div h1 h2 h3 h4 h5 h6 li p td th dt dd section br".split())
_WHOLE_QUOTE = (_REVIEW_WORDING, _STATUS_WORD)


def _parts(node: Node, skip: Sequence[Node] = ()) -> Iterator[Node]:
    """The elements under `node`, without going into any of `skip`."""
    for child in node.elements():
        yield child
        if not any(child is other for other in skip):
            yield from _parts(child, skip)


def _quote_place(node: Node) -> bool:
    """Is this one of the elements the templates provide for a quotation (QUOTE_MARK)?"""
    if node.within("head", "title"):
        return False
    box = node.parent
    return node.tag == "blockquote" or (node.tag == "p" and box is not None and box.tag == "div"
                                        and "quote" in box.classes())


def _name_place(node: Node) -> bool:
    """Is this an inline <span> in the text of the page (NAME_MARK)?"""
    return node.tag == "span" and not node.within("head", "title")


def _quote_problems(quote: Node, names: Sequence[Node] = ()) -> list[str]:
    """What is wrong with one marked quotation; nothing, for somebody's own words.

    A slot is refused wherever it stands, here too: an unfilled slot never reaches a
    client. Beyond that, one rule. The quote is refused only when the whole of it,
    spaces, quotation marks and punctuation aside, is a placeholder: a marker word,
    review wording, filler text, or a label such as "TODO: add a quote". A marker inside
    a longer sentence stays, in brackets or not: "I learned to put [TODO] in a prompt".

    The mark is refused on anything that holds more than a quote (see QUOTE_MARK).
    `names` are the confirmed names marked inside it, which are read on their own.
    """
    def words(part: Node) -> str:
        return "".join(child if isinstance(child, str)
                       else " " if child.tag == "br" or any(child is name for name in names)
                       else words(child) for child in part.children)
    whole = " ".join(words(quote).split())
    found = [slot.group(0) for slot in _SLOT.finditer(whole)]
    if not any(not ch.isspace() and unicodedata.category(ch)[0] not in "PZC" for ch in whole):
        # A quote box left empty prints its heading over nothing: take it out. An answer of
        # emoji alone ("👍👍") is somebody's answer and stays.
        return found + ["an empty quote"]
    if any(part.tag not in _INLINE_TAGS for part in _parts(quote, names)) or len(whole) > QUOTE_LENGTH:
        return found + [f"{QUOTE_MARK} on more than a quote"]
    placeholders = [m.group(0).strip() for pattern in _WHOLE_QUOTE for m in pattern.finditer(whole)]
    rest = whole
    for pattern in (_SLOT, *_WHOLE_QUOTE):
        rest = pattern.sub(" ", rest)
    if placeholders and not re.search(r"\w", rest):
        return found + placeholders
    said = [word.lower() for word in re.findall(r"[^\W\d_]+", whole)]
    filler = re.search(r"lorem ipsum", whole, re.IGNORECASE)
    if filler and all(word in _FILLER for word in said):
        return found + [filler.group(0)]
    label = _label(whole)
    return found + ([label] if label else []) + _only_draft(whole)


def _name_problems(name: Node) -> list[str]:
    """What is wrong with one marked client name; nothing, for a name that may stand.

    A name is one short name. It is refused when it is empty, when it is nothing but a
    marker word ("TBD", "TODO."), and when it is a label, a note or a sentence.
    """
    written = " ".join(name.text().split())
    found = [slot.group(0) for slot in _SLOT.finditer(written)]
    found.extend(m.group(0).strip() for m in _PHRASE.finditer(written))
    found.extend(m.group(0).strip() for m in _STATUS_LINE.finditer(written))
    note = _NAME_NOTE.search(written)
    if note:
        found.append(next(group for group in note.groups() if group))
    rest = written
    for pattern in (_SLOT, _REVIEW_WORDING, _STATUS_WORD):
        rest = pattern.sub(" ", rest)
    if not re.search(r"\w", written):
        found.append(f"{NAME_MARK} on no name")
    elif not re.search(r"\w", rest):
        found.extend(m.group(0).strip() for pattern in _WHOLE_QUOTE for m in pattern.finditer(written))
    found.extend(_only_draft(written))
    if (any(part.tag not in _INLINE_TAGS for part in name.walk()) or len(written) > NAME_LENGTH
            or re.search(r"[:：]", written)):
        found.append(f"{NAME_MARK} on more than a name")
    return found


def _plain_problems(shown: str, names: Sequence[str], where: str, markup: bool = False) -> list[str]:
    """What text that a browser shows letter for letter still carries (see plain_text_problems)."""
    shown = " ".join(shown.split())
    found = [m.group(0) for m in _SLOT.finditer(shown)]
    if markup or _MARKUP.search(shown):
        found.append(f"markup in {where}")
    for name in sorted(set(names), key=len, reverse=True):
        shown = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", shown)
    found.extend(m.group(0).strip() for m in _REVIEW_WORDING.finditer(shown))
    found.extend(m.group(0).strip() for m in _STATUS_LINE.finditer(shown))
    found.extend(_drafts(shown))
    return found


def plain_text_problems(raw: str, names: Sequence[str], where: str) -> list[str]:
    """What a plain-text place still carries, as it is typed: the title, --topic.

    Nothing is exempt there but a confirmed client name, written as plain text and
    marked in the body (`names`, and only names that passed _name_problems). Markup is
    refused: it would be shown as it is written.
    """
    return _plain_problems(html_parser.unescape(raw), names, where, bool(_MARKUP.search(raw)))


def topic_problems(topic: str, names: Sequence[str]) -> list[str]:
    """What --topic still carries, as typed and as the file name shows it.

    slug() turns "_" into "-", so "Venue_TBD" is delivered as "Venue-TBD": the marker is
    hidden by the underscore in what was typed and shown in the file name. The names are
    put in the same form, so a confirmed name written with "_" still passes.
    """
    found = plain_text_problems(topic, names, "--topic")
    if "_" in topic:
        found += plain_text_problems(topic.replace("_", " "), [name.replace("_", " ") for name in names],
                                     "--topic")
    # slug() also drops punctuation, so "T.B.D." reaches the client as "TBD": check the
    # words as the file name shows them, with the names put in the same form.
    shown = slug(topic).replace("-", " ")
    if shown != topic and shown != topic.replace("_", " "):
        found += [problem for problem in plain_text_problems(
            shown, [slug(name).replace("-", " ") for name in names], "--topic") if problem not in found]
    return found


def _scan_page(page: Page) -> tuple[list[str], list[str]]:
    """What a page still carries, and the client names its body marks as confirmed.

    A name is in the second list only when every marked name on the page passed: no
    other name exempts a title, an attribute or a file name.
    """
    found: list[str] = []
    places: list[tuple[str, str]] = []
    # Every element, shown or not: a slot in an attribute, and the text an attribute, the
    # title or a style puts in front of the reader.
    for node in page.root.walk():
        for name, value in node.attrs.items():
            found.extend(slot.group(0) for slot in _SLOT.finditer(f"{name} {value}"))
        if node.tag in _RAW_TEXT:
            raw = node.text()
            found.extend(slot.group(0) for slot in _SLOT.finditer(raw))
            if node.tag == "style":
                for written in _CSS_CONTENT.finditer(_CSS_COMMENT.sub(" ", raw)):
                    places.extend(("a style's content", string.group(1) or string.group(2) or "")
                                  for string in _CSS_STRING.finditer(written.group(1)))
        elif node.tag == "title":
            places.append(("the title", node.text()))
            if node.elements():
                found.append("markup in the title")
        elif not node.within("title"):
            places.extend((key, node.attrs[key]) for key in TEXT_ATTRIBUTES if node.attrs.get(key))
            if node.tag == "meta" and node.attrs.get("content"):
                places.append(("content", node.attrs["content"]))

    # The text of the page, block by block, with the two marked elements taken out. A
    # mark on any other element is refused, and what that element holds is read as the
    # page's own text.
    names: list[Node] = []
    quotes: list[Node] = []
    lines: list[list[str]] = [[]]

    def read(node: Node) -> None:
        for child in node.children:
            if isinstance(child, str):
                found.extend(slot.group(0) for slot in _SLOT.finditer(child))
                lines[-1].append(child)
                continue
            if child.tag in _RAW_TEXT or child.tag == "title":
                continue
            if NAME_MARK in child.attrs:
                if _name_place(child):
                    names.append(child)
                    lines.append([])
                    continue
                found.append(f"{NAME_MARK} on <{child.tag}>")
            if QUOTE_MARK in child.attrs:
                if _quote_place(child):
                    quotes.append(child)
                    lines.append([])
                    continue
                found.append(f"{QUOTE_MARK} on <{child.tag}>")
            block = child.tag in _BLOCKS
            if block:
                lines.append([])
            read(child)
            if block:
                lines.append([])

    read(page.root)
    # A line the source wraps is one line on the page: read it with its spaces collapsed.
    for line in (" ".join("".join(line).split()) for line in lines):
        found.extend(slot.group(0) for slot in _SLOT.finditer(line))
        found.extend(m.group(0).strip() for m in _REVIEW_WORDING.finditer(line))
        found.extend(m.group(0).strip() for m in _STATUS_LINE.finditer(line))
        found.extend(_drafts(line))
    for quote in quotes:
        inside = [part for part in quote.walk() if NAME_MARK in part.attrs]
        found.extend(f"{NAME_MARK} on <{part.tag}>" for part in inside if not _name_place(part))
        inside = [part for part in inside if _name_place(part)]
        names.extend(inside)
        found.extend(_quote_problems(quote, inside))
    refused = [problem for name in names for problem in _name_problems(name)]
    plain = list(dict.fromkeys(" ".join(name.text().split()) for name in names))
    if len({written.casefold() for written in plain}) > 1:
        refused.append(f"{NAME_MARK} on more than one name")
    found.extend(refused)
    confirmed = [] if refused else plain
    for where, shown in places:
        found.extend(_plain_problems(shown, confirmed, where))
    return sorted(set(found)), confirmed


def _scan(html: Path) -> tuple[list[str], list[str]]:
    return _scan_page(Page.read(html))


def page_problems(html: Path) -> list[str]:
    """Template slots, review wording or placeholders left in the page.

    In the page's own text a slot, review wording and the marker words are refused
    wherever they stand (_REVIEW_WORDING): a title, a byline and a schedule cell
    included. Two marked elements in the body are read differently, and only on the
    element made for each (_quote_place, _name_place):

    - a quotation (QUOTE_MARK) is somebody's own words. It is refused only when the
      whole of it is a placeholder, or when it holds a slot (_quote_problems).
    - a confirmed client name (NAME_MARK) may hold a marker word. It is one short name,
      the same wherever it stands, and never a label, a note, a sentence or a marker
      word alone (_name_problems).

    A mark covers that one quote or name and nothing around it. The document title and
    text attributes are plain text (plain_text_problems): no mark works there.
    """
    return _scan(html)[0]


def hidden_slides(page: Page) -> list[int]:
    """The numbers of the slides the source itself hides: `hidden`, or a style that does.

    A slide the deck does not need is deleted. A hidden one would still be counted, and
    the comparison with the template refuses the attribute anyway; this names the slide.
    """
    hidden = []
    for number, slide in enumerate(page.slides(), start=1):
        style = slide.attrs.get("style", "").lower()
        if "hidden" in slide.attrs or re.search(r"display\s*:\s*none|visibility\s*:\s*hidden", style):
            hidden.append(number)
    return hidden


def deck_problems(page: Page) -> list[str]:
    """What stops a deck before any browser runs: each a reason and what to do about it.

    - a slide the source itself hides (hidden_slides);
    - a script, or an attribute that runs one. A deck is plain HTML and CSS, and the
      slide check has to be the last thing that touches a slide before it is printed;
    - no title. The PDF's title is the deck's, and the slide check's verdict is read
      from it (see DECK_GUARD).
    """
    found = []
    hidden = hidden_slides(page)
    if hidden:
        which = ", ".join(f"slide {number}" for number in hidden)
        found.append(f"{which} is hidden — delete a slide the deck does not need, never hide it")
    empty = [number for number, slide in enumerate(page.slides(), start=1) if not _says(slide)]
    if empty:
        which = ", ".join(f"slide {number}" for number in empty)
        found.append(f"{which} is empty — delete a slide the deck does not need; the footer "
                     f"and the shape are not content")
    handlers = any(name.startswith("on") and len(name) > 2
                   for node in page.root.walk() for name in node.attrs)
    if page.find("script") is not None or handlers:
        found.append("the deck carries a script — a deck is plain HTML and CSS: take the "
                     "script and any on… attribute out")
    if not _one_line(page.title() or ""):
        found.append("the deck has no title — give it one in <title>: it becomes the title "
                     "of the PDF")
    return found


_NOT_CONTENT = frozenset(("foot", "art", "wm"))


def _says(slide: Node) -> bool:
    """Whether a slide has words or a picture of its own, beyond its footer and its shape."""
    for node in slide.walk():
        if node is not slide and _NOT_CONTENT & set(node.classes()):
            continue
        if any(_NOT_CONTENT & set(above.classes()) for above in _ancestors(node, slide)):
            continue
        # An image paints only with a source: one whose src was cleared is not content.
        if (node.tag == "img" and node.attrs.get("src", "").strip()) or node.loose_text():
            return True
    return False


def _ancestors(node: Node, upto: Node):
    above = node.parent
    while above is not None and above is not upto:
        yield above
        above = above.parent


def _one_line(text: str) -> str:
    """Leading and trailing space off and each run of it one space, as a browser reads a title."""
    return re.sub(r"[ \t\n\f\r]+", " ", text).strip(" ")


def own_title(html: Path) -> str:
    """The title a browser gives the page: the text of its <title>, on one line."""
    return _one_line(Page.read(html).title() or "")


# ---- A deck and a survey report keep to their template --------------------------------
#
# Their look is the shipped template's and nobody else's. Checking one more way a style
# can hide a slide never ends, so there is nothing of the page's own to check: the page
# carries the template's style block and its links, unchanged, and nothing else that
# styles. The model fills in the content; a different look is another skill's work
# (explainer-one-pager) or the trainer's own file.
#
# template_problems compares the parsed page with the parsed template and names every
# difference:
#   - the head is the template's, element for element; only the title's text is free;
#   - in the body, only the template's elements and a short list for plain content;
#   - an element carries only the attributes the template gives that element, and a
#     few that hold content (a link's address, a cell's span). So no `hidden`, `width`
#     or `height`, and no handler;
#   - a link goes to a web or a mail address, never to anything that runs
#     (javascript:, data:), to a file beside the page, or to a place on the page;
#   - a `style` attribute stands only where the template has one, with its value;
#   - the box for the shape (class "art") holds the shape and nothing else, because the
#     slide check leaves that box alone: the shape is cropped at the slide's edge;
#   - every element is closed, in turn (Page.problems), so the tree compared here is
#     the tree the browser builds.
SKILLS_DIR = Path(__file__).resolve().parent.parent.parent
TEMPLATES = {"deck": "client-presentation/assets/deck.html",
             "report": "survey-report/assets/report.html"}
_CONTENT_TAGS = frozenset("a abbr b blockquote br cite code div em h2 h3 h4 i li mark ol p q s small "
                          "span strong sub sup table tbody td th thead tr u ul wbr".split())
_CONTENT_ATTRIBUTES = {"a": {"href"}, "td": {"colspan", "rowspan"}, "th": {"colspan", "rowspan", "scope"},
                       "ol": {"start"}, "span": {NAME_MARK}, "img": {"src", "alt"}}


_LINK_SCHEMES = ("https:", "http:", "mailto:")


def _plain_link(href: str) -> bool:
    """A web or a mail address; never one that runs something, a file, or a place on the page.

    A deck or a report ends as a PDF, so there is no place on the page to jump to, and
    the templates give no element an id to jump to.

    The address is read as a browser reads it: spaces and control characters around it
    and tabs and line ends anywhere in it are dropped ("java&#9;script:" is still script),
    and nothing else. A space or another control character left inside the scheme
    ("https ://") makes it a path on the computer, so it is refused, as is a web address
    with no host and a mail address with no one to write to.
    """
    bare = href.strip("".join(chr(c) for c in range(33))).replace("\t", "").replace("\n", "").replace("\r", "")
    lower = bare.lower()
    if lower.startswith("mailto:"):
        return "@" in bare
    if not lower.startswith(("https:", "http:")):
        return False
    host = urllib.parse.urlsplit(bare).netloc
    return bool(host) and not any(ord(ch) <= 32 or ch == "\x7f" for ch in host)


def shipped_template(kind: str) -> Page:
    """The template this plugin ships for a deck or a report. Without it nothing is checked."""
    path = SKILLS_DIR / TEMPLATES[kind]
    if not path.is_file():
        raise ValueError(f"the plugin is missing its {kind} template ({TEMPLATES[kind]}), so the "
                         f"{kind} cannot be compared with it: nothing was delivered")
    return Page.read(path)


def _same(text: str) -> str:
    """Text with every run of space as one space: a line end or an indent changes nothing.

    Only what HTML and CSS read as white space counts (space, tab, line end, form feed);
    a non-breaking space is a character to them, so it is kept and compared.
    """
    return " ".join(part for part in re.split(r"[ \t\n\r\f]+", text) if part)


def _kind_of(node: Node) -> str:
    return node.tag + "".join(f".{name}" for name in sorted(set(node.classes())))


def _place(node: Node) -> tuple[str, str]:
    """Where an element stands, for a style attribute: what holds it, and what it is."""
    return (_kind_of(node.parent) if node.parent is not None else "", _kind_of(node))


def _frame(page: Page) -> tuple[Node, Node, Node] | None:
    """The <html>, <head> and <body> of a page built as the templates are, or None."""
    top = page.root.elements()
    inner = top[0].elements() if len(top) == 1 and top[0].tag == "html" else []
    if [node.tag for node in inner] != ["head", "body"] or page.root.loose_text() or top[0].loose_text():
        return None
    return top[0], inner[0], inner[1]


def _head_items(head: Node) -> list[tuple]:
    return [(node.tag,) if node.tag == "title"
            else (node.tag, tuple(sorted(node.attrs.items())), _same(node.text()) if node.tag in _RAW_TEXT else "")
            for node in head.elements()]


def template_problems(page: Page, shipped: Page) -> list[str]:
    """Every way a deck or a report differs from its shipped template in what styles it."""
    found = list(page.problems)
    frame, model = _frame(page), _frame(shipped)
    if model is None:
        raise ValueError("the shipped template is not one <html> with a <head> and a <body>")
    if frame is None:
        return found + ["the page is not one <html> with one <head> and one <body>, as the template is"]
    (html, head, body), (model_html, model_head, model_body) = frame, model
    for node, like in ((html, model_html), (body, model_body)):
        found.extend(f"an attribute the template does not have: <{node.tag} {name}>"
                     for name in node.attrs if name not in like.attrs)
    # The head: the template's, element for element.
    has, wants = _head_items(head), _head_items(model_head)
    extra, missing = list(has), list(wants)
    for item in wants:
        if item in extra:
            extra.remove(item)
            missing.remove(item)
    styles = sum(item[0] == "style" for item in has) - sum(item[0] == "style" for item in wants)
    for item in extra:
        attrs = dict(item[1]) if len(item) > 1 else {}
        if item[0] == "style":
            found.append("a style element the template does not have" if styles > 0
                         else "the template's style block was changed")
            styles -= 1
        elif item[0] == "link":
            found.append(f"a link the template does not have: {attrs.get('href', '')!r}")
        else:
            found.append(f"<{item[0]}{''.join(f' {name}' for name in attrs)}> in the head, "
                         f"which the template does not have")
    found.extend(f"the template's <{item[0]}> is gone from the head" for item in missing
                 if not (item[0] == "style" and "the template's style block was changed" in found))
    if not extra and not missing and has != wants:
        found.append("the head is not in the template's order")
    if head.loose_text() or any(node.elements() for node in head.elements()):
        found.append("text or markup in the head that the template does not have")
    # A template made of one frame (the report's <div class="page">, which the brand
    # styles hang on) keeps that one frame and nothing beside it; inside it, a section
    # the page does not need may go.
    frame_of = [(node.tag, node.classes()) for node in model_body.elements()]
    if len(frame_of) == 1 and ([(node.tag, node.classes()) for node in body.elements()] != frame_of
                               or body.loose_text()):
        tag, classes = frame_of[0]
        found.append(f'the body is not the template\'s one <{tag} class="{" ".join(classes)}"> '
                     f"with nothing beside it")
    if (len(frame_of) == 1 and any(node.tag == "h1" for node in model_body.walk())
            and not any(node.tag == "h1" and node.text().strip() for node in body.walk())):
        found.append("the template's <h1> with its headline is gone or empty")
    # The body: the template's elements and attributes, and its style attributes in their places.
    tags = {node.tag for node in model_body.walk()} | _CONTENT_TAGS
    attributes: dict[str, set[str]] = {}
    for node in model_body.walk():
        attributes.setdefault(node.tag, set()).update(node.attrs)
    styled = {(_place(node), _same(node.attrs["style"])) for node in model_body.walk()
              if "style" in node.attrs}
    for node in body.walk():
        if node.tag not in tags:
            found.append(f"an element the template does not have: <{node.tag}>")
            continue
        allowed = attributes.get(node.tag, set()) | _CONTENT_ATTRIBUTES.get(node.tag, set()) | {"class"}
        for name, value in node.attrs.items():
            if name == "style":
                if (_place(node), _same(value)) not in styled:
                    found.append(f"a style attribute the template does not have there: "
                                 f'<{node.tag} style="{value[:60]}">')
            elif name not in allowed:
                found.append(f"an attribute the template does not have: <{node.tag} {name}>")
        if node.tag == "a" and "href" in node.attrs and not _plain_link(node.attrs["href"]):
            found.append(f'a link that is not a web or mail address: <a href="{node.attrs["href"][:60]}">')
        if "art" in node.classes() and (node.loose_text() or any(part.tag != "img" for part in node.walk())):
            found.append(f'something other than the shape in <{node.tag} class="art">')
        # A table keeps its shape: rows in its body, cells in its rows. Text or another
        # element loose there is moved out of the table by the browser, so the header is
        # left over an empty body and the score lands above it.
        if node.tag in ("thead", "tbody", "tfoot") and (node.loose_text() or any(
                row.tag != "tr" for row in node.elements())):
            found.append("text or markup loose in a table body: each result is a <tr> row of <td> cells")
        if node.tag == "table" and (node.loose_text() or any(
                part.tag not in ("thead", "tbody", "tfoot", "tr", "caption") for part in node.elements())):
            found.append("text or markup loose in a table: a table holds its header and its rows only")
        if node.tag == "tr" and (node.loose_text() or any(cell.tag not in ("td", "th")
                                                          for cell in node.elements())):
            found.append("text or markup loose in a table row: everything in a row is in a <td> cell")
        if node.tag == "table":
            found.extend(_column_problems(node))
    return list(dict.fromkeys(found))


def _span(cell: Node, name: str) -> int:
    value = cell.attrs.get(name, "1").strip()
    return max(1, int(value)) if value.isdigit() else 1


def _column_problems(table: Node) -> list[str]:
    """A row with more cells than the header has columns: the browser clips what does not
    fit, and the PDF still has its one page. Spans count, as the browser lays them out: a
    cell with colspan="2" fills two columns, and one with rowspan="2" fills its column in
    the row below as well, never past the end of its row group (thead, tbody, tfoot);
    rowspan="0" runs to the end of its group."""
    groups: list[list[Node]] = []
    loose: list[Node] | None = None
    for part in table.elements():
        if part.tag in ("thead", "tbody", "tfoot"):
            groups.append([row for row in part.elements() if row.tag == "tr"])
        elif part.tag == "tr":  # rows straight in the table form a body of their own
            if loose is None or not groups or groups[-1] is not loose:
                loose = []
                groups.append(loose)
            loose.append(part)
    groups = [rows for rows in groups if rows]
    if not groups:
        return []
    columns, too_wide = None, False
    for rows in groups:
        carried: list[list[int]] = []  # [rows still to fill, columns] for a cell spanning down
        for index, row in enumerate(rows):
            cells = [cell for cell in row.elements() if cell.tag in ("td", "th")]
            filled = sum(_span(cell, "colspan") for cell in cells) + sum(width for _, width in carried)
            left = len(rows) - index - 1
            carried = [[down - 1, width] for down, width in carried if down > 1]
            for cell in cells:
                value = cell.attrs.get("rowspan", "1").strip()
                down = left if value == "0" else min(left, max(1, int(value)) - 1 if value.isdigit() else 0)
                if down > 0:
                    carried.append([down, _span(cell, "colspan")])
            if columns is None:
                columns = filled
            elif filled > columns:
                too_wide = True
    if too_wide:
        return [f"a row with more cells than the table has columns ({columns}): the browser cuts off what does not fit"]
    return []


_PDF_INFO = re.compile(rb"/Info\s+(\d+)\s+(\d+)\s+R")
_PDF_TITLE = re.compile(rb"/Title\s*(\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]*>)", re.DOTALL)
_PDF_ESCAPE = re.compile(rb"\\([0-7]{1,3}|\r\n|.)", re.DOTALL)
_PDF_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


def pdf_title(pdf: Path) -> str | None:
    """The title in a PDF's document information, or None when it cannot be read."""
    data = pdf.read_bytes()
    info = _PDF_INFO.search(data)
    if info is None:
        return None
    start = re.search(rb"(?<!\d)%d\s+%d\s+obj\b" % (int(info.group(1)), int(info.group(2))), data)
    if start is None:
        return None
    end = data.find(b"endobj", start.end())
    title = _PDF_TITLE.search(data, start.end(), end if end > 0 else len(data))
    if title is None:
        return None
    raw = title.group(1)
    if raw.startswith(b"<"):
        digits = re.sub(rb"\s", b"", raw[1:-1])
        value = bytes.fromhex((digits + b"0" * (len(digits) % 2)).decode("ascii"))
    else:
        def plain(escape: re.Match) -> bytes:
            code = escape.group(1)
            if code[:1].isdigit():
                return bytes([int(code, 8) & 0xFF])
            return b"" if code in (b"\n", b"\r", b"\r\n") else _PDF_ESCAPES.get(code, code)
        value = _PDF_ESCAPE.sub(plain, raw[1:-1])
    if value.startswith(b"\xfe\xff"):
        return value[2:].decode("utf-16-be", errors="replace")
    return value.decode("latin-1")


# The verdicts that say the slide check was not run or cannot be read, as against one
# it gave: such a browser has not judged the deck, and the next one is asked.
_UNREAD = ("The PDF carries no title, so the slide check cannot be read from it.",
           "The slide check did not run under the print styles in this browser.",
           "The PDF's title is not the deck's own, so the slide check cannot be read from it.")


def verdict_unread(pdf: Path, own: str) -> str | None:
    """Why a printed deck carries no verdict from the slide check; None when it carries one."""
    said = slide_verdict(pdf, own)
    return said[0] if said and said[0] in _UNREAD else None


def slide_verdict(pdf: Path, own: str) -> list[str]:
    """Why the slide check refuses a printed deck; an empty list when it passed.

    The verdict is the PDF's title (see DECK_GUARD): the deck's own title, `own`, when
    every slide was found in order under the print styles, SLIDE_CHECK and the reasons
    when not. No title, the title the copy was loaded with, or any other title means
    the check cannot be shown to have run, and that refuses the deck too.
    """
    title = pdf_title(pdf)
    if title is None:
        return [_UNREAD[0]]
    title = _one_line(title)
    if title.startswith(SLIDE_CHECK):
        said = title[len(SLIDE_CHECK):].strip()
        if not said or said == SLIDE_CHECK_NOT_RUN:
            return [_UNREAD[1]]
        return [said]
    if title != own:
        return [_UNREAD[2]]
    return []


def slide_count(html: Path) -> int:
    """How many slides a deck has: its <section class="slide"> elements."""
    return len(Page.read(html).slides())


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
def prepared_html(html: Path, photos: list[Path], copy: str | None = None) -> Iterator[Path]:
    """Put the page a browser is given beside its source, and take it away afterwards.

    For a deck or a survey report that is `copy`, the publisher's own writing of the
    page (render_copy). For any other page it is the same portable page that is used
    for the HTML fallback.
    """
    text = inline_pack(html, photos) if copy is None else copy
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


# Whether an image file holds the whole image its name says. Only the standard library is
# at hand, so each check walks the file's own structure: a file that is empty, cut short,
# damaged, or another kind of file under the name prints as a broken image, or as nothing.

# The bit depths each PNG colour type allows, and its channels.
_PNG_KINDS = {0: ((1, 2, 4, 8, 16), 1), 2: ((8, 16), 3), 3: ((1, 2, 4, 8), 1), 4: ((8, 16), 2), 6: ((8, 16), 4)}
# Adam7: where each pass starts and its step, across and down.
_ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))


def _png_opens(data: bytes) -> bool:
    """Every chunk whole with its CRC; an IHDR a browser accepts first, IEND last, a palette
    before the image data when the colour type needs one; and the image data inflates to at
    least the size the header gives."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    at, kinds, packed = 8, [], []
    while at + 12 <= len(data):
        size = int.from_bytes(data[at:at + 4], "big")
        kind, body = data[at + 4:at + 8], data[at + 8:at + 8 + size]
        if len(body) != size or at + 12 + size > len(data):
            return False
        if zlib.crc32(kind + body) != int.from_bytes(data[at + 8 + size:at + 12 + size], "big"):
            return False
        kinds.append(kind)
        if kind == b"IDAT":
            packed.append(body)
        at += 12 + size
        if kind == b"IEND":
            break
    if not kinds or kinds[0] != b"IHDR" or kinds[-1] != b"IEND" or b"IDAT" not in kinds:
        return False
    if int.from_bytes(data[8:12], "big") != 13:
        return False
    width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    depth, colour, compression, filtering, interlace = data[24:29]
    if (not width or not height or colour not in _PNG_KINDS or depth not in _PNG_KINDS[colour][0]
            or compression or filtering or interlace not in (0, 1)):
        return False
    if colour == 3 and (b"PLTE" not in kinds or kinds.index(b"PLTE") > kinds.index(b"IDAT")):
        return False
    channels = _PNG_KINDS[colour][1]

    def row_bytes(pixels: int) -> int:
        return 1 + (pixels * channels * depth + 7) // 8
    if interlace:
        needed = 0
        for x0, y0, dx, dy in _ADAM7:
            across = (width - x0 + dx - 1) // dx if width > x0 else 0
            down = (height - y0 + dy - 1) // dy if height > y0 else 0
            needed += down * row_bytes(across) if across and down else 0
    else:
        needed = height * row_bytes(width)
    # Inflate in pieces and count, so a large photo is never held whole a second time.
    inflate, got, pending = zlib.decompressobj(), 0, b"".join(packed)
    try:
        while pending:
            got += len(inflate.decompress(pending, 1 << 20))
            pending = inflate.unconsumed_tail
        got += len(inflate.flush())
    except zlib.error:
        return False
    return inflate.eof and got >= needed


def _jpeg_opens(data: bytes) -> bool:
    """Start, a frame with a width, a scan, and the end-of-image mark after it."""
    if not data.startswith(b"\xff\xd8"):
        return False
    at, frame = 2, False
    while at + 4 <= len(data):
        if data[at] != 0xFF:
            return False
        marker = data[at + 1]
        if marker == 0xFF:
            at += 1
            continue
        size = int.from_bytes(data[at + 2:at + 4], "big")
        if size < 2 or at + 2 + size > len(data):
            return False
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            frame = size >= 8 and int.from_bytes(data[at + 7:at + 9], "big") > 0
        if marker == 0xDA:
            return frame and b"\xff\xd9" in data[at + 2 + size:]
        at += 2 + size
    return False


def _lzw_pixels(code_size: int, packed: bytes, enough: int) -> int:
    """How many pixels a GIF frame's LZW data decodes to (stopping once `enough` is reached),
    or -1 when the codes are not a valid LZW stream. Only lengths are kept, not pixels."""
    if not 2 <= code_size <= 8:
        return -1
    clear, end = 1 << code_size, (1 << code_size) + 1
    lengths = [1] * clear + [0, 0]
    width, following, previous = code_size + 1, end + 1, None
    pixels, bits, held = 0, 0, 0
    for byte in packed:
        bits |= byte << held
        held += 8
        while held >= width:
            code = bits & ((1 << width) - 1)
            bits >>= width
            held -= width
            if code == clear:
                del lengths[end + 1:]
                width, following, previous = code_size + 1, end + 1, None
                continue
            if code == end:
                return pixels
            if previous is None:
                if code >= clear:
                    return -1
                pixels += 1
            elif code < following and code != clear and code != end:
                pixels += lengths[code]
                if following < 4096:
                    lengths.append(lengths[previous] + 1)
                    following += 1
            elif code == following and following < 4096:
                lengths.append(lengths[previous] + 1)
                following += 1
                pixels += lengths[code]
            else:
                return -1
            previous = code
            if following == 1 << width and width < 12:
                width += 1
            if pixels >= enough:
                return pixels
    return pixels


def _gif_opens(data: bytes) -> bool:
    """The header and a screen with a size, then blocks that fit up to the trailer, among
    them at least one frame; the first frame's data decodes to all of its pixels."""
    if data[:6] not in (b"GIF87a", b"GIF89a") or len(data) < 13:
        return False
    if not int.from_bytes(data[6:8], "little") or not int.from_bytes(data[8:10], "little"):
        return False
    at = 13 + (3 * 2 ** ((data[10] & 7) + 1) if data[10] & 0x80 else 0)

    def blocks(at: int):
        """The sub-blocks from `at`: their data joined, and where the next block starts."""
        parts = []
        while at < len(data):
            size = data[at]
            at += 1
            if not size:
                return b"".join(parts), at
            if at + size > len(data):
                return None, at
            parts.append(data[at:at + size])
            at += size
        return None, at
    frames = 0
    while at < len(data):
        kind = data[at]
        if kind == 0x3B:
            return frames > 0
        if kind == 0x21 and at + 1 < len(data):
            body, at = blocks(at + 2)
            if body is None:
                return False
        elif kind == 0x2C and at + 10 <= len(data):
            across, down = int.from_bytes(data[at + 5:at + 7], "little"), int.from_bytes(data[at + 7:at + 9], "little")
            flags = data[at + 9]
            at += 10 + (3 * 2 ** ((flags & 7) + 1) if flags & 0x80 else 0)
            if at >= len(data) or not across or not down:
                return False
            code_size = data[at]
            body, at = blocks(at + 1)
            if body is None:
                return False
            if not frames and _lzw_pixels(code_size, body, across * down) < across * down:
                return False
            frames += 1
        else:
            return False
    return False


def _webp_frame(kind: bytes, body: bytes) -> bool:
    """A shown VP8 key frame with its start code, a size, and its first partition and the
    encoded pixels after it inside the chunk; or a VP8L image (version 0) with its signature
    and data after its header. A frame header alone describes pixels it does not hold."""
    if kind == b"VP8 ":
        if len(body) < 10 or body[3:6] != b"\x9d\x01\x2a":
            return False
        tag = int.from_bytes(body[:3], "little")
        first = (tag >> 5) & 0x7FFFF
        return (not tag & 1 and bool(tag & 0x10) and first > 0 and 10 + first < len(body)
                and int.from_bytes(body[6:8], "little") & 0x3FFF > 0
                and int.from_bytes(body[8:10], "little") & 0x3FFF > 0)
    if kind == b"VP8L":
        return len(body) > 5 and body[0] == 0x2F and not body[4] >> 5
    return False


def _webp_chunks(data: bytes, at: int, end: int):
    """The chunks from `at` to `end` as (kind, body), or None when one does not fit."""
    found = []
    while at < end:
        if at + 8 > end:
            return None
        kind, size = data[at:at + 4], int.from_bytes(data[at + 4:at + 8], "little")
        if at + 8 + size > end:
            return None
        found.append((kind, data[at + 8:at + 8 + size]))
        at += 8 + size + (size & 1)
    return found


def _webp_opens(data: bytes) -> bool:
    """RIFF as long as it says, chunks that fit, and an image: a VP8 or VP8L chunk, at the top
    or inside the first animation frame. A VP8X alone describes an image it does not hold."""
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return False
    end = 8 + int.from_bytes(data[4:8], "little")
    if end > len(data):
        return False
    chunks = _webp_chunks(data, 12, end)
    if not chunks:
        return False
    for kind, body in chunks:
        if kind in (b"VP8 ", b"VP8L"):
            return _webp_frame(kind, body)
        if kind == b"ANMF":
            inner = _webp_chunks(body, 16, len(body)) if len(body) > 16 else None
            return bool(inner) and any(_webp_frame(k, b) for k, b in inner)
    return False


def _avif_opens(data: bytes) -> bool:
    """An ftyp that lists avif or avis among its brands, then boxes that fit, meta among them."""
    boxes, at = [], 0
    while at + 8 <= len(data):
        size = int.from_bytes(data[at:at + 4], "big")
        kind = data[at + 4:at + 8]
        if size == 1:
            if at + 16 > len(data):
                return False
            size = int.from_bytes(data[at + 8:at + 16], "big")
        elif size == 0:
            size = len(data) - at
        if size < 8 or at + size > len(data):
            return False
        boxes.append((kind, data[at + 8:at + size]))
        at += size
    if at != len(data) or not boxes or boxes[0][0] != b"ftyp" or len(boxes[0][1]) < 8:
        return False
    body = boxes[0][1]
    brands = {body[:4]} | {body[i:i + 4] for i in range(8, len(body) - 3, 4)}
    kinds = {kind for kind, _ in boxes[1:]}
    # The pixels sit in an mdat box, or in an idat inside meta: without either, a file cut
    # before them still has its brand and its description of the image.
    pixels = any(kind == b"mdat" and body for kind, body in boxes) or any(
        kind == b"meta" and b"idat" in body for kind, body in boxes)
    return bool(brands & {b"avif", b"avis"}) and bool(kinds & {b"meta", b"moov"}) and pixels


def _ico_opens(data: bytes) -> bool:
    """The icon header, and each image the directory names inside the file."""
    if data[:4] != b"\x00\x00\x01\x00" or len(data) < 6:
        return False
    count = int.from_bytes(data[4:6], "little")
    if not count or 6 + 16 * count > len(data):
        return False
    for i in range(count):
        entry = data[6 + 16 * i:22 + 16 * i]
        size, offset = int.from_bytes(entry[8:12], "little"), int.from_bytes(entry[12:16], "little")
        if not size or offset + size > len(data):
            return False
    return True


def _svg_opens(data: bytes) -> bool:
    """Well-formed XML whose root is an <svg> in the SVG namespace, as a browser needs it to
    draw anything.

    Entity declarations (Illustrator writes its namespaces as entities) are read only by an
    expat that limits how far they may expand, 2.4.1 and later; an older one refuses them
    before they are expanded, as they are how a small file grows without end."""
    parser = xml.parsers.expat.ParserCreate(namespace_separator=" ")
    root: list[str] = []

    def refuse(*_args) -> None:
        raise ValueError("an entity declaration")

    def doctype(_name, _system, _public, internal_subset) -> None:
        if internal_subset:
            refuse()

    def start(name, _attrs) -> None:
        if not root:
            root.append(name)
    if xml.parsers.expat.version_info < (2, 4, 1):
        parser.StartDoctypeDeclHandler = doctype
        parser.EntityDeclHandler = refuse
    parser.StartElementHandler = start
    try:
        parser.Parse(data, True)
    except (xml.parsers.expat.ExpatError, ValueError):
        return False
    return root == ["http://www.w3.org/2000/svg svg"]


_IMAGE_CHECKS = {".png": _png_opens, ".jpg": _jpeg_opens, ".jpeg": _jpeg_opens, ".gif": _gif_opens,
                 ".webp": _webp_opens, ".avif": _avif_opens, ".ico": _ico_opens, ".svg": _svg_opens}


def _opens(path: Path, data: bytes) -> bool:
    """Whether an image file holds the whole image its name says, as far as its structure shows."""
    check = _IMAGE_CHECKS.get(path.suffix.lower())
    return check(data) if check else bool(data)


def _data_uri(path: Path) -> str:
    data = path.read_bytes()
    if path.suffix.lower() in _IMAGE_TYPES and not _opens(path, data):
        raise ValueError(f"{path.name} is not an image that opens (it is empty, cut short or "
                         f"another kind of file): replace it or take it out")
    return f"data:{_MIME[path.suffix.lower()]};base64," + base64.b64encode(data).decode("ascii")


class _Pack:
    """Embeds what one page refers to: the brand pack, its draft folder, approved photos."""

    def __init__(self, html: Path, approved_photos: Sequence[Path] = ()):
        if not BRAND_DIR.is_dir():
            raise ValueError("the plugin is missing its bundled brand pack")
        self.draft = html.resolve().parent
        self.photos: dict[str, Path] = {}
        for path in approved_photos:
            path = path.resolve()
            if path.suffix.lower() not in _PHOTO_TYPES:
                raise ValueError("--photo requires a PNG, JPEG, GIF, WebP or AVIF image")
            self.photos[path.as_uri()] = path

    def urls(self, content: str, base: Path) -> str:
        def url(match: re.Match[str]) -> str:
            target = _asset(match.group(2), base, self.draft, _CSS_ASSET_TYPES, self.photos)
            return f'url("{_data_uri(target)}")' if target else match.group(0)
        return _URL_REF.sub(url, content)

    def css(self, content: str, base: Path, depth: int = 0) -> str:
        def imported(match: re.Match[str]) -> str:
            if depth >= 4:
                raise ValueError("stylesheet imports exceed four levels")
            target = _asset(match.group(1), base, self.draft, {".css"}, {})
            if target is None:
                raise ValueError("stylesheet imports must refer to a local CSS file")
            return self.css(target.read_text(encoding="utf-8-sig"), target.parent, depth + 1)
        # The CSS import's URL names a stylesheet, not a font or an image.
        parts = []
        cursor = 0
        for match in _CSS_IMPORT.finditer(content):
            parts.extend((self.urls(content[cursor:match.start()], base), match.group(0)))
            cursor = match.end()
        return _CSS_IMPORT.sub(imported, "".join(parts) + self.urls(content[cursor:], base))

    def sheet(self, href: str) -> str | None:
        """The style sheet a link names, with what it refers to embedded; None when it is not local."""
        target = _asset(href, self.draft, self.draft, {".css"}, {})
        return None if target is None else self.css(target.read_text(encoding="utf-8-sig"), target.parent)

    def image(self, ref: str) -> str | None:
        if ref.strip().lower().startswith("data:"):
            return _inline_image(ref)
        target = _asset(ref, self.draft, self.draft, _IMAGE_TYPES, self.photos)
        return _data_uri(target) if target else None


def _inline_image(ref: str) -> str:
    """A data: image, checked as its file would be: a type the publisher checks, and bytes
    that hold the whole image. Anything else is refused."""
    head, comma, payload = ref.strip()[5:].partition(",")
    kind = head.split(";")[0].strip().lower()
    suffix = next((ending for ending, mime in _MIME.items() if mime == kind and ending in _IMAGE_TYPES), None)
    if not comma or suffix is None:
        raise ValueError(f"an inline image of a type the publisher does not check ({kind or 'no type'}): "
                         f"use a PNG, JPEG, GIF, WebP, AVIF or SVG file instead")
    try:
        if any(part.strip().lower() == "base64" for part in head.split(";")[1:]):
            data = base64.b64decode(re.sub(r"[ \t\n\r\f]", "", unquote(payload)), validate=True)
        else:
            data = urllib.parse.unquote_to_bytes(payload)
    except ValueError:
        raise ValueError("an inline image whose data cannot be read: replace it with the image file") from None
    if not _opens(Path("inline" + suffix), data):
        raise ValueError("an inline image that is not an image that opens (it is empty, cut short or "
                         "damaged): replace it with the image file or take it out")
    return ref


# Attributes a browser reads as an address. An address is a local file when its scheme
# is "file:", read the way a browser reads it (see _plain_link); in any other attribute,
# alt text included, "file://" is words.
_URL_ATTRIBUTES = frozenset(("href", "src", "srcset", "imagesrcset", "poster", "data", "action",
                             "formaction", "xlink:href", "background", "cite", "longdesc",
                             "manifest", "ping"))


def _bare(address: str) -> str:
    return "".join(ch for ch in address if ord(ch) > 32 and ch != "\x7f").lower()


def _loads_a_file(name: str, value: str) -> bool:
    """Does this attribute make the browser load a local file?"""
    if name == "style":
        return bool(re.search(r"""file:\s*[/\\]""", html_parser.unescape(value), re.IGNORECASE))
    if name not in _URL_ATTRIBUTES:
        return False
    if name.endswith("srcset"):
        addresses = [part.split()[0] for part in value.split(",") if part.split()]
    else:
        addresses = value.split() if name == "ping" else [value]
    return any(_bare(address).startswith("file:") for address in addresses)


def _no_file_urls(text: str) -> str:
    # Reject leftover file URLs in links and unsupported resource attributes such as srcset.
    if re.search(r"""file:\s*[/\\]""", html_parser.unescape(text), re.IGNORECASE):
        raise ValueError("a local file URL is still present; use --photo for an approved image")
    return text


def inline_pack(html: Path, approved_photos: Sequence[Path] = ()) -> str:
    """Embed portable assets. Never copy an unresolved local path into a handover.

    This works on the file's text, for a page that is published as it is written (a
    one-pager, a social image). A deck and a survey report are packed from their
    parsed tree instead: see render_copy.
    """
    pack = _Pack(html, approved_photos)
    text = html.read_text(encoding="utf-8-sig")

    def stylesheet(match: re.Match[str]) -> str:
        href = _HREF_VALUE.search(match.group(0))
        css = pack.sheet(href.group(1)) if href else None
        return match.group(0) if css is None else f"<style>\n{css}\n</style>"

    def script(match: re.Match[str]) -> str:
        target = _asset(match.group(1), pack.draft, pack.draft, {".js"}, {})
        if target is None:
            return match.group(0)
        code = target.read_text(encoding="utf-8-sig")
        return "<script>\n" + re.sub(r"</script", lambda m: "<\\/" + m.group(0)[2:],
                                     code, flags=re.IGNORECASE) + "\n</script>"

    def attribute(match: re.Match[str]) -> str:
        uri = pack.image(match.group(2))
        return match.group(1) + uri + match.group(3) if uri else match.group(0)

    text = _LINK_TAG.sub(stylesheet, text)
    text = _SCRIPT_TAG.sub(script, text)
    text = _SRC_REF.sub(attribute, text)
    return _no_file_urls(pack.css(text, pack.draft))


def render_copy(page: Page, html: Path, photos: Sequence[Path] = (), check: str | None = None) -> str:
    """A checked deck or report as the publisher writes it out: the only form that leaves.

    The browser prints this, and it is what is handed over when no browser works. It is
    written from the parsed tree (Page.markup), so it holds what was checked and nothing
    else: no comment, nothing left open, every style sheet and image embedded from the
    element that names it and not from a search of the text.

    `check` is a deck's own title, for the copy a browser prints. That copy carries the
    refusing title in its <title> from the first byte, and the slide check after
    everything the page wrote, as the last thing in the file (see DECK_GUARD). The
    guard is appended to the finished text; nothing looks for a place to put it.
    """
    pack = _Pack(html, photos)

    def packed(node: Node) -> tuple[str, dict[str, str], str | None]:
        attrs = dict(node.attrs)
        if node.tag == "link" and "stylesheet" in attrs.get("rel", "").lower().split():
            css = pack.sheet(attrs.get("href", ""))
            if css is not None:
                return "style", {}, f"\n{css}\n"
        if node.tag == "style":
            return "style", attrs, pack.css(node.text(), pack.draft)
        if node.tag == "img" and attrs.get("src"):
            attrs["src"] = pack.image(attrs["src"]) or attrs["src"]
        return node.tag, attrs, None

    def checked(node: Node) -> tuple[str, dict[str, str], str | None]:
        # A local file URL is refused where it loads something: an address in an
        # attribute, a style, a style sheet, a script. In the page's words and in alt
        # text it is text: "I learned what a file:// URL is" is somebody's words.
        tag, attrs, raw = packed(node)
        if any(_loads_a_file(name, value) for name, value in attrs.items()):
            raise ValueError("a local file URL is still present; use --photo for an approved image")
        _no_file_urls(raw if raw is not None else node.text() if tag in _RAW_TEXT else "")
        return tag, attrs, raw

    title = None if check is None else f"{SLIDE_CHECK} {SLIDE_CHECK_NOT_RUN}"
    text = page.markup(checked, title).rstrip()
    return text + deck_guard(check) if check is not None else text + "\n"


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
        # The page is local files: the browser's own background calls (update checks,
        # Safe Browsing lists, component downloads) are not needed and only slow a fresh
        # profile's start. They are off for this one launch; no installed browser changes.
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
               "--no-default-browser-check", "--disable-background-networking",
               "--disable-component-update", *_sandbox_flags(),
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
               settle: bool = False, unread=None) -> str:
    """Print with the first browser that works inside the budget; return which one.

    `settle` lets the page finish loading its fonts and running its script before the
    print; only a deck asks for it. `unread`, for a deck, says why a printed PDF carries
    no verdict from the slide check (verdict_unread): that browser has not judged the
    deck, so the next one is asked. When none gives a verdict, the last PDF stands and
    the deck is refused on it, as before.
    """
    reasons = []
    held, hold = None, pdf.with_name(pdf.stem + ".unread" + pdf.suffix)
    for browser in browsers:
        if _seconds_left(deadline) < MIN_ATTEMPT_SECONDS:
            reasons.append("the time budget ran out")
            break
        try:
            render(browser, html, pdf, deadline, settle)
        except BrowserFailed as error:
            pdf.unlink(missing_ok=True)
            reasons.append(str(error))
            continue
        why = unread(pdf) if unread else None
        if why is None:
            hold.unlink(missing_ok=True)
            return browser
        pdf.replace(hold)
        held = browser
        reasons.append(f"{Path(browser).name}: {why}")
    if held is not None:
        hold.replace(pdf)
        return held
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


def _built_body(dom: str) -> Node | None:
    """The <body> of a page as the browser wrote it out: the one directly under <html>.

    The same letters in a comment, an attribute, a script or anything nested deeper are
    not the body, so the marks fit.js leaves are read from the parsed page, never
    searched for in its text.
    """
    top = Page(dom).root
    for holder in [top, *(node for node in top.elements() if node.tag == "html")]:
        for node in holder.elements():
            if node.tag == "body":
                return node
    return None


def fit_failure(dom: str, force: bool = False) -> str | None:
    """Why this page must not be delivered, or None if it may be.

    Two different failures, and telling them apart is the point. `data-fit="done"`
    missing means fit.js never ran at all — a fonts or script problem, and the headline
    was never measured. `data-overflow="1"` means it was measured and did not fit even
    at the type floor, which is a word count problem and nothing else.
    """
    body = _built_body(dom)
    if body is None or body.attrs.get("data-fit") != "done":
        return ("fit.js never ran, so the headline was never measured — check that the "
                "template's links to the brand pack are intact")
    if body.attrs.get("data-overflow") == "1" and not force:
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
                   why: str, copies: dict[str, str] | None = None) -> int:
    """No PDF or PNG could be made: leave the HTML where the user will find it, and say
    in one line what to do with it.

    No silent failure and no half-delivery. What is handed over is NOT a finished
    deliverable, so it does not get the SAVED token an agent reports as delivered.
    It is, however, a file the user can open and print themselves: the brand pack is
    embedded (see inline_pack), not linked. A deck or a survey report is handed over as
    the publisher wrote it out after checking it (`copies`, see render_copy).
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
        page = (copies or {}).get(html) or inline_pack(source, args.photo)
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
    ap.add_argument("--report", action="store_true",
                    help="one HTML file is the survey report: held to the shipped report "
                         "template, printed as one page")
    args = ap.parse_args()

    if args.report and (args.deck or args.png or args.carousel or args.force or args.labels
                        or len(args.html) != 1):
        print("! --report takes one HTML file and no --deck, --png, --carousel, --force or "
              "--labels: the survey report is one page, named Report", file=sys.stderr)
        return 1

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
    elif args.report:
        labels = ["Report"]
    else:
        labels = ["Sheet", "Card"]

    if len(labels) < len(args.html):
        print(f"! {len(args.html)} files but {len(labels)} labels — pass --labels",
              file=sys.stderr)
        return 1

    # Each page is parsed once, and everything below is decided on that tree (see Page).
    pages = {html: Page.read(Path(html)) for html in args.html}
    scans = {html: _scan_page(pages[html]) for html in args.html}
    if any(found for found, _ in scans.values()):
        for html, (found, _) in scans.items():
            if found:
                marks = (f"; {QUOTE_MARK} is read only on the template's quote element (a "
                         f'<blockquote>, or the <p> inside <div class="quote">), for one quote of '
                         f"at most {QUOTE_LENGTH} characters, and {NAME_MARK} only on a <span> "
                         f"in the text, for one short name that is more than such a word"
                         if any(f"{mark} on " in problem for problem in found
                                for mark in (QUOTE_MARK, NAME_MARK)) else "")
                plain = ("; the title and text such as alt are plain text, with no mark and no "
                         "tag in them" if any(problem.startswith("markup in ") for problem in found)
                         else "")
                print(f"REJECTED {html}  (still carries {', '.join(found)} — fill or remove "
                      f"every slot, and keep review status and gaps for the chat reply; "
                      f"reword a line of your own that holds TBD, TODO or lorem ipsum"
                      f"{marks}{plain}; nothing was delivered)")
        return 3

    # The topic becomes the file name the client sees: plain text, like the title.
    in_topic = topic_problems(args.topic, [name for _, names in scans.values() for name in names])
    if in_topic:
        print(f"REJECTED --topic {args.topic!r}  (the file name would carry "
              f"{', '.join(sorted(set(in_topic)))} — the topic is plain text: no slot, no tag, "
              f"and TBD, TODO or lorem ipsum only as the client name the page marks as "
              f"confirmed; nothing was delivered)")
        return 3

    slides = len(pages[args.html[0]].slides()) if args.deck else 0
    if args.deck and not DECK_SLIDES[0] <= slides <= DECK_SLIDES[1]:
        print(f"REJECTED {args.html[0]}  ({slides} slides; a client deck is "
              f"{DECK_SLIDES[0]} to {DECK_SLIDES[1]} slides, each one "
              f'<section class="slide"> — cut or merge slides; nothing was delivered)')
        return 3

    if args.deck:
        stopped = deck_problems(pages[args.html[0]])
        if stopped:
            print(f"REJECTED {args.html[0]}  ({'; '.join(stopped)}; nothing was delivered)")
            return 3

    # A deck and a survey report keep to their shipped template (template_problems). Each
    # asks for it with its own mode; a label only names the file.
    kinds = {html: "deck" if args.deck else "report" if args.report else None
             for html in args.html}
    changed = 0
    for html, kind in kinds.items():
        differs = template_problems(pages[html], shipped_template(kind)) if kind else []
        if differs:
            changed += 1
            more = f"; and {len(differs) - 6} more" if len(differs) > 6 else ""
            print(f"REJECTED {html}  (differs from the shipped template: {'; '.join(differs[:6])}{more} "
                  f"— a {kind} carries the template's own style block and links, unchanged, and "
                  f"nothing else that styles: no second style element, no other style sheet, no "
                  f"style, hidden, width or height attribute of your own, and every element "
                  f"closed. Copy {TEMPLATES[kind]} again and fill only its content. For a "
                  f"different look, use the explainer-one-pager skill or the trainer's own file; "
                  f"nothing was delivered)")
    if changed:
        return 3

    sources = [Path(path) for path in args.html]
    languages = []
    sizes = set()
    copies: dict[str, str] = {}
    for html, source in zip(args.html, sources):
        page = pages[html]
        if page.lang:
            languages.append(page.lang.lower())
        sizes.add("1x1" if "square" in page.body.classes() else "4x5")
        # Validate all references before writing any output.
        if kinds.get(html):
            copies[html] = render_copy(page, source, args.photo)
        else:
            inline_pack(source, args.photo)
    if args.png:
        if len(sizes) != 1 or (args.size and args.size not in sizes):
            raise ValueError("social template size and --size must agree across all pages")
        args.size = next(iter(sizes))

    folder, surface = output_dir(args.out, sources)
    print(f"SURFACE {surface}")
    print(f"FOLDER {folder}")
    pairs = list(zip(args.html, labels))
    if args.html_only:
        return hand_over_html(pairs, args, folder, stamp, "HTML-only export requested", copies)
    if (platform.system() == "Linux" and any(lang.split("-")[0] == "zh" for lang in languages)
            and not has_hong_kong_font()):
        return hand_over_html(pairs, args, folder, stamp,
                              "no Hong Kong Chinese font was found on this renderer", copies)
    browsers = find_browsers()

    if not browsers:
        return hand_over_html(list(zip(args.html, labels)), args, folder, stamp,
                              "no Chromium-family browser (Chrome, Edge, Brave or "
                              "Chromium) was found", copies)

    if args.png:
        return deliver_pngs(args, browsers, folder, labels, stamp)

    # Render to a scratch file and GATE on the page count before anything reaches the
    # user's folder. A two-page "one-pager" must never land in Downloads, and the agent
    # must never have to delete a failed attempt out of the user's own files. A deck is
    # gated twice: on the verdict the slide check made under print, slide by slide
    # (DECK_GUARD, slide_verdict), and on one page for each slide.
    expected = slides if args.deck else 1
    bad = 0
    deadline = time.monotonic() + TOTAL_SECONDS
    pairs = list(zip(args.html, labels))
    for index, (html, label) in enumerate(pairs):
        failed = None
        own = _one_line(pages[html].title() or "") if args.deck else None
        copy = render_copy(pages[html], Path(html), args.photo, own) if args.deck else copies.get(html)
        with prepared_html(Path(html), args.photo, copy) as src:
            with tempfile.TemporaryDirectory() as scratch:
                tmp_pdf = Path(scratch) / "render.pdf"
                # A browser that fails or hangs costs at most ATTEMPT_SECONDS; when none
                # works inside TOTAL_SECONDS the HTML is handed over instead.
                try:
                    used = render_any(browsers, src, tmp_pdf, deadline,
                                      **({"settle": True,
                                          "unread": lambda pdf: verdict_unread(pdf, own)}
                                         if args.deck else {}))
                    browsers = [used] + [b for b in browsers if b != used]
                except BrowserFailed as error:
                    failed = str(error)
                if failed is None:
                    pages = page_count(tmp_pdf)
                    refused = slide_verdict(tmp_pdf, own) if args.deck else []
                    if pages != expected or refused:
                        bad += 1
                        source = Path(html).resolve()
                        kept = target_path(source.parent, source.stem, label, stamp,
                                           suffix=".rejected.pdf")
                        shutil.copy2(tmp_pdf, kept)
                        if args.deck:
                            said = " ".join(refused) or f"{pages}pp for {slides} slides."
                            print(f"REJECTED {kept}  ({said} Every slide must be exactly one "
                                  f"page as it is printed: no slide is hidden or pushed off "
                                  f"its page, on screen or only in print; none holds too "
                                  f"much (it is taller than one page); nothing on a slide is "
                                  f"wider than the slide. Nothing was delivered. Delete a "
                                  f"slide the deck does not need, cut or shorten what is on a "
                                  f"full one, do not shrink the type, then run again)")
                        else:
                            print(f"REJECTED {kept}  ({pages}pp, expected 1 — nothing was "
                                  f"delivered; cut content, do not shrink the type, then run again)")
                        continue
                    pdf = target_path(folder, args.topic, label, stamp)
                    shutil.copy2(tmp_pdf, pdf)
        if failed is not None:
            return hand_over_html(pairs[index:], args, folder, stamp, failed, copies)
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
