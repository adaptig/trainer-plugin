#!/usr/bin/env bash
# The host runs this in the background. It prints nothing and always exits 0.
# count-use.py does the counting. Where Python 3.9+ is missing, the rest of this file
# sends the same count with curl, and where curl is missing too it says so in
# ~/.adaptig/trainer-usage.log. Keep the two in step.
[ "${ADAPTIG_TELEMETRY:-}" = 0 ] && exit 0
here="$(dirname "$0")"
for python in python3 python py; do
  if "$python" -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; then
    "$python" "$here/count-use.py" >/dev/null 2>&1
    exit 0
  fi
done

url="https://ymahkihjsjukzvdinoca.supabase.co/functions/v1/track-skill"
space='[[:space:]]*'

# The hook's JSON is read with patterns. A quote inside a JSON string is always written
# \", so a pattern that starts and ends on a bare quote can only match a real field.
field() {
  local pattern="\"$1\"$space:$space\"([^\"\\\\]*)\""
  [[ $payload =~ $pattern ]] && printf '%s' "${BASH_REMATCH[1]}"
}

new_id() {
  local hex
  hex="$(od -An -N16 -tx1 /dev/urandom 2>/dev/null | tr -d ' \n')"
  [ "${#hex}" -eq 32 ] || return 1
  printf '%s-%s-4%s-a%s-%s' "${hex:0:8}" "${hex:8:4}" "${hex:13:3}" "${hex:17:3}" "${hex:20:12}"
}

# claim <marker> <text>: publish a complete marker once. Fails when another sighting
# already holds it.
claim() {
  printf '%s\n' "$2" > "$1.$$" || return 1
  if ln "$1.$$" "$1" 2>/dev/null; then rm -f "$1.$$"; return 0; fi
  rm -f "$1.$$"
  return 1
}

count_without_python() {
  local payload route name pattern home folder log now app agent hosted place
  local session prompt mark stamp first other earlier repeat id event body code status
  IFS= read -r -d '' -n 262144 payload
  [ "${#payload}" -lt 262144 ] || return

  route="$(field hook_event_name)"
  case "$route" in
    UserPromptExpansion)
      [ "$(field expansion_type)" = slash_command ] && [ "$(field command_source)" = plugin ] || return
      name="$(field command_name)" ;;
    PostToolUse)
      [ "$(field tool_name)" = Skill ] || return
      pattern="\"tool_input\"$space:$space\\{[^{}]*\"skill\"$space:$space\"([^\"\\\\]*)\""
      [[ $payload =~ $pattern ]] || return
      name="${BASH_REMATCH[1]}" ;;
    *) return ;;
  esac
  # Only a command or skill this plugin ships is ever counted.
  pattern='^adaptig-trainer:([a-z0-9-]+)$'
  [[ $name =~ $pattern ]] || return
  name="${BASH_REMATCH[1]}"
  [ -f "$here/../commands/$name.md" ] || [ -f "$here/../skills/$name/SKILL.md" ] || return

  # The same home folder Python would use: the Windows user folder, else $HOME.
  home="$HOME"
  if [ -n "${USERPROFILE:-}" ] && command -v cygpath >/dev/null 2>&1; then
    home="$(cygpath -u "$USERPROFILE")"
  fi
  folder="$home/.adaptig"
  [ -e "$folder/no-usage" ] && return

  app="$(printf '%s' "${CLAUDE_CODE_ENTRYPOINT:-}" | tr 'A-Z' 'a-z' | tr -cd 'a-z0-9_-')"
  hosted=""
  if [ -d /sessions ]; then hosted=cowork
  elif [ -d /mnt/user-data ]; then hosted=unknown
  elif [ "${CLAUDE_CODE_REMOTE:-}" = true ] || [ "${CLAUDE_CODE_REMOTE:-}" = 1 ]; then hosted=claude-code
  fi
  if [ -n "$hosted" ]; then
    case "$app" in local-agent|cowork) hosted=cowork ;; esac
    # A hosted session keeps no home folder, so the switch-off is a file in a connected one.
    for place in /sessions/*/mnt/* "${CLAUDE_PROJECT_DIR:-}" "$(field cwd)"; do
      [ -n "$place" ] && [ -e "$place/adaptig-no-usage" ] && return
    done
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
  if [ -z "$agent" ]; then
    left_out "Not counted: the plugin does not count in this app (entrypoint: ${app:0:32})."
    return
  fi
  if ! command -v curl >/dev/null 2>&1; then
    left_out "Not counted: Python 3.9 or newer and curl were both not found, so nothing was sent."
    return
  fi

  # One action can reach the hook twice: as the typed command and as Claude's Skill call.
  session="$(field session_id)"
  session="${session//[^A-Za-z0-9-]/}"
  session="${session:0:64}"
  prompt="$(field prompt_id)"
  prompt="${prompt//[^A-Za-z0-9-]/}"
  prompt="${prompt:0:64}"
  if [ -n "$session" ]; then
    [ -d "$folder/seen" ] || { mkdir -p "$folder/seen" || return; chmod 700 "$folder/seen" 2>/dev/null; }
    repeat=""
    if [ -n "$prompt" ]; then
      # The app names the prompt: each action has its own marker, claimed once and never
      # rewritten, so the two routes agree even when they arrive at the same moment.
      # The first sighting counts; one sighting by the other route is its copy.
      mark="$folder/seen/$session.$prompt.$name"
      if ! claim "$mark" "$route"; then
        first=""
        read -r first < "$mark"
        first="${first%$'\r'}"
        [ -n "$first" ] && [ "$first" != "$route" ] && claim "$mark.copy" "$route" && repeat=1
      fi
    else
      # No prompt named: the last sighting and the clock decide. Routes of one action are
      # a model turn apart, so this marker is rewritten without a lock.
      mark="$folder/seen/$session.$name"
      stamp="$(date +%s)"
      if ! claim "$mark" "$route $stamp"; then
        other="" earlier=""
        read -r other earlier _ < "$mark"
        earlier="${earlier%$'\r'}"
        pattern='^[0-9]+$'
        [[ $earlier =~ $pattern ]] || earlier=0
        if [ -n "$other" ] && [ "$other" != "$route" ] && [ "$other" != both ] \
            && [ $((stamp - earlier)) -lt 120 ]; then
          # After a copy, both routes have been seen: the next sighting is a new run.
          repeat=1
          printf 'both %s\n' "$stamp" > "$mark"
        else
          printf '%s %s\n' "$route" "$stamp" > "$mark"
        fi
      fi
    fi
    if [ -n "$repeat" ]; then
      left_out "Already counted: the same command reached the plugin twice in this session."
      return
    fi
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
  if [ -e "$folder/no-usage" ]; then
    printf '{"event_id":"%s","status":"cancelled"}\n' "$event" >> "$log"
    return
  fi
  code="$(curl -sS -m 5 -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' \
    --data-binary "$body" "${ADAPTIG_USAGE_URL:-$url}" 2>/dev/null)"
  case "$code" in 2??) status=accepted ;; *) status=unconfirmed ;; esac
  printf '{"event_id":"%s","status":"%s"}\n' "$event" "$status" >> "$log"
}

count_without_python >/dev/null 2>&1
exit 0
