#!/usr/bin/env bash
# Wait for a job that scripts/watched-run.sh started, without polling by hand. It follows
# /tmp/Spendle/<name>.status every 10 seconds until the job finishes or is stalled, then prints
# the final verdict and exits with the job's own exit code (or 3 when the job was stopped for
# silence).
# The directory is one per project, so two projects being tested at the same time never read each
# other's verdicts or overwrite each other's files (PLAN.md section 5, D28).
#
# Usage: scripts/await-run.sh NAME [--poll SECONDS] [--timeout SECONDS]
#   NAME              the name given to watched-run.sh
#   --poll SECONDS     how often to look (default 10)
#   --timeout SECONDS  give up waiting after this long (default 0: wait without limit)
#   -h, --help         this text
#
# Examples:
#   scripts/await-run.sh gate
#
# Exit: the job's own exit code; 3 for a stalled job; 4 for a timeout; 2 for a bad usage.
set -euo pipefail

usage() {
  sed -n '2,17p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

name=""
poll=10
timeout=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --poll)
      poll="${2:?await-run: --poll needs a value}"
      shift 2
      ;;
    --timeout)
      timeout="${2:?await-run: --timeout needs a value}"
      shift 2
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    -*)
      echo "await-run: unknown option '$1'" >&2
      usage >&2
      exit 2
      ;;
    *)
      if [[ -n "$name" ]]; then
        echo "await-run: name given twice ('$name', then '$1')" >&2
        exit 2
      fi
      name="$1"
      shift
      ;;
  esac
done

if [[ -z "$name" ]]; then
  usage >&2
  exit 2
fi
if [[ ! "$name" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "await-run: name must be letters, digits, dot, dash or underscore: '$name'" >&2
  exit 2
fi
if [[ ! "$poll" =~ ^[1-9][0-9]*$ || ! "$timeout" =~ ^[0-9]+$ ]]; then
  echo "await-run: --poll must be a whole number of seconds and --timeout may be zero" >&2
  exit 2
fi

# The same directory the watcher writes to: one per project (PLAN.md section 5, D28).
log="/tmp/Spendle/${name}.log"
status="/tmp/Spendle/${name}.status"
start=$(date +%s)

while true; do
  if [[ -f "$status" ]]; then
    line="$(cat "$status")"
    printf '[await-run] %s\n' "$line"
    case "$line" in
      finished*)
        code="${line#* exit=}"
        code="${code%% *}"
        printf '[await-run] %s finished with exit=%s\n' "$name" "$code"
        exit "$code"
        ;;
      stalled*)
        printf '[await-run] %s was stopped for silence; read %s and report why it went quiet\n' \
          "$name" "$log" >&2
        exit 3
        ;;
    esac
  fi

  now=$(date +%s)
  if ((timeout > 0 && now - start >= timeout)); then
    printf '[await-run] %s is still running after %ss; giving up waiting\n' "$name" "$timeout" >&2
    exit 4
  fi
  sleep "$poll"
done
