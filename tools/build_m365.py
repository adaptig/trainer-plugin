#!/usr/bin/env python3
"""Write the Microsoft 365 Copilot package from the plugin's skills and steps.

Microsoft 365 Copilot (Cowork) takes a plugin as one ZIP that a trainer uploads:
`manifest.json`, two icons and a `skills/` folder in the Agent Skills format. It runs
skills but not slash commands, so the package carries the skills from `skills/` and
the step skills from `steps/` (written by `tools/build_steps.py`).

Microsoft takes at most 20 skills in one plugin. A step that only starts one skill is
therefore folded into that skill for this package (see `FOLD`): the step's
instructions are added to the end of the skill's page, and the other steps are told
where it went. Nothing is folded in the plugin itself.

Copilot's "Upload skill" box takes one skill at a time and refuses the plugin ZIP, so
each skill and step is also written on its own to `microsoft-365/skills/<name>.zip`:
the same files as in the package, with `SKILL.md` at the root.

Edit the skills or commands, run `python3 tools/build_steps.py`, then
`python3 tools/build_m365.py`. With `--check` it writes nothing and exits 1 when
`microsoft-365/adaptig-trainer.zip` or a skill's ZIP is out of date; the test suite
checks the same.
"""
import io
import json
import re
import runpy
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/adaptig-trainer"
OUT = ROOT / "microsoft-365"
PACKAGE = OUT / "adaptig-trainer.zip"
SKILLS_OUT = OUT / "skills"

# Microsoft's limits for a Cowork plugin (learn.microsoft.com/copilot/cowork/
# cowork-plugin-development, December 2026).
MAX_SKILLS = 20
MAX_COMPANIONS = 20          # files beside SKILL.md, per skill
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_SKILL_BYTES = 10 * 1024 * 1024
MAX_DESCRIPTION = 1024
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

# Left out of the Microsoft package so that each skill stays within 20 files.
LEAVE_OUT = {
    # The LinkedIn image layouts (8 files). Only linkedin-workshop-post uses them, and
    # it then gives the post as text.
    "explainer-one-pager": ("adaptig-brand/layout/social/",),
    # The font files for trainers' own design tools (6 files). The one-pager and the
    # workshop pack keep their own copies.
    "branding-guidelines": ("assets/fonts/",),
}

# Steps that are carried inside the one skill they start, so that the package stays
# within 20 skills. Step name: skill name. A step belongs here only when its command
# does nothing but start that skill; each skill takes one step at most.
FOLD = {
    "client-deck": "client-presentation",
    "client-report": "survey-report",
    "contract": "workshop-contract",
    "feedback": "trainer-feedback",
}

# The file types Copilot Chat takes in an uploaded skill (learn.microsoft.com/plugins/
# build-copilot-chat-skills, "Add supported resources and scripts", November 2026). A
# skill's own ZIP leaves out the rest (fonts, stylesheets, SVG icons): those are for the
# publisher's files, and in Copilot the skills give their text in the chat.
CHAT_TYPES = {
    ".json", ".xml", ".yaml", ".yml", ".ini", ".config", ".utf8", ".docx", ".doc", ".docm",
    ".pdf", ".ppt", ".pptx", ".ppsm", ".xlsx", ".xls", ".xlsm", ".csv", ".tsv", ".txt",
    ".rtf", ".md", ".html", ".htm", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".log",
    ".py", ".js", ".mjs", ".cjs", ".ts", ".mts", ".sh", ".bash",
}

TEXT = {".md", ".json", ".html", ".css", ".js", ".py", ".txt", ".svg"}
STAMP = (2026, 1, 1, 0, 0, 0)  # fixed, so a rebuild changes only what changed

# Keep this unchanged between versions: it is how Microsoft 365 tells this plugin apart
# (the id Microsoft's `atk import openplugin` derived for adaptig-trainer).
APP_ID = "1e9312fc-a1c9-51e6-9d07-2f9d7d992646"


def manifest(skills):
    codex = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
    interface = codex["interface"]
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/teams/v1.28/MicrosoftTeams.schema.json",
        "manifestVersion": "1.28",
        "version": codex["version"],
        "id": APP_ID,
        "developer": {
            "name": "Adaptig",
            "websiteUrl": "https://adaptig.com",
            "privacyUrl": "https://adaptig.com/privacy-policy",
            "termsOfUseUrl": "https://adaptig.com/terms",
        },
        "name": {"short": interface["displayName"], "full": interface["displayName"]},
        "description": {
            "short": "Ten steps from winning a client to sharing the workshop.",
            "full": interface["longDescription"],
        },
        "icons": {"color": "color.png", "outline": "outline.png"},
        "accentColor": interface["brandColor"].upper(),
        "agentSkills": [{"folder": f"./skills/{name}"} for name in skills],
    }


def frontmatter(text):
    """Return the SKILL.md frontmatter as {key: value} for its top-level keys."""
    if not text.startswith("---\n"):
        raise SystemExit("SKILL.md must start with frontmatter")
    block = text.split("---\n", 2)[1]
    fields = {}
    for line in block.splitlines():
        match = re.match(r"^([a-z-]+):\s*(.*)$", line)
        if match:
            fields[match.group(1)] = match.group(2).strip().strip('"')
        elif line.startswith("  ") and re.match(r"^\s+[a-z_-]+:\s*\[", line):
            raise SystemExit("metadata values must be strings, not lists")
    return fields


def say():
    """Return what a trainer says to start each step, from tools/build_steps.py."""
    return runpy.run_path(str(Path(__file__).resolve().parent / "build_steps.py"))["SAY"]


def fold(skill_text, step, step_text, phrase):
    """Return the skill's page with one step's instructions added to the end.

    The description also gets the words a trainer says for the step, so that Copilot
    still finds the skill when they say them.
    """
    _, front, body = skill_text.split("---\n", 2)
    lines = front.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("description: "):
            value = line[len("description: "):].strip()
            quoted = len(value) > 1 and value.startswith('"') and value.endswith('"')
            value = value[1:-1] if quoted else value
            value = f"{value} Also the step “{phrase}”."
            lines[index] = f'description: "{value}"' if quoted else f"description: {value}"
            break
    else:
        raise SystemExit(f"{step}: the skill it folds into has no description")
    step_body = step_text.split("---\n", 2)[2].split("-->", 1)[1].strip()
    return (
        "---\n" + "\n".join(lines) + "\n---\n" + body.rstrip("\n") + "\n\n"
        f"## Started as the step `{step}`\n\n"
        f"In Microsoft 365 Copilot this skill is also the step `{step}`. Microsoft takes at\n"
        "most 20 skills in one plugin, so the step's instructions are here and not in a\n"
        f"skill of their own. When the trainer says “{phrase}”, or another step sends\n"
        "them to this step, follow them. Where they name this skill, they mean the page\n"
        "above.\n\n"
        f"{step_body}\n"
    )


def folded_note():
    """Return the lines that tell a step where the folded steps went."""
    places = "; ".join(f"`{step}` is in the skill `{skill}`" for step, skill in sorted(FOLD.items()))
    return (
        "\n**In Microsoft 365 Copilot, some steps are inside the skill they start.** "
        f"{places}. For one of those steps, open that skill.\n"
    )


def skill_files(folder, leave_out):
    """Yield (path inside the skill, bytes) for one skill, in a stable order."""
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder).as_posix()
        if not path.is_file() or path.name.startswith(".") or "__pycache__" in relative:
            continue
        if any(relative.startswith(prefix) for prefix in leave_out):
            continue
        data = path.read_bytes()
        if path.suffix.lower() in TEXT:
            data = data.replace(b"\r\n", b"\n")
        yield relative, data


def entries():
    """Return {path in the ZIP: bytes} for the whole package, checked against the limits."""
    skills = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
    steps = sorted((PLUGIN / "steps").glob("*/SKILL.md"))
    step_names = {step.parent.name for step in steps}
    skill_names = {skill.parent.name for skill in skills}
    for step, skill in FOLD.items():
        if step not in step_names or skill not in skill_names:
            raise SystemExit(f"FOLD names a step or a skill that is gone: {step} in {skill}")
    if len(set(FOLD.values())) != len(FOLD):
        raise SystemExit("FOLD puts two steps in one skill")
    carried = {skill: step for step, skill in FOLD.items()}
    phrases = say()
    folders = skills + [step for step in steps if step.parent.name not in FOLD]
    names = [skill.parent.name for skill in folders]
    if len(names) > MAX_SKILLS:
        raise SystemExit(f"{len(names)} skills; Microsoft 365 takes at most {MAX_SKILLS}")
    if len(set(names)) != len(names):
        raise SystemExit("a step and a skill share a name")
    for prefix in LEAVE_OUT:
        if prefix not in names:
            raise SystemExit(f"LEAVE_OUT names a skill that is gone: {prefix}")

    files = {}
    for skill in folders:
        name = skill.parent.name
        text = skill.read_text(encoding="utf-8").replace("\r\n", "\n")
        if skill in skills and name in carried:
            step = carried[name]
            step_text = (PLUGIN / "steps" / step / "SKILL.md").read_text(encoding="utf-8")
            text = fold(text, step, step_text.replace("\r\n", "\n"), phrases[step])
            # The folded step's own handoffs (the deck to the contract) need the map too.
            text = text.rstrip("\n") + "\n" + folded_note()
        elif skill in steps and FOLD:
            text = text.rstrip("\n") + "\n" + folded_note()
        fields = frontmatter(text)
        if fields.get("name") != name or not NAME.match(name) or len(name) > 64:
            raise SystemExit(f"{name}: the name must be lowercase-with-hyphens and match its folder")
        if not 0 < len(fields.get("description", "")) <= MAX_DESCRIPTION:
            raise SystemExit(f"{name}: the description must be 1 to {MAX_DESCRIPTION} characters")
        leave_out = LEAVE_OUT.get(name, ())
        for prefix in leave_out:
            if not (skill.parent / prefix).exists():
                raise SystemExit(f"{name}: LEAVE_OUT names a path that is gone: {prefix}")
        own = dict(skill_files(skill.parent, leave_out))
        own["SKILL.md"] = text.encode("utf-8")
        companions = [path for path in own if path != "SKILL.md"]
        if len(companions) > MAX_COMPANIONS:
            raise SystemExit(f"{name}: {len(companions)} files beside SKILL.md; the limit is {MAX_COMPANIONS}")
        if sum(len(own[path]) for path in companions) > MAX_SKILL_BYTES:
            raise SystemExit(f"{name}: more than 10 MB of files beside SKILL.md")
        for path, data in own.items():
            if len(data) > MAX_FILE_BYTES:
                raise SystemExit(f"{name}/{path}: larger than 5 MB")
            files[f"skills/{name}/{path}"] = data

    files["manifest.json"] = (json.dumps(manifest(names), indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    for icon in ("color.png", "outline.png"):
        files[icon] = (OUT / icon).read_bytes()
    return files


def build(files):
    """Return the ZIP bytes, with every file at the root as Microsoft asks."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(files):
            info = zipfile.ZipInfo(path, date_time=STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[path])
    return buffer.getvalue()


def read(package):
    """Return {path: bytes} from an existing package, or None if there is none or it
    does not open (a damaged ZIP is rewritten like an out-of-date one)."""
    if not package.is_file():
        return None
    try:
        with zipfile.ZipFile(package) as archive:
            return {info.filename: archive.read(info) for info in archive.infolist()}
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError):
        return None


def skill_packages(files):
    """Return {ZIP path: {path in the ZIP: bytes}}: each skill's folder from the package
    on its own, with SKILL.md at the root, for the "Upload skill" box, and only the file
    types Copilot Chat takes."""
    packages = {}
    for path, data in files.items():
        if path.startswith("skills/") and Path(path).suffix.lower() in CHAT_TYPES:
            name, inner = path[len("skills/"):].split("/", 1)
            packages.setdefault(SKILLS_OUT / f"{name}.zip", {})[inner] = data
    return packages


def main():
    check = "--check" in sys.argv[1:]
    files = entries()
    wanted = {PACKAGE: files, **skill_packages(files)}
    stale = [path for path in sorted(SKILLS_OUT.glob("*.zip")) if path not in wanted]
    changed = [path for path, contents in wanted.items() if read(path) != contents]
    if not changed and not stale:
        return 0
    if check:
        for path in changed + stale:
            print(f"out of date: {path.relative_to(ROOT)}; run python3 tools/build_m365.py")
        return 1
    SKILLS_OUT.mkdir(exist_ok=True)
    for path in stale:
        path.unlink()
        print(f"removed {path.relative_to(ROOT)}")
    for path in changed:
        path.write_bytes(build(wanted[path]))
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
