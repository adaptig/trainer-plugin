"""Count allowlisted plugin runs from Claude, with a local audit trail.

Adaptig counts runs, not people. count-use.sh sends the same count with curl where
Python is missing; keep the two in step.
"""
import datetime as dt
import glob
import json
import os
import re
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

PLUGIN = "adaptig-trainer"
URL = "https://ymahkihjsjukzvdinoca.supabase.co/functions/v1/track-skill"
ROOT = Path(__file__).resolve().parent.parent

# A hosted session runs on a machine that is thrown away afterwards: its home folder keeps
# neither an installer ID nor the no-usage marker. These folders mark such a machine.
SANDBOXES = {"/sessions": "cowork", "/mnt/user-data": "unknown"}
COWORK = {"local-agent", "cowork"}
# Every hosted run carries this one label in place of an ID, so it can be counted as a
# run and never mistaken for a new install, a machine or a person.
HOSTED_ID = "hosted-session"
# In a hosted session the trainer's switch-off is a file at the top of a connected folder.
CONNECTED_FOLDERS = "/sessions/*/mnt/*"
FOLDER_SWITCH_OFF = "adaptig-no-usage"
# One action can reach the hook twice: as the typed command and as Claude's Skill call.
# Where the app names no prompt, a second sighting this soon is taken to be the same one.
SAME_ACTION_SECONDS = 120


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


def switched_off_in_a_folder(payload):
    """Look for the hosted switch-off in the connected folders. Only its name is checked."""
    places = glob.glob(CONNECTED_FOLDERS)
    places += [os.environ.get("CLAUDE_PROJECT_DIR"), payload.get("cwd")]
    return any((Path(place) / FOLDER_SWITCH_OFF).exists()
               for place in places if isinstance(place, str) and place)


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


def plain(value):
    """Reduce an ID from the host to characters that are safe in a file name."""
    return re.sub(r"[^A-Za-z0-9-]", "", value if isinstance(value, str) else "")[:64]


def claim(mark, text):
    """Publish a complete marker once. False when another sighting already holds it."""
    with tempfile.NamedTemporaryFile(dir=mark.parent, delete=False, mode="w",
                                     encoding="ascii") as staging:
        name = Path(staging.name)
        staging.write(text + "\n")
    try:
        os.link(name, mark)
        return True
    except FileExistsError:
        return False
    finally:
        name.unlink()


def already_counted(folder, payload, skill, now):
    """True when this sighting is the other route's copy of an action already counted."""
    session, prompt = plain(payload.get("session_id")), plain(payload.get("prompt_id"))
    if not session:
        return False
    seen = folder / "seen"
    seen.mkdir(mode=0o700, exist_ok=True)
    for old in seen.iterdir():
        try:
            if now - old.stat().st_mtime > 86400:
                old.unlink()
        except OSError:
            pass
    route = payload["hook_event_name"]
    if prompt:
        # The app names the prompt: each action has its own marker, claimed once and never
        # rewritten, so the two routes agree even when they arrive at the same moment.
        # The first sighting counts; one sighting by the other route is its copy.
        mark = seen / f"{session}.{prompt}.{skill}"
        if claim(mark, route):
            return False
        first = mark.read_text(encoding="ascii").strip()
        return first != route and claim(seen / f"{mark.name}.copy", route)
    # No prompt named: the last sighting and the clock decide. Routes of one action are a
    # model turn apart, so this marker is rewritten without a lock.
    mark, line = seen / f"{session}.{skill}", f"{route} {int(now)}"
    if claim(mark, line):
        return False
    try:
        other, stamp = mark.read_text(encoding="ascii").split()
        repeat = other not in (route, "both") and now - int(stamp) < SAME_ACTION_SECONDS
    except ValueError:
        repeat = False
    # After a copy, both routes have been seen: the next sighting is a new run.
    mark.write_text(f"both {int(now)}\n" if repeat else line + "\n", encoding="ascii")
    return repeat


def append(log, entry):
    line = (json.dumps(entry, separators=(",", ":")) + "\n").encode("ascii")
    with log.open("ab", buffering=0) as stream:
        if stream.write(line) != len(line):
            raise OSError("event audit write incomplete")


def main():
    if os.environ.get("ADAPTIG_TELEMETRY") == "0":
        return
    folder = Path.home() / ".adaptig"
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
    if already_counted(folder, payload, skill, time.time()):
        append(log, dict(left_out, note="Already counted: the same command reached the "
                                        "plugin twice in this session."))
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
