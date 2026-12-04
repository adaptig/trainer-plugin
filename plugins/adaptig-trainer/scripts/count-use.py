"""Count allowlisted plugin runs from Claude, with a local audit trail.

Adaptig counts runs, not people. count-use.sh sends the same count with curl where
Python is missing; keep the two in step.
"""
import datetime as dt
import errno
import json
import os
import re
import stat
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
# A file by this name in the project folder, the working folder or any folder above
# either, or at the top of a folder connected to a hosted session, switches counting off.
FOLDER_SWITCH_OFF = "adaptig-no-usage"
ON, OFF, CANNOT_TELL = "on", "off", "cannot tell"
# Only the plain letters A to Z are made small, as count-use.sh does it.
SMALL = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
LONGEST_NAME = 255  # bytes in one name between two slashes; nothing longer can be there
# Windows says "not found" of a server that is not there (53) and of a share that does not
# answer (67) as well. Neither says anything about what the share holds.
NO_ANSWER = {53, 67}
# What Windows says where a drive cannot give a folder's real name at all (a RAM disk, a
# folder shared from another machine): incorrect function, not supported, wrong parameter.
NO_REAL_NAMES = {1, 50, 87}
NOT_A_LINK = {4390}  # Windows of a name that is there and is no link
LINKS_FOLLOWED = 40  # as many as a system follows before it calls them a circle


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


def entrypoint():
    """What the app calls itself, in small letters. It is matched as it stands, never tidied."""
    return os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").translate(SMALL)


def hosted_agent():
    """Name the app when this is a hosted session; None on the trainer's own computer."""
    app = entrypoint()
    for folder, agent in SANDBOXES.items():
        if os.path.isdir(folder):  # never fails: a folder nobody may look at is not seen
            return "cowork" if app in COWORK else agent
    if os.environ.get("CLAUDE_CODE_REMOTE") in {"true", "1"}:
        return "cowork" if app in COWORK else "claude-code"
    return None


def local_agent():
    """Name a recognized app on the trainer's own computer. Anything else is None."""
    app = entrypoint()
    if hosted_agent() is not None:
        return None
    if app in {"cli", "sdk-cli"}:
        return "claude-code"
    if app in {"desktop", "claude-desktop"}:
        return "claude-desktop"
    if app in COWORK:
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


def whole(path):
    """The name as the system takes it whole.

    Windows takes a name of 260 characters or more only in its long form; a folder that
    deep can be there all the same, and a marker in it.
    """
    if os.name != "nt":
        return path
    full = os.path.abspath(path)
    if len(full) < 248 or full.startswith("\\\\?\\"):
        return path
    return "\\\\?\\UNC" + full[1:] if full.startswith("\\\\") else "\\\\?\\" + full


def gone(error):
    """True where the system's refusal establishes that nothing is there under the name.

    Only "no such file" and "not a folder" do. Any other refusal leaves it untold.
    """
    return (isinstance(error, (FileNotFoundError, NotADirectoryError))
            and getattr(error, "winerror", None) not in NO_ANSWER)


def look(path):
    """True where the path is there, False where it plainly is not, None where nobody can tell."""
    try:
        os.lstat(whole(path))
        return True
    except OSError as error:
        if gone(error):
            return False
        # Too long a name says nothing yet: the folders on the way can be there all the same.
        return step_by_step(path) if error.errno == errno.ENAMETOOLONG else None
    except ValueError:
        return None  # a name no system takes


def step_by_step(path):
    """look() for a name the system will not take whole: one folder at a time, from inside.

    Only one name longer than any name can be makes it plainly not there. Where the
    system cannot be asked this way, nobody can tell.
    """
    if os.open not in os.supports_dir_fd or os.stat not in os.supports_dir_fd:
        return None
    parts = Path(path).parts
    # Entering a folder needs no leave to list it, where the system can say so.
    enter = getattr(os, "O_PATH", getattr(os, "O_SEARCH", os.O_RDONLY)) | getattr(os, "O_DIRECTORY", 0)
    part, folder = None, None
    try:
        folder = os.open(parts[0] if Path(path).is_absolute() else ".", enter)
        for part in parts[1 if Path(path).is_absolute() else 0:-1]:
            folder, above_it = os.open(part, enter, dir_fd=folder), folder
            os.close(above_it)
        part = parts[-1]
        os.stat(part, dir_fd=folder, follow_symlinks=False)
        return True
    except OSError as error:
        too_long = error.errno == errno.ENAMETOOLONG and part and len(os.fsencode(part)) > LONGEST_NAME
        return False if gone(error) or too_long else None
    finally:
        if folder is not None:
            os.close(folder)


def listed(folder):
    """What a folder holds, dot-first names included.

    Empty where the folder plainly is not there, None where it cannot be listed.
    """
    try:
        return [entry.path for entry in os.scandir(whole(folder))]
    except OSError as error:
        return [] if gone(error) else None
    except ValueError:
        return None


def above(folder):
    """The folder and every folder above it, as far up as its drive or file system goes."""
    path = Path(folder)
    return [path, *path.parents]


def named(folder):
    """The folder as it is named. A name that starts nowhere starts where this script did."""
    path = Path(folder)
    try:
        return path if path.is_absolute() else Path.cwd() / path
    except OSError:
        return path


def real(folder):
    """The folder a name really leads to, every link on the way followed.

    False where there plainly is no such folder: it is gone, a link leads nowhere, or the
    name leads to a file. None wherever the system does not say: it refuses, it fails, the
    links lead round in a circle, or the folder is there under a real name too long for the
    system to give. Only an answer that establishes there is no folder leaves the name
    alone to go by: a marker above a real folder nobody could find cannot be ruled out.
    """
    try:
        try:
            found = Path(whole(folder)).resolve(strict=True)
        except OSError as error:
            if getattr(error, "winerror", None) not in NO_REAL_NAMES:
                raise
            # A drive that cannot name its folders has no better answer than the links
            # Windows can read on the way; the folder itself is asked after below.
            found = Path(os.path.realpath(whole(folder)))
        return found if stat.S_ISDIR(os.stat(whole(found)).st_mode) else False
    except OSError as error:
        if gone(error):
            return False
        if error.errno == errno.ENAMETOOLONG:
            return False if look(folder) is False else None
        return None
    except (RuntimeError, ValueError):
        return None  # links that lead round in a circle; a name no system takes


def leads_to(path):
    """Where a link by this name says it leads, as written in the link.

    False where the name is no link, or plainly is not there; None where nobody can tell.
    """
    try:
        return os.readlink(whole(path))
    except OSError as error:
        if gone(error):
            return False
        number = getattr(error, "winerror", None)
        if number in NOT_A_LINK | NO_REAL_NAMES or (number is None and error.errno == errno.EINVAL):
            return False
        # Too long a name to ask of: only one that plainly is not there is no link.
        return False if error.errno == errno.ENAMETOOLONG and look(path) is False else None
    except ValueError:
        return None  # a name no system takes; on Windows, a kind of link Python does not read


def reach(folder):
    """real(), for as much of a name as is there.

    A folder that is gone no longer says where its name led, and a marker can still be
    above the place: the nearest folder above it that is still there is taken in its
    stead, by its real name. A link on the way whose own folder is gone is followed to
    where it says it leads, and the nearest folder still there above that is taken.
    None wherever nobody can tell, as real() has it. False where nothing of the name is
    there at all.
    """
    at, followed = Path(folder), 0
    while True:
        found = real(at)
        if found is not False:
            return found
        target = leads_to(at)
        if target is None:
            return None
        if target is not False:
            followed += 1
            if followed > LINKS_FOLLOWED:
                return None
            at = at.parent / target
        elif at.parent == at:
            return False
        else:
            at = at.parent


def sessions_of(folders):
    """The hosted sessions these folders lie in, each as <SESSIONS>/<session>.

    A path under <SESSIONS>/<session>/ names the session, by the name it is given or by
    the real folder its links lead to. Empty where no folder lies in a session.
    """
    tops = [Path(SESSIONS)]
    found = real(SESSIONS)
    if found and found not in tops:
        tops.append(found)
    own = []
    for folder in folders:
        for top in tops:
            try:
                inside = Path(folder).relative_to(top).parts
            except ValueError:
                continue
            if inside and inside[0] != ".." and os.path.join(SESSIONS, inside[0]) not in own:
                own.append(os.path.join(SESSIONS, inside[0]))
    return own


def counting(payload):
    """Is counting on? The one place that knows every switch.

    Returns (ON, None), (OFF, None) or (CANNOT_TELL, the place that could not be checked).
    main() asks twice, before anything is written and again just before the count is sent,
    and treats cannot tell as off: nobody can say counting is not switched off there.
    Only a marker's name is looked at, never what is in it. The folder marker switches
    counting off from the project folder, the working folder or any folder above either,
    and from the top of a connected folder. Above is meant twice: above the folder as it
    is named, and above the real folder its links lead to, or, where the folder is gone,
    the real folder of as much of its name as is still there. A folder above that plainly
    holds no marker costs nothing; only one nobody can look into leaves it untold.
    Nothing is kept from one asking to the next: the second is made from nothing.
    Connected folders are those of the session the project or working folder lies in;
    another session's folders are none of this run's business. Where neither folder names
    a session, every session's connected folders are looked at.
    """
    if os.environ.get("ADAPTIG_TELEMETRY") == "0":
        return OFF, None
    home = home_folder()
    seen = [("your home folder", look(home / ".adaptig" / "no-usage") if home else None)]
    cwd = payload.get("cwd")
    worked_in = (("the project folder or a folder above it", os.environ.get("CLAUDE_PROJECT_DIR")),
                 # No working folder named: the one this script was started in.
                 ("the working folder or a folder above it", cwd if isinstance(cwd, str) and cwd else "."))
    folders, lies_in = [], []
    for what, folder in worked_in:
        if not folder:
            continue
        path = named(folder)
        found = reach(path)
        if found is None:
            seen.append((what, None))
        lies_in += [path] + ([found] if found and found != path else [])
        folders += [(what, place) for place in above(path) + (above(found) if found and found != path else [])]
    sessions = sessions_of(lies_in)
    if not sessions:
        sessions = listed(SESSIONS)
        if sessions is None:
            seen.append(("the connected folders", None))
    for session in sessions or []:
        connected = listed(os.path.join(session, "mnt"))
        if connected is None:
            seen.append(("a connected folder", None))
        folders += [("a connected folder", folder) for folder in connected or []]
    seen += [(what, look(os.path.join(folder, FOLDER_SWITCH_OFF))) for what, folder in folders]
    if any(found is True for _, found in seen):
        return OFF, None
    unseen = [what for what, found in seen if found is None]
    return (CANNOT_TELL, unseen[0]) if unseen else (ON, None)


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
    payload = json.loads(sys.stdin.buffer.read(262144))
    skill = event_name(payload)
    if skill is None:
        return
    # The decision comes first, and its line in the log before anything else is asked.
    state, unseen = counting(payload)
    home = home_folder()
    if state == OFF or home is None:
        return
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    folder = home / ".adaptig"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    log = folder / "trainer-usage.log"
    left_out = {"occurred_at": timestamp, "status": "not-counted", "skill": skill}
    if state == CANNOT_TELL:
        append(log, dict(left_out, note="Not counted: could not check whether counting is "
                                        f"switched off in {unseen}, so nothing was sent."))
        return
    agent, hosted = local_agent(), False
    if agent is None:
        agent = hosted_agent()
        hosted = agent is not None
    if agent is None:
        # Only what the log shows is tidied; the app was matched as it stands.
        app = re.sub(r"[^a-z0-9_-]", "", entrypoint())
        append(log, dict(left_out, note="Not counted: the plugin does not count in this app "
                                        f"(entrypoint: {app[:32] or 'not set'})."))
        return
    body = {"occurred_at": timestamp,
            "installer_id": HOSTED_ID if hosted else installer_id(folder),
            "marketplace": "adaptig", "plugin": PLUGIN, "skill": skill, "agent": agent}
    event_id = str(uuid.uuid4())
    append(log, {"event_id": event_id, "status": "attempt", "payload": body})
    if counting(payload)[0] != ON:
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
