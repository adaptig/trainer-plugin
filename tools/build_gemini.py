#!/usr/bin/env python3
"""Write the Gemini package: the whole plugin as one skill for the Gemini app.

The Gemini app takes a skill as one upload: a ZIP with `SKILL.md` in its main folder and
the files the skill uses beside it, at most 100 MB in all (support.google.com/gemini,
"Create and use skills", December 2026). It runs no slash commands and no hooks, and a
skill's scripts cannot reach the internet. So the package is one skill,
`adaptig-trainer`, whose `SKILL.md` finds the step the trainer asked for. Each step from
`steps/` (written by `tools/build_steps.py`) is a page in `steps/`, and each skill from
`skills/` is a page in `skills/<name>/`, with its Markdown and JSON references. Only the
skill's own page is called `SKILL.md`, so the upload sees one skill, not 24.

Only text goes in. Fonts, images, page templates and the tools that make PDF and PNG
files need a computer with a browser, so in Gemini every step gives its text in the
chat, as each page already says to do where an app has no file tools.

Edit the skills or commands, run `python3 tools/build_steps.py`, then
`python3 tools/build_gemini.py`. With `--check` it writes nothing and exits 1 when
`gemini/adaptig-trainer.zip` is out of date; the test suite checks the same.
"""
import json
import re
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = Path(__file__).resolve().parent
PLUGIN = ROOT / "plugins/adaptig-trainer"
PACKAGE = ROOT / "gemini/adaptig-trainer.zip"

NAME = "adaptig-trainer"
MAX_BYTES = 100 * 1024 * 1024   # every file of one skill together
MAX_DESCRIPTION = 1024
TYPES = {".md", ".json"}         # text the steps read; the rest needs a browser

# The steps in the order a trainer meets them. Every command must be here once.
ORDER = ("start", "win-client", "discovery-call", "price-workshop", "proposal", "client-deck",
         "contract", "agenda", "prep-workshop", "client-report", "share-workshop", "feedback")

M365 = runpy.run_path(str(TOOLS / "build_m365.py"))
STEPS = runpy.run_path(str(TOOLS / "build_steps.py"))

GUIDE = """\
## Reading the pages

- **Steps.** A page that names a step, by its name (`proposal`) or by the words in
  quotation marks (“Write the proposal”), means that step's page in `steps/`; so does
  “the step skill of that name”. When you tell the trainer what to do next, give them
  the words in quotation marks to say.
- **Skills.** A page that names a skill, with or without `adaptig-trainer:` in front,
  means that skill's page in `skills/`: `adaptig-trainer:workshop-proposal` is
  `skills/workshop-proposal/workshop-proposal.md`. Read it and follow it.
- **A skill's files.** A path on a skill's page, such as `references/fees.md`, is in
  that skill's folder: `skills/pricing-explainer/references/fees.md`. “The
  `next-programme.md` reference in the `warm-outreach` skill” is
  `skills/warm-outreach/references/next-programme.md`.
- **The app.** Where a page says Claude, Cowork or Code, it means Gemini.

## What is different in Gemini

- **Text in the chat.** This skill carries the text of every step and skill. It leaves
  out the fonts, images, page templates and the tools that make PDF and PNG files,
  because they need a computer with a browser. Where a page says to make a PDF, a PNG
  or an HTML file, or to run a tool, follow what the page says for an app with no file
  tools: give the text in the chat, ready to paste into Google Docs, Slides or an
  email, and say that no designed file was made here. Do not draw an image with
  Gemini's own image tools instead: they do not know Adaptig's brand.
- **Nothing is sent from here.** The trainer sends every message and posts every post.
  Gemini cannot send feedback to Adaptig either: follow the `trainer-feedback` skill
  where it says what to do when you cannot run commands.
- **Details for this chat only.** Gemini keeps no file between chats. Where a page
  offers to save the trainer's details, use them in this chat only; the trainer gives
  them again in a new chat.
- **No counting.** Adaptig counts nothing that runs in Gemini, so there is nothing to
  switch off.
"""


def fields_of(text, where):
    """Return the frontmatter fields and the body of a page."""
    if not text.startswith("---\n"):
        raise SystemExit(f"{where}: must start with frontmatter")
    _, front, body = text.split("---\n", 2)
    fields = M365["frontmatter"]("---\n" + front + "---\n")
    if not fields.get("description"):
        raise SystemExit(f"{where}: has no description")
    return fields, body.lstrip("\n")


def step_page(name):
    """Return one step's page: the step skill without its frontmatter, its generated
    line and the note for apps with one skill for each step."""
    where = f"steps/{name}/SKILL.md"
    text = (PLUGIN / where).read_text(encoding="utf-8").replace("\r\n", "\n")
    fields, body = fields_of(text, where)
    generated = f"<!-- Generated from commands/{name}.md by tools/build_steps.py. Do not edit. -->\n\n"
    if not body.startswith(generated):
        raise SystemExit(f"{where}: the generated line is gone; run python3 tools/build_steps.py")
    body = body[len(generated):]
    if not body.startswith(STEPS["NOTE"]):
        raise SystemExit(f"{where}: the note for other apps is gone; run python3 tools/build_steps.py")
    body = body[len(STEPS["NOTE"]):].lstrip("\n")
    return (f"# The step `{name}`: “{STEPS['SAY'][name]}”\n\n"
            f"{fields['description']}\n\n{body.rstrip()}\n")


def skill_page(folder):
    """Return one skill's page: its SKILL.md without the frontmatter, under its name."""
    where = f"skills/{folder.name}/SKILL.md"
    fields, body = fields_of((folder / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n"),
                             where)
    if fields.get("name") != folder.name:
        raise SystemExit(f"{where}: the name must match its folder")
    return f"<!-- The skill `{folder.name}` of the Adaptig trainer plugin. -->\n\n" \
           f"> {fields['description']}\n\n{body.rstrip()}\n"


def description():
    """Return the skill's description: what it does and what the trainer says."""
    says = ", ".join(f"“{STEPS['SAY'][name]}”" for name in ORDER)
    return ("The Adaptig trainer plugin as one skill: ten steps from a first message to a client "
            "to sharing the workshop afterwards. Use when an Adaptig trainer wants to see the steps, "
            "win a client or follow up, prepare or recap a discovery call, price a workshop or check "
            "the seat fees, write a proposal, make a client deck, draft the service agreement, make "
            "the agenda, prepare the workshop, turn survey results into a client report, share the "
            f"workshop on LinkedIn or send feedback to Adaptig. The trainer says: {says}.")


def table():
    """Return the table of steps: number, the words to say, and the page."""
    rows = ["| Step | The trainer says | Page |", "|---|---|---|"]
    for name in ORDER:
        command = (PLUGIN / "commands" / f"{name}.md").read_text(encoding="utf-8")
        number = re.search(r"^description: Step (\d+) of 10\. ", command, re.MULTILINE)
        rows.append(f"| {number.group(1) if number else ''} | “{STEPS['SAY'][name]}” | `steps/{name}.md` |")
    return "\n".join(rows) + "\n"


def index(files):
    """Return the list of the skill's pages and each skill's files."""
    lines = ["## Files in this skill", "",
             "- `steps/`: one page for each step, named as in the table above."]
    folders = sorted({path.split("/")[1] for path in files if path.startswith("skills/")})
    for name in folders:
        page = f"skills/{name}/{name}.md"
        own = sorted(path[len(f"skills/{name}/"):] for path in files
                     if path.startswith(f"skills/{name}/") and path != page)
        line = f"- `{page}`"
        if own:
            line += "; its files: " + ", ".join(f"`{path}`" for path in own)
        lines.append(line + ".")
    return "\n".join(lines) + "\n"


def entries():
    """Return {path in the ZIP: bytes} for the Gemini package, checked against its limits."""
    commands = sorted(path.stem for path in (PLUGIN / "commands").glob("*.md"))
    if sorted(ORDER) != commands:
        raise SystemExit("ORDER must name every command once; add a new command to it")
    steps = sorted(path.parent.name for path in (PLUGIN / "steps").glob("*/SKILL.md"))
    if steps != commands:
        raise SystemExit("a step is missing or has no command; run python3 tools/build_steps.py")

    files = {}
    for name in ORDER:
        files[f"steps/{name}.md"] = step_page(name).encode("utf-8")
    for skill in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
        folder = skill.parent
        page = f"skills/{folder.name}/{folder.name}.md"
        for relative, data in M365["skill_files"](folder, ()):
            if relative == "SKILL.md" or Path(relative).suffix.lower() not in TYPES:
                continue
            if Path(relative).name == "SKILL.md":
                raise SystemExit(f"skills/{folder.name}/{relative}: a second SKILL.md would be a second skill")
            files[f"skills/{folder.name}/{relative}"] = data
        if page in files:
            raise SystemExit(f"{page}: the skill already has a file of that name")
        files[page] = skill_page(folder).encode("utf-8")

    version = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    text = description()
    if not 0 < len(text) <= MAX_DESCRIPTION or '"' in text:
        raise SystemExit(f"the description must be 1 to {MAX_DESCRIPTION} characters, without straight quotes")
    if not M365["NAME"].match(NAME):
        raise SystemExit("the skill's name must be lowercase-with-hyphens")
    skill = (
        f'---\nname: {NAME}\ndescription: "{text}"\n---\n\n'
        "<!-- Generated from the plugin's commands and skills by tools/build_gemini.py. Do not edit. -->\n\n"
        "# Adaptig trainer\n\n"
        f"The Adaptig trainer plugin, version {version}, as one skill for Gemini. Ten steps take an\n"
        "Adaptig trainer from the first message to a client to sharing the workshop afterwards.\n"
        "Each step has a page in `steps/`, and the skills the steps use have pages in `skills/`.\n\n"
        "## Start the step the trainer asked for\n\n"
        "Find the step in the table and follow its page in full, from the start. A trainer who is\n"
        "new, asks what this does or gives no task, or whose words fit no step, gets\n"
        "`steps/start.md`: it shows the ten steps and says which step a trainer is at from where\n"
        "they are with a client.\n\n"
        f"{table()}\n{GUIDE}\n{index(files)}"
    )
    files["SKILL.md"] = skill.encode("utf-8")
    if M365["frontmatter"](skill) != {"name": NAME, "description": text}:
        raise SystemExit("SKILL.md: the frontmatter does not read back as written")
    if sum(len(data) for data in files.values()) > MAX_BYTES:
        raise SystemExit("the package is larger than 100 MB")
    return files


def main():
    check = "--check" in sys.argv[1:]
    files = entries()
    if M365["read"](PACKAGE) == files:
        return 0
    if check:
        print(f"out of date: {PACKAGE.relative_to(ROOT)}; run python3 tools/build_gemini.py")
        return 1
    PACKAGE.parent.mkdir(exist_ok=True)
    PACKAGE.write_bytes(M365["build"](files))
    print(f"wrote {PACKAGE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
