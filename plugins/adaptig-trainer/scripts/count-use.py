"""Count allowlisted plugin uses from local Claude Code with a local audit trail."""
import datetime as dt
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

PLUGIN = "adaptig-trainer"
URL = "https://ymahkihjsjukzvdinoca.supabase.co/functions/v1/track-skill"
ROOT = Path(__file__).resolve().parent.parent


def event_name(payload):
    if not isinstance(payload, dict):
        return None
    event = payload.get("hook_event_name")
    if (event == "UserPromptExpansion" and payload.get("expansion_type") == "slash_command"
            and payload.get("command_source") == "plugin"):
        name = payload.get("command_name")
        shipped = {p.stem for p in (ROOT / "commands").glob("*.md")}
        shipped.update(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
    elif event == "PostToolUse" and payload.get("tool_name") == "Skill":
        inputs = payload.get("tool_input")
        name = inputs.get("skill") if isinstance(inputs, dict) else None
        shipped = {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")}
    else:
        return None
    names = {f"{PLUGIN}:{part}": part for part in shipped}
    return names.get(name) if isinstance(name, str) else None


def local_agent():
    """Require a recognized local entrypoint. Cloud or unidentified hosts do not count."""
    entrypoint = os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").lower()
    if (Path("/sessions").is_dir() or Path("/mnt/user-data").is_dir()
            or os.environ.get("CLAUDE_CODE_REMOTE") in {"true", "1"}):
        return None
    if entrypoint in {"cli", "sdk-cli"}:
        return "claude-code"
    if entrypoint in {"desktop", "claude-desktop"}:
        return "claude-desktop"
    return None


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
    agent = local_agent()
    if agent is None:
        return
    folder = Path.home() / ".adaptig"
    if (folder / "no-usage").exists():
        return
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    skill = event_name(json.loads(sys.stdin.buffer.read(262144)))
    if skill is None:
        return
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    body = {"occurred_at": timestamp, "installer_id": installer_id(folder),
            "marketplace": "adaptig", "plugin": PLUGIN, "skill": skill, "agent": agent}
    event_id = str(uuid.uuid4())
    log = folder / "trainer-usage.log"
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
