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

# answers <path>...: one line for each path: "there", or what the system says when it is
# asked to open a path this script cannot see. All in one subshell, and in plain English
# whatever language the machine speaks, because verdict reads the words.
answers() {
  (
    LC_ALL=C
    for path; do
      if [ -e "$path" ] || [ -L "$path" ]; then printf 'there\n'; else true < "$path" && printf 'there\n'; fi
    done 2>&1
  )
}

# verdict <answer>: 0 where the path is there, 1 where it plainly is not, 2 where nobody
# can tell, 3 where the name was too long for the system to take whole. Plainly not there
# is what the system says of a name, or of a folder on the way to it, that does not exist;
# any other refusal leaves it untold, as in count-use.py.
verdict() {
  case "$1" in
    there) return 0 ;;
    "not there"|*": No such file or directory"|*": Not a directory") return 1 ;;
    *": File name too long") return 3 ;;
  esac
  return 2
}

# stepwise <path>: one line of answer, as answers gives it, for a name the system will not
# take whole. It enters the folders on the way one at a time and asks from inside the last.
# Too long a name says nothing by itself: the folders can be there all the same, and a
# marker in them. Only one name longer than any name can be is plainly "not there". Run it
# in a subshell: it leaves the folder it was started in.
stepwise() {
  local rest="$1" part said
  LC_ALL=C
  plainly() {  # <what the system said> <the one name it was said of>
    case "$1" in *": File name too long") [ "${#2}" -gt 255 ] && { printf 'not there\n'; return; } ;; esac
    printf '%s\n' "$1"
  }
  if [[ -n $windows && $rest == //?*/?*/* ]]; then  # a network share is entered whole
    part="${rest#//}" said="${rest#//*/}"
    cd "//${part%%/*}/${said%%/*}" || return
    rest="${said#*/}"
  else
    case "$rest" in
      /*) cd / || return ;;
      [A-Za-z]:/*) cd "${rest%%/*}/" || return; rest="${rest#*/}" ;;
    esac
  fi
  while [[ $rest == */* ]]; do
    part="${rest%%/*}" rest="${rest#*/}"
    [ -n "$part" ] || continue
    cd -P -- "./$part" 2>/dev/null && continue
    plainly "$( { cd -P -- "./$part"; } 2>&1 )" "$part"
    return
  done
  [ -n "$rest" ] || rest=.
  if [ -e "./$rest" ] || [ -L "./$rest" ]; then printf 'there\n'; return; fi
  said="$( { true < "./$rest"; } 2>&1 )" && { printf 'there\n'; return; }
  plainly "$said" "$rest"
}

# answering <path>: false where a Windows path is on a network share, or on a drive letter
# that stands for a folder, that does not answer. Windows says "not found" of everything
# there, as count-use.py knows from the error's number, and that says nothing about what
# the share holds. A letter that is no drive at all holds nothing, where Windows' lists
# could be had to say so. The last one asked after is remembered, for as long as one
# asking of counting lasts.
answering() {
  local top rest
  case "$1" in
    //?*/?*)
      top="${1#//}"
      rest="${top#*/}"
      top="//${top%%/*}/${rest%%/*}" ;;
    [A-Za-z]:/*) top="${1:0:2}" ;;
    *) return 0 ;;
  esac
  if [ "$top" != "$top_asked" ]; then
    top_asked="$top" top_said=0
    if ! [ -d "$top/" ]; then
      top_said=1
      if [[ $top == ?: ]]; then
        drive_lists
        [ -n "$lists_failed" ] || [ -n "$(drive_names "${top:0:1}")" ] || top_said=0
      fi
    fi
  fi
  return "$top_said"
}

# settle <path> <answer>: verdict on an answer, after asking again one folder at a time
# where the name was too long to take whole. Never answers 3.
settle() {
  local said
  verdict "$2"
  said=$?
  if [ "$said" -eq 3 ]; then
    verdict "$(stepwise "$1" 2>&1)"
    said=$?
    [ "$said" -eq 3 ] && said=2
  fi
  if [ "$said" -eq 1 ] && [ -n "$windows" ]; then answering "$1" || said=2; fi
  return "$said"
}

# look <path>: verdict on one path.
look() {
  settle "$1" "$(answers "$1")"
}

# above <folder> <place>: note the marker in the folder and in every folder above it, as
# far up as its drive, its network share or the file system goes.
above() {
  local path="$1"
  [ -n "$windows" ] || while [[ $path == //* ]]; do path="${path#/}"; done
  while :; do
    while [[ $path == *?/ ]]; do path="${path%/}"; done
    [[ -n $windows && $path == [A-Za-z]: ]] && path="$path/"
    markers+=("${path%/}/adaptig-no-usage") places+=("$2")
    case "$path" in
      /|.) return ;;
      */*) ;;
      *) path=.; continue ;;
    esac
    if [ -n "$windows" ]; then
      case "$path" in
        [A-Za-z]:/) return ;;
        //*) [[ ${path#//} == */*/* ]] || return ;;
      esac
    fi
    path="${path%/*}"
    [ -n "$path" ] || path=/
  done
}

# subst_names <letter>: reads what Windows' subst prints and gives the folder the letter
# stands for. Each line reads X:\: => C:\folder, the same in every language.
subst_names() {
  local line
  shopt -s nocasematch
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    [[ $line == "$1":\\:\ =\>\ ?* ]] || continue
    line="${line#*=> }"
    [[ $line == UNC\\* ]] && line="\\${line#UNC}"
    printf '%s\n' "$line"
  done
  shopt -u nocasematch
}

# net_names <letter>: reads what Windows' "net use" prints and gives what the letter may
# stand for on the network, a line each. A line holds the letter and a
# \\server\share\folder; the words around them come in the machine's language and are not
# read. A folder's name may hold spaces and other words may follow it, so every cut at a
# space is given, longest first, for backing to try.
net_names() {
  local line rest left pattern='(^|[[:space:]])'"$1"':[[:space:]]+(\\\\.*)$'
  shopt -s nocasematch
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    [[ $line =~ $pattern ]] || continue
    rest="${BASH_REMATCH[2]}" left=12
    while [ "$left" -gt 0 ]; do
      while [[ $rest == *[[:space:]] ]]; do rest="${rest%?}"; done
      printf '%s\n' "$rest"
      [[ $rest == *[[:space:]]* ]] || break
      rest="${rest%[[:space:]]*}" left=$((left - 1))
    done
  done
  shopt -u nocasematch
}

# drive_lists: ask Windows for its two lists of drive letters, once in each asking of
# counting. Both programs are part of Windows. One that is not there, cannot be started
# or fails has not said that no letter stands for a folder, and neither has "net use"
# where it prints nothing, because it always has a line to say. lists_failed is set then.
drive_lists() {
  [ -z "${subst_list+asked}" ] || return 0
  subst_list="" net_list="" lists_failed=""
  system="$(cygpath -S 2>/dev/null)" && [ -n "$system" ] || { lists_failed=1; return 0; }
  subst_list="$("$system/subst.exe" 2>/dev/null)" || lists_failed=1
  net_list="$("$system/net.exe" use 2>/dev/null)" && [ -n "$net_list" ] || lists_failed=1
}

# drive_names <letter>: what the lists say the letter stands for, a line each. Nothing
# where the letter stands for itself. Call drive_lists first.
drive_names() {
  local names
  names="$(printf '%s\n' "$subst_list" | subst_names "$1")"
  [ -n "$names" ] || names="$(printf '%s\n' "$net_list" | net_names "$1")"
  printf '%s' "$names"
}

# backing <X:/folder>: where a Windows drive letter stands for another folder, set
# real_folder to the same folder under that one. Such a letter hides the folders above
# the folder it stands for: one made with subst, or one mapped to a folder inside a
# network share. Windows' own two lists say where a letter leads, and the answer is taken
# only where it leads to the very same folder. Fails with 1, and leaves the drive as it
# is, where both lists were had and neither has the letter, and where the letter stands
# for the top of a share, which has nothing above it. Fails with 2 where a list has the
# letter and the folder it names cannot be confirmed, and where a list could not be had:
# then a folder may be behind the letter and nobody can look above it.
backing() {
  local names name to page pages read_as tried=""
  [[ $1 == [A-Za-z]:* ]] || return 1
  drive_lists
  [ -z "$lists_failed" ] || return 2
  names="$(drive_names "${1:0:1}")"
  [ -n "$names" ] || return 1
  # The lists come in one of Windows' own code pages, and which one differs by program:
  # a name that leads nowhere as it stands is read as each of them in turn.
  pages="$("$system/chcp.com" 2>/dev/null)" pages="${pages//[!0-9]/}"
  for name in ACP OEMCP; do
    page=""
    { IFS= read -r -d '' page < "/proc/registry/HKEY_LOCAL_MACHINE/SYSTEM/CurrentControlSet/Control/Nls/CodePage/$name"; } 2>/dev/null
    [ -z "${page//[0-9]/}" ] && pages+=" $page"
  done
  for page in "" $pages; do
    read_as="$names"
    [ -z "$page" ] || read_as="$(printf '%s\n' "$names" | iconv -f "CP$page" -t UTF-8 2>/dev/null)" || continue
    while IFS= read -r name; do
      [ -n "$name" ] || continue
      # \\server\share alone is the top of a share: only a folder in it has folders above.
      [[ $name != \\\\* || $name == \\\\?*\\?*\\?* ]] || continue
      tried=1
      to="$(cygpath -m "$name" 2>/dev/null)${1:2}"
      if [ "$to" -ef "$1" ]; then real_folder="$to"; return 0; fi
    done <<EOF
$read_as
EOF
  done
  [ -n "$tried" ] && return 2
  return 1
}

# real <folder>: set real_folder to the folder the name really leads to, every link on
# the way followed, and on Windows every drive letter that stands for a folder. Fails
# with 1 where there plainly is no such folder (it is gone, or a link leads nowhere) and
# with 2 wherever the system does not say: it refuses, a drive letter leads somewhere
# nobody can confirm, or the folder is there under a real name too long for the system to
# take whole.
real() {
  local said tries=0
  real_folder="$1"
  while :; do
    said="$( { LC_ALL=C; CDPATH=; cd -P -- "$real_folder" && pwd -P && printf .; } 2>&1 )" || {
      [ "$tries" -eq 0 ] || return 2  # the folder behind a drive letter was just seen there
      settle "$1" "$said"
      [ $? -eq 1 ] && return 1
      return 2
    }
    real_folder="${said%$'\n'.}"
    [ -d "$real_folder" ] || return 2
    [ -n "$windows" ] || return 0
    real_folder="$(cygpath -m "$real_folder")"
    backing "$real_folder"
    case $? in
      1) return 0 ;;
      2) return 2 ;;
    esac
    tries=$((tries + 1))
    [ "$tries" -lt 8 ] || return 2
  done
}

# reach <folder>: real, for as much of the name as is there. A folder that is gone no
# longer says where its name led, and a marker can still be above the place: the nearest
# folder above it that is still there is taken in its stead, by its real name. A link on
# the way whose own folder is gone is followed to where it says it leads, and the nearest
# folder still there above that is taken. Fails with 2 wherever nobody can tell, as real
# has it, and with 1 where nothing of the name is there at all. As reach in count-use.py.
reach() {
  local at="$1" target followed=0
  while :; do
    real "$at"
    case $? in 0) return 0 ;; 2) return 2 ;; esac
    while [[ $at == *?/ ]]; do at="${at%/}"; done
    if [ -L "$at" ]; then
      followed=$((followed + 1))
      [ "$followed" -le 40 ] || return 2  # as many as a system follows before it calls them a circle
      target="$(readlink -- "$at" 2>/dev/null && printf .)" || return 2
      target="${target%$'\n'.}"
      [ -n "$target" ] || return 2
      case "$target" in
        /*|[A-Za-z]:[/\\]*)
          at="$target"
          [ -z "$windows" ] || at="$(cygpath -am "$target" 2>/dev/null)" || return 2 ;;
        *) at="${at%/*}/$target" ;;
      esac
      continue
    fi
    # One folder up, as far as the drive, the network share or the file system goes.
    case "$at" in */?*) ;; *) return 1 ;; esac
    [[ -n $windows && $at == //* && ${at#//} != */*/* ]] && return 1
    at="${at%/*}"
    [ -n "$at" ] || at=/
    [[ -n $windows && $at == [A-Za-z]: ]] && at="$at/"
  done
}

# session_of <folder>: note the hosted session the folder lies in, as $sessions/<session>.
# A path under $sessions/<session>/ names the session, wherever $sessions really is.
session_of() {
  local top rest session
  for top in "${tops[@]}"; do
    case "$1" in "$top"/*) ;; *) continue ;; esac
    rest="${1:${#top}}"
    while :; do
      case "$rest" in
        /*) rest="${rest#/}" ;;
        ./*) rest="${rest#./}" ;;
        *) break ;;
      esac
    done
    rest="${rest%%/*}"
    case "$rest" in ""|.|..) continue ;; esac
    for session in "${own[@]}"; do [ "$session" = "$sessions/$rest" ] && continue 2; done
    own+=("$sessions/$rest")
  done
}

# worked_in <folder> <place>: note the markers that switch counting off from a folder the
# session works in. They are looked for in the folder as it is named and every folder
# above it, and the same from the real folder its links lead to, or, where the folder is
# gone, from the real folder of as much of its name as is still there.
worked_in() {
  local real_folder=""
  above "$1" "$2"
  session_of "$1"
  reach "$1"
  case $? in
    0) [ "$real_folder" = "$1" ] || { above "$real_folder" "$2"; session_of "$real_folder"; } ;;
    2) [ -n "$unseen" ] || unseen="$2" ;;
  esac
}

# weigh: ask after every marker noted so far. Notes a switch-off that is there, or the
# first place nobody can check.
weigh() {
  local out line i
  [ "${#markers[@]}" -gt 0 ] || return
  out="$(answers "${markers[@]}")"
  for i in "${!markers[@]}"; do
    line="${out%%$'\n'*}"
    if [ "$line" = "$out" ]; then out=""; else out="${out#*$'\n'}"; fi
    settle "${markers[$i]}" "$line"
    case $? in
      0) found=1 ;;
      2) [ -n "$unseen" ] || unseen="${places[$i]}" ;;
    esac
  done
  # More answers than markers: a name held a line break, and no answer can be trusted.
  [ -z "$out" ] || [ -n "$unseen" ] || unseen="${places[$i]}"
  markers=() places=()
}

# opens <folder> <place>: true where the folder is there to be listed. Notes one that is
# there and cannot be, and one nobody can tell is a folder: asking for its own "." entry
# tells a file or a link that leads nowhere from a link to somewhere out of reach. Whether
# it can be listed is asked the way count-use.py asks, by opening the folder to read it.
opens() {
  if ! [ -d "$1" ]; then
    look "$1/."
    case $? in
      1) return 1 ;;
      2) [ -n "$unseen" ] || unseen="$2"; return 1 ;;
    esac
  fi
  { true < "$1"; } 2>/dev/null || [ -n "$unseen" ] || unseen="$2"
}

# counting: is counting on? The one place that knows every switch. Sets state to on, off
# or cannot-tell, and unseen to the place that could not be checked. It is asked twice,
# before anything is written and again just before the count is sent, and cannot-tell is
# treated as off: nobody can say counting is not switched off there. Only a marker's name
# is looked at, never what is in it. The folder marker switches counting off from the
# project folder, the working folder or any folder above either, and from the top of a
# connected folder. Above is meant twice: above the folder as it is named, and above the
# real folder its links lead to, or, where the folder is gone, the real folder of as much
# of its name as is still there. A folder above that plainly holds no marker costs
# nothing; only one nobody can look into leaves it untold. Connected folders are those of
# the session the project or working folder lies in; another session's folders are none
# of this run's business. Where neither folder names a session, every session's connected
# folders are looked at. Nothing is kept from one asking to the next: what Windows said
# of its drives and shares, and the folder a name starts in, are asked afresh.
counting() {
  local found="" session place markers=() places=() own=() tops=("${sessions%/}") real_folder=""
  local project="$project" work="$work"
  state=off unseen=""
  unset subst_list net_list lists_failed system top_asked top_said
  [ "${ADAPTIG_TELEMETRY:-}" = 0 ] && return
  # The same folders Python would look in. Git Bash on Windows gets them named the Windows
  # way; they keep their drive letter, so that the folders above them are the ones Windows
  # has. Elsewhere a name that starts nowhere starts where this script did, by that
  # folder's real name.
  if [ -n "$windows" ]; then
    [ -z "$project" ] || project="$(cygpath -am "$project")"
    [ -z "$work" ] || work="$(cygpath -am "$work")"
  else
    cd -P . 2>/dev/null
    case "$project" in ""|/*) ;; *) project="$PWD/$project" ;; esac
    case "$work" in ""|/*) ;; *) work="$PWD/$work" ;; esac
  fi
  case "$home" in
    /*) markers+=("$home/.adaptig/no-usage") places+=("your home folder") ;;
    *) unseen="your home folder" ;;
  esac
  weigh  # one place at a time, in count-use.py's order, so both name the same one
  real "$sessions" && [ "$real_folder" != "${tops[0]}" ] && tops+=("$real_folder")
  [ -z "$project" ] || worked_in "$project" "the project folder or a folder above it"
  if [ -n "$work_unread" ]; then
    [ -n "$unseen" ] || unseen="the working folder or a folder above it"
  else
    worked_in "$work" "the working folder or a folder above it"
  fi
  if [ "${#own[@]}" -eq 0 ] && opens "$sessions" "the connected folders"; then
    own=("$sessions"/*)
  fi
  for session in "${own[@]}"; do
    opens "$session/mnt" "a connected folder" || continue
    for place in "$session/mnt"/*; do
      markers+=("$place/adaptig-no-usage") places+=("a connected folder")
    done
  done
  weigh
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
  local route name pattern home project work work_unread="" windows="" state unseen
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

  # The folders as they are named; counting reads them. Git Bash on Windows has the user
  # folder as home.
  home="${HOME:-}"
  project="${CLAUDE_PROJECT_DIR:-}"
  # A working folder whose name cannot be read here cannot be checked for the switch-off.
  # No working folder named: the one this script was started in.
  work="$(decoded "${f_cwd:-.}")" || work_unread=1
  if command -v cygpath >/dev/null 2>&1; then
    windows=1
    [ -z "${USERPROFILE:-}" ] || home="$(cygpath -u "$USERPROFILE")"
  fi
  # The decision comes first, and its line in the log before anything else is asked.
  counting
  [ "$state" = off ] && return
  # No home folder named: nowhere to keep the log.
  case "$home" in /*) ;; *) return ;; esac
  folder="$home/.adaptig"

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

  # What the app calls itself, in small letters. It is matched as it stands, never tidied.
  app="$(printf '%s.' "${CLAUDE_CODE_ENTRYPOINT:-}" | LC_ALL=C tr 'A-Z' 'a-z')"
  app="${app%.}"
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

  if [ -z "$agent" ]; then
    # Only what the log shows is tidied.
    app="$(printf '%s' "$app" | LC_ALL=C tr -cd 'a-z0-9_-')"
    app="${app:0:32}"
    left_out "Not counted: the plugin does not count in this app (entrypoint: ${app:-not set})."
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
