#!/usr/bin/env bash
# Copies the integration to a Home Assistant server with rsync over SSH, into
# <configuration folder>/custom_components/price_checker. Files there that no
# longer exist here are deleted; nothing outside that folder is touched.
#
#   scripts/deploy.sh root@homeassistant.local
#   scripts/deploy.sh root@homeassistant.local --dry-run   only show what would change
#
# Settings, as environment variables:
#
#   CONFIGURATION_FOLDER   Home Assistant's configuration folder on the server,
#                          the one holding configuration.yaml (default: /config)
#   SSH_PORT               the server's SSH port (default: from your SSH settings, or 22)
#
# The server needs SSH access and rsync. Restart Home Assistant afterwards to
# load the new version.
set -euo pipefail
cd "$(dirname "$0")/.."

show_usage() {
    echo "usage: scripts/deploy.sh [user@]host [--dry-run]" >&2
    exit 2
}

server=""
rsync_options=()
for argument in "$@"; do
    case "$argument" in
        --dry-run) rsync_options+=(--dry-run) ;;
        -*) show_usage ;;
        *)
            [ -z "$server" ] || show_usage
            server="$argument"
            ;;
    esac
done
[ -n "$server" ] || show_usage

configuration_folder="${CONFIGURATION_FOLDER:-/config}"
configuration_folder="${configuration_folder%/}"
destination="$configuration_folder/custom_components/price_checker"

# The steps below share one SSH connection, so a password is asked for once.
# The connection's socket is in a private folder and is closed at the end.
connection_folder="$(mktemp -d /tmp/price_checker_deploy.XXXXXX)"
ssh_command=(ssh -o ControlMaster=auto -o ControlPersist=60 -o "ControlPath=$connection_folder/socket")
if [ -n "${SSH_PORT:-}" ]; then
    ssh_command+=(-p "$SSH_PORT")
fi

close_connection() {
    "${ssh_command[@]}" -O exit "$server" 2> /dev/null || true
    rm -rf "$connection_folder"
}
trap close_connection EXIT

# Check the folder first, so a wrong setting cannot copy to, or delete from,
# some other place on the server.
check="$(printf 'if [ -f %q ]; then echo found; else echo missing; fi' "$configuration_folder/configuration.yaml")"
if ! answer="$("${ssh_command[@]}" "$server" "$check")"; then
    echo "error: could not connect to $server over SSH" >&2
    exit 1
fi
if [ "$answer" != "found" ]; then
    echo "error: there is no configuration.yaml in $configuration_folder on $server." >&2
    echo "Set CONFIGURATION_FOLDER to Home Assistant's configuration folder." >&2
    exit 1
fi

if [ ${#rsync_options[@]} -eq 0 ]; then
    "${ssh_command[@]}" "$server" "$(printf 'mkdir -p %q' "$destination")"
fi

rsync --recursive --links --times --perms --chmod=D755,F644 --compress \
    --delete --delete-excluded --exclude=__pycache__ --itemize-changes --protect-args \
    --rsh="${ssh_command[*]}" "${rsync_options[@]}" \
    custom_components/price_checker/ "$server:$destination/"

if [ ${#rsync_options[@]} -eq 0 ]; then
    echo "Copied to $server:$destination. Restart Home Assistant to load it."
else
    echo "Dry run: nothing was changed."
fi
