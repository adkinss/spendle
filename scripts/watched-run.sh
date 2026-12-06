#!/usr/bin/env bash
# Run a long job once and watch it, so nobody has to sit and poll a log by hand. Its output goes to
# /tmp/Spendle/<name>.log, and every --poll seconds a one-line verdict is written to stdout and
# to /tmp/Spendle/<name>.status. The job is done when it exits: the wrapper prints its exit code,
# appends it to the log as `exit=<code>`.
#
# The directory is one per project, so two projects being tested at the same time never read each
# other's verdicts or overwrite each other's files (PLAN.md section 5, D28).
#
# Nothing is stopped for being slow. The only thing that stops a job is silence: when the log has
# not grown for --idle seconds the job is stopped, whole process group and all, the wrapper says
# there may be a problem, and it exits 3. Any new output resets that timer, so a test that prints
# for an hour is left alone.
#
# Usage: scripts/watched-run.sh NAME [options] -- COMMAND [ARGS...]
#   NAME             gives the two files: /tmp/Spendle/NAME.log and /tmp/Spendle/NAME.status
#   --poll SECONDS   how often to look (default 10)
#   --idle SECONDS   how long with no new output before the job is stopped (default 300)
#   --on-abort CMD   run CMD through bash after a job is stopped, e.g. to clear a container
#   -h, --help       this text
#
# Examples:
#   scripts/watched-run.sh gate -- scripts/check.sh
#   setsid nohup scripts/watched-run.sh gate -- scripts/check.sh >/dev/null 2>&1 &
#   cat /tmp/Spendle/gate.status     # the verdict, once the job has finished
#
# Exit: the job's own exit code; 3 if the job was stopped for lack of output; 2 for a bad usage.
set -euo pipefail
# Job control, so each background job is its own process group and can be stopped as a whole.
set -m

usage() {
  sed -n '2,27p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

name=""
poll=10
idle=300
on_abort=""
command=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --poll)
      poll="${2:?watched-run: --poll needs a value}"
      shift 2
      ;;
    --idle)
      idle="${2:?watched-run: --idle needs a value}"
      shift 2
      ;;
    --on-abort)
      on_abort="${2:?watched-run: --on-abort needs a value}"
      shift 2
      ;;
    --)
      shift
      command=("$@")
      break
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    -*)
      echo "watched-run: unknown option '$1'" >&2
      usage >&2
      exit 2
      ;;
    *)
      if [[ -n "$name" ]]; then
        echo "watched-run: name given twice ('$name', then '$1')" >&2
        exit 2
      fi
      name="$1"
      shift
      ;;
  esac
done

if [[ -z "$name" || ${#command[@]} -eq 0 ]]; then
  usage >&2
  exit 2
fi
if [[ ! "$name" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "watched-run: name must be letters, digits, dot, dash or underscore: '$name'" >&2
  exit 2
fi
if [[ ! "$poll" =~ ^[1-9][0-9]*$ || ! "$idle" =~ ^[1-9][0-9]*$ ]]; then
  echo "watched-run: --poll and --idle must be whole numbers of seconds" >&2
  exit 2
fi

# Everything a run writes goes into the project's own directory, so two projects being tested at the
# same time never read or overwrite each other's files (PLAN.md section 5, D28).
runs_dir="/tmp/Spendle"
mkdir -p "$runs_dir"
log="$runs_dir/${name}.log"
status="$runs_dir/${name}.status"
code_file="$runs_dir/${name}.exit"
rm -f "$code_file"

printf '# watched-run %s\n' "$name" > "$log"
printf '# started %s\n' "$(date -Is)" >> "$log"
printf '# command %s\n' "${command[*]}" >> "$log"

lines=$(wc -l < "$log")
bytes=$(wc -c < "$log")
start=$(date +%s)
last_lines=$lines
last_bytes=$bytes
last_change=$start

# One atomic line, so a reader never sees a half-written status.
record() {
  printf '%s\n' "$1" > "$status.tmp"
  mv -f "$status.tmp" "$status"
}

# Stop the job and everything it started. Gentle first, then firm.
stop_job() {
  kill -s TERM -- "-$watcher_child" 2>/dev/null || kill -s TERM "$watcher_child" 2>/dev/null || true
  local i
  for ((i = 0; i < 10; i++)); do
    kill -0 "$watcher_child" 2>/dev/null || break
    sleep 1
  done
  kill -s KILL -- "-$watcher_child" 2>/dev/null || kill -s KILL "$watcher_child" 2>/dev/null || true
  wait "$watcher_child" 2>/dev/null || true
  if [[ -n "$on_abort" ]]; then
    printf '[watched-run] %s: running --on-abort: %s\n' "$name" "$on_abort" >&2
    bash -c "$on_abort" || true
  fi
}

# The job runs in its own subshell in its own process group. The subshell outlives the command only
# long enough to write the exit code to a file, which is how the loop below learns the job is done
# (a process group leader that has exited is still visible to `kill -0`, so liveness is not enough).
{
  set +e
  "${command[@]}" >>"$log" 2>&1 </dev/null
  printf '%s\n' "$?" > "$code_file"
} &
watcher_child=$!

while true; do
  now=$(date +%s)
  lines=$(wc -l < "$log")
  bytes=$(wc -c < "$log")
  if ((lines > last_lines || bytes > last_bytes)); then
    last_lines=$lines
    last_bytes=$bytes
    last_change=$now
  fi
  elapsed=$((now - start))
  quiet=$((now - last_change))

  if [[ -f "$code_file" ]]; then
    wait "$watcher_child" 2>/dev/null || true
    code="$(cat "$code_file")"
    code="${code:-1}"
    printf 'exit=%s\n' "$code" >> "$log"
    record "finished name=$name exit=$code seconds=$elapsed lines=$lines bytes=$bytes at=$(date -Is)"
    printf '[watched-run] %s finished: exit=%s, %ss, %s lines, log %s\n' \
      "$name" "$code" "$elapsed" "$lines" "$log"
    exit "$code"
  fi

  record "running name=$name pid=$watcher_child lines=$lines bytes=$bytes quiet=${quiet}s elapsed=${elapsed}s at=$(date -Is)"
  printf '[watched-run] %s running: %s lines, %ss since last output, %ss so far\n' \
    "$name" "$lines" "$quiet" "$elapsed"

  if ((quiet >= idle)); then
    stop_job
    printf '# watched-run: no output for %ss and still running; stopped the job\n' "$quiet" >> "$log"
    record "stalled name=$name quiet=${quiet}s lines=$lines bytes=$bytes elapsed=${elapsed}s at=$(date -Is)"
    printf '[watched-run] %s STALLED: no new output for %ss and it had not finished. There may be a problem; the job was stopped.\n' \
      "$name" "$quiet" >&2
    exit 3
  fi

  sleep "$poll"
done

