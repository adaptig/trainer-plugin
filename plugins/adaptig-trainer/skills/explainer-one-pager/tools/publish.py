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
it is a placeholder, and a client's name that the trainer has confirmed
(data-confirmed-name) may hold such a word. A mark covers that one quote or that one
name, never what stands around it. The document title, text attributes such as alt,
and --topic (it becomes the file name) are plain text: no mark works there, and markup
written there is refused. See page_problems.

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
# less. It travels in the PDF's title, which the browser reads after the check. The
# copy's title is SLIDE_CHECK from the moment it loads; only a check that ran under
# print and found nothing puts the deck's own title back, and a check that found
# something leaves the reasons there. The publisher reads the title of the PDF
# (slide_verdict) and saves the deck only when it is the deck's own again, letter for
# letter. So it fails closed: a browser that never reports the switch to print, that
# writes no title, or that writes some other title, saves no deck.
DECK_PAGE = (1280, 720)
SLIDE_CHECK = "adaptig-slide-check:"
SLIDE_CHECK_NOT_RUN = "not run"
DECK_GUARD = """
<script>
(function () {
  var PAGE_W = %(width)d, PAGE_H = %(height)d, TOKEN = "%(token)s";
  var media = window.matchMedia("print");
  var title = document.title;
  document.title = TOKEN + " %(not_run)s";  // refused until the check below says otherwise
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
    document.title = bad.length ? TOKEN + " " + bad.join(" ") : title;
  }
  if (media.addEventListener) media.addEventListener("change", check);
  else if (media.addListener) media.addListener(check);
})();
</script>
""" % {"width": DECK_PAGE[0], "height": DECK_PAGE[1], "token": SLIDE_CHECK,
       "not_run": SLIDE_CHECK_NOT_RUN}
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
#                         writes "I used AI for my TODO list" or "I put [TODO] in a
#                         prompt", and a quote is never reworded for this check. It is
#                         refused only when the whole of it is a placeholder: see
#                         _quote_problems.
#   data-confirmed-name   the client's name, set by the skill only when the trainer has
#                         confirmed a name that holds such a word ("TBD Logistics").
# A mark covers one quote or one name: text with inline tags only, and no longer than a
# quote (one or two sentences) or a name is. On a slide, a table cell with a list in it
# or the body, the mark is refused, so it can never wave through what stands around it.
QUOTE_MARK = "data-quote"
NAME_MARK = "data-confirmed-name"
NAME_LENGTH = 60
QUOTE_LENGTH = 400
_WORD = r"(?:TBD|TODO)"
_ORDER = r"(?:add|insert|fill|confirm|check|replace|write|update|verify|ask|get|find|decide|remove|fix)"
# A whole quote that is a label for whoever fills the page in: "TODO: add a quote",
# "[TBD: quote from the room]", "TODO add a quote here". One group: the marker.
_LABEL = re.compile(rf"^\W*({_WORD})\s*(?:[:：]|\s{_ORDER}\b)", re.IGNORECASE)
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
_INLINE = ("a|abbr|b|bdi|bdo|br|cite|code|dfn|em|i|kbd|mark|q|s|small|span|strong|sub|sup|"
           "u|var|wbr")
_NOT_INLINE = re.compile(rf"</?(?!(?:{_INLINE})\b)[a-zA-Z][^>]*>")
# Plain-text places. The browser shows what is written there letter for letter, a tag
# included, so no mark works there and markup is refused. A confirmed name may stand
# there as plain text, and only when the body marks that exact name.
_TITLE = re.compile(r"<title\b[^>]*>(.*?)</title\s*>", re.IGNORECASE | re.DOTALL)
TEXT_ATTRIBUTES = ("alt", "title", "aria-label", "aria-description", "aria-roledescription",
                   "aria-valuetext", "placeholder", "label", "summary", "value", "srcdoc")
_MARKUP = re.compile(r"</?[a-zA-Z][^<>]*>")
# Text a style writes onto the page: the strings of a `content` declaration.
_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_CONTENT = re.compile(r"\bcontent\s*:([^;}]*)", re.IGNORECASE)
_CSS_STRING = re.compile(r""""((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)'""", re.DOTALL)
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


def _text(markup: str) -> str:
    """The visible text of some markup on one line."""
    return " ".join(html_parser.unescape(_TAG.sub("", markup)).split())


_PLACEHOLDERS = (_SLOT, _REVIEW_WORDING, _STATUS_WORD)


def _quote_problems(inner: str) -> list[str]:
    """What is wrong with one marked quotation; nothing, for somebody's own words.

    One rule. The quote is refused only when the whole of it, spaces, quotation marks
    and punctuation aside, is a placeholder: a slot, a marker word, review wording,
    filler text, or a label such as "TODO: add a quote". A marker inside a longer
    sentence stays, in brackets or not: "I learned to put [TODO] in a prompt".

    The mark is refused on anything that holds more than a quote (see QUOTE_MARK).
    """
    whole = _text(inner.replace("<br", " <br"))
    if _NOT_INLINE.search(inner) or len(whole) > QUOTE_LENGTH:
        return [f"{QUOTE_MARK} on more than a quote"]
    placeholders = [m.group(0).strip() for pattern in _PLACEHOLDERS for m in pattern.finditer(whole)]
    rest = whole
    for pattern in _PLACEHOLDERS:
        rest = pattern.sub(" ", rest)
    if placeholders and not re.search(r"\w", rest):
        return placeholders
    words = [word.lower() for word in re.findall(r"[^\W\d_]+", whole)]
    filler = re.search(r"lorem ipsum", whole, re.IGNORECASE)
    if filler and all(word in _FILLER for word in words):
        return [filler.group(0)]
    label = _LABEL.match(whole)
    return [label.group(1)] if label else []


def plain_text_problems(raw: str, names: Sequence[str], where: str) -> list[str]:
    """What a plain-text place still carries: the title, a text attribute, --topic.

    Nothing is exempt there but a confirmed client name, written as plain text and
    marked in the body (`names`). Markup is refused: it would be shown as it is written.
    """
    shown = " ".join(html_parser.unescape(raw).split())
    found = [m.group(0) for m in _SLOT.finditer(shown)]
    if _MARKUP.search(raw) or _MARKUP.search(shown):
        found.append(f"markup in {where}")
    for name in sorted(set(names), key=len, reverse=True):
        shown = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", shown)
    found.extend(m.group(0).strip() for m in _REVIEW_WORDING.finditer(shown))
    found.extend(m.group(0).strip() for m in _STATUS_LINE.finditer(shown))
    return found


def _scan(html: Path) -> tuple[list[str], list[str]]:
    """What a page still carries, and the client names its body marks as confirmed."""
    try:
        text = html.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [], []
    text = _COMMENT.sub(" ", text)
    # Scripts and styles are not text, but a slot left in one is still a slot, and what
    # a style writes onto the page with `content` is read like any other plain text.
    found, places = [], []
    for part in _NON_TEXT.finditer(text):
        found.extend(slot.group(0) for slot in _SLOT.finditer(part.group(0)))
        if part.group(1).lower() == "style":
            for written in _CSS_CONTENT.finditer(_CSS_COMMENT.sub(" ", part.group(0))):
                places.extend(("a style's content", string.group(1) or string.group(2) or "")
                              for string in _CSS_STRING.finditer(written.group(1)))
    visible = _NON_TEXT.sub(" ", text)
    places.extend(("the title", title.group(1)) for title in _TITLE.finditer(visible))
    visible = _TITLE.sub(" ", visible)
    for tag in _OPEN_TAG.finditer(visible):
        attributes = _attributes(tag)
        places.extend((key, attributes[key]) for key in TEXT_ATTRIBUTES if attributes.get(key))
        if tag.group(1).lower() == "meta" and attributes.get("content"):
            places.append(("content", attributes["content"]))
    names: list[str] = []
    quotes: list[str] = []
    visible = _lift(_lift(visible, NAME_MARK, names), QUOTE_MARK, quotes)
    # The page's own text: strict. A slot in a tag's attribute is found here too.
    found.extend(m.group(0) for m in _SLOT.finditer(visible))
    for line in _lines(visible):
        found.extend(m.group(0).strip() for m in _REVIEW_WORDING.finditer(line))
        found.extend(m.group(0).strip() for m in _STATUS_LINE.finditer(line))
    for quote in quotes:
        found.extend(_quote_problems(quote))
    plain = [_text(name) for name in names]
    for name, written in zip(names, plain):
        found.extend(m.group(0) for m in _SLOT.finditer(name))
        found.extend(m.group(0).strip() for m in _PHRASE.finditer(written))
        found.extend(m.group(0).strip() for m in _STATUS_LINE.finditer(written))
        note = _NAME_NOTE.search(written)
        if note:
            found.append(next(group for group in note.groups() if group))
        if _NOT_INLINE.search(name) or len(written) > NAME_LENGTH or re.search(r"[:：]", written):
            found.append(f"{NAME_MARK} on more than a name")
    if len({written.casefold() for written in plain}) > 1:
        found.append(f"{NAME_MARK} on more than one name")
    for where, raw in places:
        found.extend(plain_text_problems(raw, plain, where))
    return sorted(set(found)), plain


def page_problems(html: Path) -> list[str]:
    """Template slots, review wording or placeholders left in the page.

    In the page's own text a slot, review wording and the marker words are refused
    wherever they stand (_REVIEW_WORDING): a title, a byline and a schedule cell
    included. Two marked elements in the body are read differently:

    - a quotation (QUOTE_MARK) is somebody's own words. It is refused only when the
      whole of it is a placeholder (_quote_problems).
    - a confirmed client name (NAME_MARK) may hold a marker word. It is one short name,
      the same wherever it stands, and never a label, a note or a sentence.

    A mark covers that one quote or name and nothing around it. The document title and
    text attributes are plain text (plain_text_problems): no mark works there.
    """
    return _scan(html)[0]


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


def deck_problems(html: Path) -> list[str]:
    """What stops a deck before any browser runs: each a reason and what to do about it.

    - a slide the source itself hides (hidden_slides);
    - a script, or an attribute that runs one. A deck is plain HTML and CSS, and the
      slide check has to be the last thing that touches a slide before it is printed;
    - no title. The PDF's title is the deck's, and the slide check's verdict is read
      from it (see DECK_GUARD).
    """
    text = _COMMENT.sub(" ", html.read_text(encoding="utf-8", errors="replace"))
    found = []
    hidden = hidden_slides(html)
    if hidden:
        which = ", ".join(f"slide {number}" for number in hidden)
        found.append(f"{which} is hidden — delete a slide the deck does not need, never hide it")
    handlers = any(name.startswith("on") and len(name) > 2
                   for tag in _OPEN_TAG.finditer(text) for name in _attributes(tag))
    if re.search(r"<script\b", text, re.IGNORECASE) or handlers:
        found.append("the deck carries a script — a deck is plain HTML and CSS: take the "
                     "script and any on… attribute out")
    if not own_title(html):
        found.append("the deck has no title — give it one in <title>: it becomes the title "
                     "of the PDF")
    return found


def _one_line(text: str) -> str:
    """Leading and trailing space off and each run of it one space, as a browser reads a title."""
    return re.sub(r"[ \t\n\f\r]+", " ", text).strip(" ")


def own_title(html: Path) -> str:
    """The title a browser gives the page: the text of its <title>, on one line."""
    text = _NON_TEXT.sub(" ", _COMMENT.sub(" ", html.read_text(encoding="utf-8", errors="replace")))
    title = _TITLE.search(text)
    return _one_line(html_parser.unescape(title.group(1))) if title else ""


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


def slide_verdict(pdf: Path, own: str) -> list[str]:
    """Why the slide check refuses a printed deck; an empty list when it passed.

    The verdict is the PDF's title (see DECK_GUARD): the deck's own title, `own`, when
    every slide was found in order under the print styles, SLIDE_CHECK and the reasons
    when not. No title, the title the copy was loaded with, or any other title means
    the check cannot be shown to have run, and that refuses the deck too.
    """
    title = pdf_title(pdf)
    if title is None:
        return ["The PDF carries no title, so the slide check cannot be read from it."]
    title = _one_line(title)
    if title.startswith(SLIDE_CHECK):
        said = title[len(SLIDE_CHECK):].strip()
        if not said or said == SLIDE_CHECK_NOT_RUN:
            return ["The slide check did not run under the print styles in this browser."]
        return [said]
    if title != own:
        return ["The PDF's title is not the deck's own, so the slide check cannot be read from it."]
    return []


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

    scans = {html: _scan(Path(html)) for html in args.html}
    if any(found for found, _ in scans.values()):
        for html, (found, _) in scans.items():
            if found:
                marks = (f"; {QUOTE_MARK} is for one quote (its words and nothing else, at most "
                         f"{QUOTE_LENGTH} characters) and {NAME_MARK} for one short name"
                         if any(" on more than " in problem for problem in found) else "")
                plain = ("; the title and text such as alt are plain text, with no mark and no "
                         "tag in them" if any(problem.startswith("markup in ") for problem in found)
                         else "")
                print(f"REJECTED {html}  (still carries {', '.join(found)} — fill or remove "
                      f"every slot, and keep review status and gaps for the chat reply; "
                      f"reword a line of your own that holds TBD, TODO or lorem ipsum"
                      f"{marks}{plain}; nothing was delivered)")
        return 3

    # The topic becomes the file name the client sees: plain text, like the title.
    in_topic = plain_text_problems(args.topic, [name for _, names in scans.values() for name in names],
                                   "--topic")
    if in_topic:
        print(f"REJECTED --topic {args.topic!r}  (the file name would carry "
              f"{', '.join(sorted(set(in_topic)))} — the topic is plain text: no slot, no tag, "
              f"and TBD, TODO or lorem ipsum only as the client name the page marks as "
              f"confirmed; nothing was delivered)")
        return 3

    slides = slide_count(Path(args.html[0])) if args.deck else 0
    if args.deck and not DECK_SLIDES[0] <= slides <= DECK_SLIDES[1]:
        print(f"REJECTED {args.html[0]}  ({slides} slides; a client deck is "
              f"{DECK_SLIDES[0]} to {DECK_SLIDES[1]} slides, each one "
              f'<section class="slide"> — cut or merge slides; nothing was delivered)')
        return 3

    if args.deck:
        stopped = deck_problems(Path(args.html[0]))
        if stopped:
            print(f"REJECTED {args.html[0]}  ({'; '.join(stopped)}; nothing was delivered)")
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
    # gated twice: on the verdict the slide check made under print, slide by slide
    # (DECK_GUARD, slide_verdict), and on one page for each slide.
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
                    refused = slide_verdict(tmp_pdf, own_title(Path(html))) if args.deck else []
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
