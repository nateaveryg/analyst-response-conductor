#!/usr/bin/env bash
# ==============================================================================
# Standalone macOS Chrome Launcher and Tunnel Automation Script
#
# Launches Google Chrome with remote debugging on macOS.
# Opens the SSH reverse tunnel to Cloudtop for Option C rehearsals.
# ==============================================================================

set -euo pipefail

CLOUDTOP_HOST="${CLOUDTOP_HOST:-averyn-codeassist.c.googlers.com}"
CDP_PORT="${CDP_PORT:-9222}"
CHROME_APP="${CHROME_APP:-/Applications/Google Chrome.app}"
CHROME_USER_DATA_DIR="${CHROME_USER_DATA_DIR:-$HOME/chrome-debug}"
DRY_RUN=false
PROBE_TIMEOUT="${PROBE_TIMEOUT:-15}"
SSH_PID=""

show_help() {
  cat << 'HELP_EOF'
Usage: launch_macos_rehearsal.sh [OPTIONS]

Automates macOS Google Chrome launching and SSH reverse tunneling for EBC rehearsals.

Options:
  --dry-run, -d           Print commands without launching Chrome or establishing the tunnel.
  --port=<port>, -p       Local and remote CDP port (default: 9222).
  --host=<host>           Cloudtop remote host (default: averyn-codeassist.c.googlers.com).
  --user-data-dir=<dir>   Chrome user data directory (default: $HOME/chrome-debug).
  --timeout=<sec>, -t     CDP probe timeout in seconds (default: 15).
  --help, -h              Display this help message and exit.
HELP_EOF
}

expand_path() {
  local p="$1"
  if [[ "${p}" == "~"* ]]; then
    echo "${HOME}${p:1}"
  else
    echo "${p}"
  fi
}

validate_port() {
  local port_val="$1"
  if [[ -z "${port_val}" ]] || ! [[ "${port_val}" =~ ^[0-9]+$ ]] || [[ ${#port_val} -gt 5 ]] || [[ "$((10#$port_val))" -lt 1 ]] || [[ "$((10#$port_val))" -gt 65535 ]]; then
    echo "Error: Invalid port '${port_val}'. Port must be an integer between 1 and 65535." >&2
    exit 1
  fi
}

validate_positive_int() {
  local val="$1"
  local name="$2"
  if [[ -z "${val}" ]] || ! [[ "${val}" =~ ^[0-9]+$ ]] || [[ ${#val} -gt 9 ]] || [[ "$((10#$val))" -lt 1 ]]; then
    echo "Error: ${name} must be a positive integer." >&2
    exit 1
  fi
}

validate_non_empty() {
  local val="$1"
  local name="$2"
  if [[ -z "${val// }" ]]; then
    echo "Error: ${name} cannot be empty." >&2
    exit 1
  fi
}

cleanup() {
  local exit_sig="${1:-SIGINT}"
  trap - SIGINT SIGTERM EXIT
  echo ""
  echo "Shutting down rehearsal tunnel..."
  if [[ -n "${SSH_PID:-}" ]] && kill -0 "${SSH_PID}" 2>/dev/null; then
    kill "${SSH_PID}" 2>/dev/null || true
    wait "${SSH_PID}" 2>/dev/null || true
  fi
  echo "Rehearsal tunnel closed cleanly."
  if [[ "${exit_sig}" == "SIGTERM" ]]; then
    exit 143
  else
    exit 130
  fi
}

trap 'cleanup SIGINT' SIGINT
trap 'cleanup SIGTERM' SIGTERM

# Parse command line flags
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run|-d)
      DRY_RUN=true
      shift
      ;;
    --port=*)
      CDP_PORT="${1#*=}"
      validate_port "${CDP_PORT}"
      CDP_PORT="$((10#$CDP_PORT))"
      shift
      ;;
    --port|-p)
      if [[ $# -lt 2 ]] || [[ "${2:-}" =~ ^- ]]; then
        echo "Error: Option $1 requires a port argument." >&2
        exit 1
      fi
      CDP_PORT="$2"
      validate_port "${CDP_PORT}"
      CDP_PORT="$((10#$CDP_PORT))"
      shift 2
      ;;
    --host=*)
      CLOUDTOP_HOST="${1#*=}"
      validate_non_empty "${CLOUDTOP_HOST}" "Host"
      shift
      ;;
    --host)
      if [[ $# -lt 2 ]] || [[ "${2:-}" =~ ^- ]]; then
        echo "Error: Option $1 requires a host argument." >&2
        exit 1
      fi
      CLOUDTOP_HOST="$2"
      validate_non_empty "${CLOUDTOP_HOST}" "Host"
      shift 2
      ;;
    --user-data-dir=*)
      CHROME_USER_DATA_DIR="$(expand_path "${1#*=}")"
      validate_non_empty "${CHROME_USER_DATA_DIR}" "User data directory"
      shift
      ;;
    --user-data-dir)
      if [[ $# -lt 2 ]] || [[ "${2:-}" =~ ^- ]]; then
        echo "Error: Option $1 requires a directory argument." >&2
        exit 1
      fi
      CHROME_USER_DATA_DIR="$(expand_path "$2")"
      validate_non_empty "${CHROME_USER_DATA_DIR}" "User data directory"
      shift 2
      ;;
    --timeout=*)
      PROBE_TIMEOUT="${1#*=}"
      validate_positive_int "${PROBE_TIMEOUT}" "Timeout"
      PROBE_TIMEOUT="$((10#$PROBE_TIMEOUT))"
      shift
      ;;
    --timeout|-t)
      if [[ $# -lt 2 ]] || [[ "${2:-}" =~ ^- ]]; then
        echo "Error: Option $1 requires a timeout argument." >&2
        exit 1
      fi
      PROBE_TIMEOUT="$2"
      validate_positive_int "${PROBE_TIMEOUT}" "Timeout"
      PROBE_TIMEOUT="$((10#$PROBE_TIMEOUT))"
      shift 2
      ;;
    --help|-h)
      show_help
      exit 0
      ;;
    *)
      echo "Error: Unknown option: $1" >&2
      show_help >&2
      exit 1
      ;;
  esac
done

validate_port "${CDP_PORT}"
CDP_PORT="$((10#$CDP_PORT))"
validate_positive_int "${PROBE_TIMEOUT}" "Probe timeout"
PROBE_TIMEOUT="$((10#$PROBE_TIMEOUT))"
validate_non_empty "${CLOUDTOP_HOST}" "Host"
CHROME_USER_DATA_DIR="$(expand_path "${CHROME_USER_DATA_DIR}")"
validate_non_empty "${CHROME_USER_DATA_DIR}" "User data directory"
validate_non_empty "${CHROME_APP}" "Chrome app path"

echo "================================================================================"
echo " macOS Presentation Rehearsal Launcher & Cloudtop Tunnel"
echo " Host:          ${CLOUDTOP_HOST}"
echo " Port:          ${CDP_PORT}"
echo " User Data Dir: ${CHROME_USER_DATA_DIR}"
echo " Timeout:       ${PROBE_TIMEOUT}s"
echo " Dry Run:       ${DRY_RUN}"
echo "================================================================================"

# Step 1: Verify Google Chrome installation
if [[ "${DRY_RUN}" == "true" ]]; then
  echo "[Dry Run] Verifying Google Chrome presence at ${CHROME_APP}..."
else
  if [[ ! -d "${CHROME_APP}" ]]; then
    echo "Error: Google Chrome not found at ${CHROME_APP}." >&2
    echo "Please install Google Chrome before launching the rehearsal tunnel." >&2
    exit 1
  fi
  echo "Google Chrome verified at ${CHROME_APP}."
fi

# Step 2: Launch Chrome via LaunchServices
CHROME_LAUNCH_CMD="open -n -a \"Google Chrome\" --args --remote-debugging-port=${CDP_PORT} --remote-allow-origins=\"*\" --user-data-dir=\"${CHROME_USER_DATA_DIR}\""

if [[ "${DRY_RUN}" == "true" ]]; then
  echo "[Dry Run] Launching Google Chrome via LaunchServices:"
  echo "  ${CHROME_LAUNCH_CMD}"
else
  echo "Launching Google Chrome with remote debugging on port ${CDP_PORT}..."
  mkdir -p "${CHROME_USER_DATA_DIR}"
  open -n -a "Google Chrome" --args \
    --remote-debugging-port="${CDP_PORT}" \
    --remote-allow-origins="*" \
    --user-data-dir="${CHROME_USER_DATA_DIR}"
fi

# Step 3: Verify local port 9222 responds on macOS via curl
CURL_VERIFY_CMD="curl -s http://127.0.0.1:${CDP_PORT}/json/version"

if [[ "${DRY_RUN}" == "true" ]]; then
  echo "[Dry Run] Verifying local port ${CDP_PORT} responds via curl:"
  echo "  ${CURL_VERIFY_CMD}"
else
  echo "Verifying local CDP endpoint on port ${CDP_PORT}..."
  elapsed=0
  connected=false
  while [[ $elapsed -lt $PROBE_TIMEOUT ]]; do
    if curl -s -f "http://127.0.0.1:${CDP_PORT}/json/version" >/dev/null 2>&1; then
      connected=true
      break
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done

  if [[ "${connected}" != "true" ]]; then
    echo "Error: Timed out waiting for Chrome CDP on port ${CDP_PORT}." >&2
    echo "Troubleshooting:" >&2
    echo "1. Verify Chrome is running with remote debugging enabled." >&2
    echo "2. Check System Settings > Privacy & Security > App Management if Terminal was blocked." >&2
    exit 1
  fi
  echo "Local Chrome CDP responder verified on port ${CDP_PORT}."
fi

# Step 4: Establish SSH reverse port tunnel to Cloudtop
SSH_TUNNEL_CMD="ssh -N -R ${CDP_PORT}:127.0.0.1:${CDP_PORT} ${CLOUDTOP_HOST}"

if [[ "${DRY_RUN}" == "true" ]]; then
  echo "[Dry Run] Establishing SSH reverse tunnel to Cloudtop:"
  echo "  ${SSH_TUNNEL_CMD}"
  echo "Dry run completed successfully."
  exit 0
fi

echo "Establishing SSH reverse port tunnel to ${CLOUDTOP_HOST}..."
echo "Press Ctrl+C to terminate the tunnel."
ssh -N -R "${CDP_PORT}:127.0.0.1:${CDP_PORT}" "${CLOUDTOP_HOST}" &
SSH_PID=$!
wait "${SSH_PID}"
