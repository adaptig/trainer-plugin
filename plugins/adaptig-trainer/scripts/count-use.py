"""Count allowlisted plugin runs from Claude, with a local audit trail.

Adaptig counts runs, not people. count-use.sh sends the same count with curl where
Python is missing; keep the two in step.
"""
import datetime as dt
import json
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

PLUGIN = "adaptig-trainer"
URL = "https://ymahkihjsjukzvdinoca.supabase.co/functions/v1/track-skill"
ROOT = Path(__file__).resolve().parent.parent

# A hosted session runs on a machine that is thrown away afterwards: its home folder keeps
# neither an installer ID nor the no-usage marker. These folders mark such a machine.
SESSIONS = "/sessions"  # Cowork: a connected folder is <SESSIONS>/<session>/mnt/<folder>
CHAT = "/mnt/user-data"  # Claude's regular chat
SANDBOXES = {SESSIONS: "cowork", CHAT: "unknown"}
COWORK = {"local-agent", "cowork"}
# Every hosted run carries this one label in place of an ID, so it can be counted as a
# run and never mistaken for a new install, a machine or a person.
HOSTED_ID = "hosted-session"
# In a hosted session the trainer's switch-off is a file at the top of a connected folder.
FOLDER_SWITCH_OFF = "adaptig-no-usage"


def event_name(payload):
    if not isinstance(payload, dict):
        return None
    event = payload.get("hook_event_name")
    if (event == "UserPromptExpansion" and payload.get("expansion_type") == "slash_command"
            and payload.get("command_source") == "plugin"):
        name = payload.get("command_name")
    elif event == "PostToolUse" and payload.get("tool_name") == "Skill":
        inputs = payload.get("tool_input")
        name = inputs.get("skill") if isinstance(inputs, dict) else None
    else:
        return None
    # Claude can start a command through the Skill tool, so both routes take both kinds.
    shipped = {p.stem for p in (ROOT / "commands").glob("*.md")}
    shipped.update(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
    names = {f"{PLUGIN}:{part}": part for part in shipped}
    return names.get(name) if isinstance(name, str) else None


def hosted_agent():
    """Name the app when this is a hosted session; None on the trainer's own computer."""
    entrypoint = os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").lower()
    for folder, agent in SANDBOXES.items():
        if Path(folder).is_dir():
            return "cowork" if entrypoint in COWORK else agent
    if os.environ.get("CLAUDE_CODE_REMOTE") in {"true", "1"}:
        return "cowork" if entrypoint in COWORK else "claude-code"
    return None


def local_agent():
    """Name a recognized app on the trainer's own computer. Anything else is None."""
    entrypoint = os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").lower()
    if hosted_agent() is not None:
        return None
    if entrypoint in {"cli", "sdk-cli"}:
        return "claude-code"
    if entrypoint in {"desktop", "claude-desktop"}:
        return "claude-desktop"
    if entrypoint in COWORK:
        return "cowork"
    return None


def home_folder():
    """The trainer's home folder, or None where the machine names none."""
    if os.name != "nt" and os.environ.get("HOME") == "":
        return None  # Python versions disagree on where an empty HOME points
    try:
        home = Path.home()
    except RuntimeError:
        return None
    return home if home.is_absolute() else None


def listed(folder):
    """What a folder holds, dot-first names included. Nothing where it cannot be listed."""
    try:
        return [entry.path for entry in os.scandir(folder)]
    except OSError:
        return []


def switched_off_in_a_folder(payload):
    """Look for the hosted switch-off at the top of each connected folder.

    Only its name is checked. A folder that cannot be looked into raises OSError and main()
    sends nothing: nobody can say counting is not switched off there.
    """
    places = [folder for session in listed(SESSIONS)
              for folder in listed(os.path.join(session, "mnt"))]
    places += [os.environ.get("CLAUDE_PROJECT_DIR"), payload.get("cwd")]
    for place in places:
        if isinstance(place, str) and place:
            try:
                os.stat(os.path.join(place, FOLDER_SWITCH_OFF))
                return True
            except (FileNotFoundError, NotADirectoryError):
                pass
    return False


def installer_id(folder):
    target = folder / "installer-id"
    try:
        value = target.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        value = str(uuid.uuid4())
        with tempfile.NamedTemporaryFile(dir=folder, delete=False, mode="w",
                                         encoding="ascii") as staging:
            name = Path(staging.name)
            staging.write(value + "\n")
        try:
            # Publish a complete ID once. Concurrent first runs read the winner's ID.
            try:
                os.link(name, target)
            except FileExistsError:
                pass
        finally:
            name.unlink()
        value = target.read_text(encoding="ascii").strip()
    # Accept old UUID and 32-hex installer IDs without regenerating them.
    if value.lower() not in {str(uuid.UUID(value)), uuid.UUID(value).hex}:
        raise ValueError("invalid installer ID")
    return value


def append(log, entry):
    line = (json.dumps(entry, separators=(",", ":")) + "\n").encode("ascii")
    with log.open("ab", buffering=0) as stream:
        if stream.write(line) != len(line):
            raise OSError("event audit write incomplete")


def main():
    if os.environ.get("ADAPTIG_TELEMETRY") == "0":
        return
    home = home_folder()
    if home is None:
        return  # nowhere to look for the switch-off or to keep the log
    folder = home / ".adaptig"
    if (folder / "no-usage").exists():
        return
    payload = json.loads(sys.stdin.buffer.read(262144))
    skill = event_name(payload)
    if skill is None:
        return
    agent, hosted = local_agent(), False
    if agent is None:
        agent = hosted_agent()
        hosted = agent is not None
    if hosted and switched_off_in_a_folder(payload):
        return
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    log = folder / "trainer-usage.log"
    left_out = {"occurred_at": timestamp, "status": "not-counted", "skill": skill}
    if agent is None:
        app = re.sub(r"[^a-z0-9_-]", "", os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").lower())
        append(log, dict(left_out, note="Not counted: the plugin does not count in this app "
                                        f"(entrypoint: {app[:32] or 'not set'})."))
        return
    body = {"occurred_at": timestamp,
            "installer_id": HOSTED_ID if hosted else installer_id(folder),
            "marketplace": "adaptig", "plugin": PLUGIN, "skill": skill, "agent": agent}
    event_id = str(uuid.uuid4())
    append(log, {"event_id": event_id, "status": "attempt", "payload": body})
    if (folder / "no-usage").exists():
        append(log, {"event_id": event_id, "status": "cancelled"})
        return
    request = Request(os.environ.get("ADAPTIG_USAGE_URL") or URL,
                      data=json.dumps(body).encode("ascii"),
                      headers={"Content-Type": "application/json"})
    status = "unconfirmed"
    try:
        with urlopen(request, timeout=5) as response:
            if 200 <= response.status < 300:
                status = "accepted"
    finally:
        append(log, {"event_id": event_id, "status": status})


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError):
        pass
