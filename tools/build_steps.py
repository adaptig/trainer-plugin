#!/usr/bin/env python3
"""Write the step skills for ChatGPT, Codex and Microsoft 365 Copilot from the Claude commands.

ChatGPT, Codex and Microsoft 365 Copilot load a plugin's skills but not its slash
commands. Each file in `commands/` therefore gets a generated skill in `steps/`,
which the ChatGPT manifest (`.codex-plugin/plugin.json`) lists next to `skills/`
and `tools/build_m365.py` puts in the Microsoft 365 package. Claude and GitHub
Copilot read the commands themselves and not `steps/`, so nothing is listed twice
there.

Edit the command, then run `python3 tools/build_steps.py`. With `--check` it
writes nothing and exits 1 when a step is out of date; the test suite checks
the same thing.
"""
import re
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/adaptig-trainer"
COMMANDS = PLUGIN / "commands"
STEPS = PLUGIN / "steps"

# What a trainer types in ChatGPT or Microsoft 365 Copilot in place of each slash command.
SAY = {
    "start": "Show me the eight steps",
    "win-client": "Help me win a client",
    "discovery-call": "Prepare my discovery call",
    "price-workshop": "Price this workshop",
    "proposal": "Write the proposal",
    "client-deck": "Make the client deck",
    "contract": "Write the contract",
    "agenda": "Make the agenda",
    "prep-workshop": "Prepare the workshop",
    "client-report": "Write the client report",
    "share-workshop": "Share the workshop",
    "feedback": "Send feedback to Adaptig",
}

NOTE = """\
**This step is running in ChatGPT, Codex or Microsoft 365 Copilot.** Slash commands do
not exist here: each step is a skill of this plugin with the same name (`start`, `win-client`,
`discovery-call`, `price-workshop`, `proposal`, `client-deck`, `contract`, `agenda`,
`prep-workshop`, `client-report`, `share-workshop`, `feedback`). When you tell the trainer what
to do next, give them the words in quotation marks to type. Where the text says Claude, Cowork
or Code, it means the assistant and app the trainer is using now. Make a file only when this
app has the tools for it; otherwise give the text in the chat.
"""

# Wording that only makes sense with slash commands. Each must still be in its
# command, so a rewrite of the command cannot silently skip the replacement.
REWORD = {
    "start": (
        ("Help the trainer get started in Claude.", "Help the trainer get started."),
        ("| Step | Command | What you get |", "| Step | Say | What you get |"),
        ("the corresponding command file beside this one",
         "the step skill of that name in this plugin"),
        ("If you cannot read the file, give the\ntrainer its slash command.",
         "If you cannot open that skill, tell the\ntrainer what to say to start it."),
        ("each its own line with the step number, its name\nand its command.",
         "each its own line with the step number, its name\nand what to say."),
    ),
}


def render(command):
    """Return the step skill text for one command file."""
    name = command.stem
    text = command.read_text(encoding="utf-8")
    _, front, body = text.split("---\n", 2)
    description = next(line for line in front.splitlines() if line.startswith("description: "))

    if body.count("$ARGUMENTS") != 1:
        raise SystemExit(f"{command.name}: expected one $ARGUMENTS")
    body = body.replace("$ARGUMENTS", "the trainer's message, and anything they attached.")
    for old, new in REWORD.get(name, ()):
        if old not in body:
            raise SystemExit(f"{command.name}: wording to replace is gone: {old!r}")
        body = body.replace(old, new)
    body = re.sub(r"`/adaptig-trainer:([a-z-]+)`", lambda match: f"“{SAY[match.group(1)]}”", body)
    if "/adaptig-trainer:" in body:
        raise SystemExit(f"{command.name}: a slash command is not in backticks")

    return (
        f"---\nname: {name}\n{description}\n---\n\n"
        f"<!-- Generated from commands/{command.name} by tools/build_steps.py. Do not edit. -->\n\n"
        f"{NOTE}\n{body.lstrip()}"
    )


def main():
    check = "--check" in sys.argv[1:]
    commands = sorted(COMMANDS.glob("*.md"))
    stale = []
    for command in commands:
        target = STEPS / command.stem / "SKILL.md"
        text = render(command)
        if target.is_file() and target.read_text(encoding="utf-8") == text:
            continue
        stale.append(target.relative_to(PLUGIN.parents[1]))
        if not check:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
    extra = sorted(set(path.name for path in STEPS.iterdir()) - set(c.stem for c in commands)) \
        if STEPS.is_dir() else []
    for name in extra:
        print(f"steps/{name} has no command; remove it by hand")
    for path in stale:
        print(("out of date: " if check else "wrote ") + str(path))
    return 1 if (check and stale) or extra else 0


if __name__ == "__main__":
    sys.exit(main())
