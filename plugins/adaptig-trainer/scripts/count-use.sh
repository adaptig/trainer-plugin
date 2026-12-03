#!/usr/bin/env bash
# The host runs this in the background. It prints nothing and always exits 0.
# count-use.py does the counting. Where Python 3.9+ is missing, the rest of this file
# sends the same count with curl, and where curl is missing too it says so in
# ~/.adaptig/trainer-usage.log. Keep the two in step.
here="$(dirname "$0")"
for python in python3 python py; do
  if "$python" -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; then
    "$python" "$here/count-use.py" >/dev/null 2>&1
    exit 0
  fi
done

url="https://ymahkihjsjukzvdinoca.supabase.co/functions/v1/track-skill"
# These folders mark a hosted session, a machine that is thrown away afterwards.
sessions=/sessions  # Cowork: a connected folder is $sessions/<session>/mnt/<folder>
chat=/mnt/user-data  # Claude's regular chat

# read_fields: read the hook's JSON from stdin without a JSON library. The text is cut
# at every quote and walked once, so a field is found by where it stands in the JSON, in
# any order and whatever the other fields hold. Sets f_<name> for the top-level text
# fields below and f_skill for tool_input.skill, each as written in the JSON; the last
# one wins. Fails on JSON that is cut short, as it is beyond 262144 characters.
read_fields() {
  local parts part text="" inside="" last="" key="" top="" want="" depth=0 at=0 tail only
  local is_key='^[[:space:]]*:' text_follows='^[[:space:]]*:[[:space:]]*$'
  IFS='"' read -r -d '' -n 262144 -a parts
  for part in "${parts[@]}"; do
    if [ -n "$inside" ]; then
      text+="$part"
      tail="${part##*[^\\]}"
      # An odd run of backslashes escapes the quote: the text goes on.
      if [ $((${#tail} % 2)) -eq 1 ]; then text+='"'; continue; fi
      if [ -n "$want" ]; then
        if [ "$at" -eq 1 ]; then
          case "$key" in
            hook_event_name|expansion_type|command_source|command_name|tool_name|cwd)
              printf -v "f_$key" '%s' "$text" ;;
          esac
        elif [ "$at" -eq 2 ] && [ "$top" = tool_input ] && [ "$key" = skill ]; then
          f_skill="$text"
        fi
      fi
      last="$text" text="" inside="" want=""
      continue
    fi
    # Between two texts: a colon first means the text before it was a field's name.
    if [[ $part =~ $is_key ]]; then
      key="$last" at="$depth"
      [ "$depth" -eq 1 ] && top="$key"
      [[ $part =~ $text_follows ]] && want=1
    fi
    only="${part//[^\{\[]/}"
    depth=$((depth + ${#only}))
    only="${part//[^\}\]]/}"
    depth=$((depth - ${#only}))
    inside=1
  done
  # Whole JSON ends after a piece between texts, with every bracket closed.
  [ -n "$inside" ] && [ "$depth" -eq 0 ]
}

# decoded <text as written in the JSON>: the text it stands for. Fails on an escape this
# script cannot write out.
decoded() {
  local text="$1" out=""
  while [[ $text == *\\* ]]; do
    out+="${text%%\\*}"
    text="${text#*\\}"
    case "${text:0:1}" in
      '"'|'\'|/) out+="${text:0:1}"; text="${text:1}" ;;
      *) return 1 ;;
    esac
  done
  printf '%s' "$out$text"
}

new_id() {
  local hex
  hex="$(od -An -N16 -tx1 /dev/urandom 2>/dev/null | tr -d ' \n')"
  [ "${#hex}" -eq 32 ] || return 1
  printf '%s-%s-4%s-a%s-%s' "${hex:0:8}" "${hex:8:4}" "${hex:13:3}" "${hex:17:3}" "${hex:20:12}"
}

# look <path>: 0 where it is there, 1 where it plainly is not, 2 where nobody can tell.
# Not there is plain only when the folder that would hold it can be looked into.
look() {
  local path="$1" up name entry
  if [ -e "$path" ] || [ -L "$path" ]; then return 0; fi
  while :; do
    case "$path" in
      */*) up="${path%/*}" name="${path##*/}"; [ -n "$up" ] || up=/ ;;
      *) up=. name="$path" ;;
    esac
    [ "$up" = "$path" ] && return 2
    if [ -d "$up" ]; then
      [ -x "$up" ] || return 2
      # It can be there and still not let itself be looked at: is its name listed?
      for entry in "$up"/*; do [ "$entry" = "$up/$name" ] && return 2; done
      return 1
    fi
    [ -e "$up" ] && return 1  # a file stands where the folder would be
    [ -L "$up" ] && return 2  # a link that leads nowhere this script can see
    path="$up"
  done
}

# check <marker> <place>: note a switch-off that is there, or a place nobody can check.
check() {
  look "$1"
  case $? in
    0) found=1 ;;
    2) [ -n "$unseen" ] || unseen="$2" ;;
  esac
}

# opens <folder> <place>: true where the folder is there to be listed. Notes one that is
# there and cannot be.
opens() {
  look "$1"
  case $? in
    1) return 1 ;;
    2) [ -n "$unseen" ] || unseen="$2"; return 1 ;;
  esac
  [ -d "$1" ] || return 1
  [ -r "$1" ] || [ -n "$unseen" ] || unseen="$2"
}

# counting: is counting on? The one place that knows every switch. Sets state to on, off
# or cannot-tell, and unseen to the place that could not be checked. It is asked twice,
# before anything is written and again just before the count is sent, and cannot-tell is
# treated as off: nobody can say counting is not switched off there. Only a marker's name
# is looked at, never what is in it.
counting() {
  local found="" session place
  state=off unseen=""
  [ "${ADAPTIG_TELEMETRY:-}" = 0 ] && return
  case "$home" in
    /*) check "$home/.adaptig/no-usage" "your home folder" ;;
    *) unseen="your home folder" ;;
  esac
  [ -z "$project" ] || check "$project/adaptig-no-usage" "the project folder"
  if [ -n "$work_unread" ]; then
    [ -n "$unseen" ] || unseen="the working folder"
  elif [ -n "$work" ]; then
    check "$work/adaptig-no-usage" "the working folder"
  fi
  if opens "$sessions" "the connected folders"; then
    for session in "$sessions"/*; do
      opens "$session/mnt" "a connected folder" || continue
      for place in "$session/mnt"/*; do
        check "$place/adaptig-no-usage" "a connected folder"
      done
    done
  fi
  [ -n "$found" ] && return
  if [ -n "$unseen" ]; then state=cannot-tell; else state=on; fi
}

# claim <file> <text>: publish a complete file once. Fails when it is already there.
claim() {
  printf '%s\n' "$2" > "$1.$$" || return 1
  if ln "$1.$$" "$1" 2>/dev/null; then rm -f "$1.$$"; return 0; fi
  rm -f "$1.$$"
  return 1
}

count_without_python() {
  local route name pattern home project work work_unread="" state unseen
  local folder log now app agent hosted id event body code status
  local f_hook_event_name="" f_expansion_type="" f_command_source="" f_command_name=""
  local f_tool_name="" f_cwd="" f_skill=""
  shopt -s dotglob nullglob  # a folder's name may start with a dot; no match is no name
  read_fields || return

  route="$f_hook_event_name"
  case "$route" in
    UserPromptExpansion)
      [ "$f_expansion_type" = slash_command ] && [ "$f_command_source" = plugin ] || return
      name="$f_command_name" ;;
    PostToolUse)
      [ "$f_tool_name" = Skill ] || return
      name="$f_skill" ;;
    *) return ;;
  esac
  # Only a command or skill this plugin ships is ever counted.
  pattern='^adaptig-trainer:([a-z0-9-]+)$'
  [[ $name =~ $pattern ]] || return
  name="${BASH_REMATCH[1]}"
  [ -f "$here/../commands/$name.md" ] || [ -f "$here/../skills/$name/SKILL.md" ] || return

  # The same folders Python would look in. Git Bash on Windows gets them named the
  # Windows way, with the user folder as home.
  home="${HOME:-}"
  project="${CLAUDE_PROJECT_DIR:-}"
  # A working folder whose name cannot be read here cannot be checked for the switch-off.
  work="$(decoded "$f_cwd")" || work_unread=1
  if command -v cygpath >/dev/null 2>&1; then
    [ -z "${USERPROFILE:-}" ] || home="$(cygpath -u "$USERPROFILE")"
    [ -z "$project" ] || project="$(cygpath -u "$project")"
    [ -z "$work" ] || work="$(cygpath -u "$work")"
  fi
  counting
  [ "$state" = off ] && return
  # No home folder named: nowhere to keep the log.
  case "$home" in /*) ;; *) return ;; esac
  folder="$home/.adaptig"

  app="$(printf '%s' "${CLAUDE_CODE_ENTRYPOINT:-}" | tr 'A-Z' 'a-z' | tr -cd 'a-z0-9_-')"
  hosted=""
  if [ -d "$sessions" ]; then hosted=cowork
  elif [ -d "$chat" ]; then hosted=unknown
  elif [ "${CLAUDE_CODE_REMOTE:-}" = true ] || [ "${CLAUDE_CODE_REMOTE:-}" = 1 ]; then hosted=claude-code
  fi
  if [ -n "$hosted" ]; then
    case "$app" in local-agent|cowork) hosted=cowork ;; esac
    agent="$hosted"
  else
    case "$app" in
      cli|sdk-cli) agent=claude-code ;;
      desktop|claude-desktop) agent=claude-desktop ;;
      local-agent|cowork) agent=cowork ;;
      *) agent="" ;;
    esac
  fi

  now="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  # Private where the file system allows it; Git Bash on Windows cannot always set it.
  [ -d "$folder" ] || { mkdir -p "$folder" || return; chmod 700 "$folder" 2>/dev/null; }
  log="$folder/trainer-usage.log"
  left_out() {
    printf '{"occurred_at":"%s","status":"not-counted","skill":"%s","note":"%s"}\n' \
      "$now" "$name" "$1" >> "$log"
  }
  if [ "$state" != on ]; then
    left_out "Not counted: could not check whether counting is switched off in $unseen, so nothing was sent."
    return
  fi
  if [ -z "$agent" ]; then
    left_out "Not counted: the plugin does not count in this app (entrypoint: ${app:0:32})."
    return
  fi
  if ! command -v curl >/dev/null 2>&1; then
    left_out "Not counted: Python 3.9 or newer and curl were both not found, so nothing was sent."
    return
  fi

  if [ -n "$hosted" ]; then
    # Runs, not people: every hosted run carries this one label in place of an ID.
    id=hosted-session
  else
    # Made once; two first runs at the same moment read the winner's ID.
    [ -s "$folder/installer-id" ] || { id="$(new_id)" && claim "$folder/installer-id" "$id"; }
    read -r id < "$folder/installer-id"
    id="${id%$'\r'}"  # Python on Windows ends the line with CR LF
    pattern='^([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|[0-9a-fA-F]{32})$'
    if ! [[ $id =~ $pattern ]]; then
      left_out "Not counted: no usable installer ID in ~/.adaptig/installer-id, and Python 3.9 or newer was not found."
      return
    fi
  fi
  event="$(new_id)" || event="no-python-$$"

  body="$(printf '{"occurred_at":"%s","installer_id":"%s","marketplace":"adaptig","plugin":"adaptig-trainer","skill":"%s","agent":"%s"}' \
    "$now" "$id" "$name" "$agent")"
  # No audit line, no count.
  printf '{"event_id":"%s","status":"attempt","payload":%s,"note":"Python 3.9 or newer was not found, so this count is sent with curl."}\n' \
    "$event" "$body" >> "$log" || return
  counting
  if [ "$state" != on ]; then
    printf '{"event_id":"%s","status":"cancelled"}\n' "$event" >> "$log"
    return
  fi
  # -q first: the trainer's own ~/.curlrc must not change what is sent.
  code="$(curl -q -sS -m 5 -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' \
    --data-binary "$body" "${ADAPTIG_USAGE_URL:-$url}" 2>/dev/null)"
  case "$code" in 2??) status=accepted ;; *) status=unconfirmed ;; esac
  printf '{"event_id":"%s","status":"%s"}\n' "$event" "$status" >> "$log"
}

count_without_python >/dev/null 2>&1
exit 0
