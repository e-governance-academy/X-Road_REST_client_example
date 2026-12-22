#!/bin/bash
# Removes everything installed by x-road_rest_client_example_deploy.sh:
#   systemd template unit and its instances, log file, certificates, private keys, ASiC files,
#   virtual environment and the cloned repository.
# Run it from the X-Road_REST_client_example directory: ./remove.sh
#
# System packages are kept by default, because other software on the host may use them.
# Set REMOVE_PACKAGES="true" to also remove Python from the deadsnakes PPA (see below).
REMOVE_PACKAGES="${REMOVE_PACKAGES:-false}"

DAEMON_NAME=x-road_rest_client_example
WORKING_FOLDER=X-Road_REST_client_example
CONFIG_FILE="config.ini"
PYTHON_VERSION="3.12"   # must match PYTHON_VERSION of x-road_rest_client_example_deploy.sh

# Read a value from config.ini: exact key match inside the given section, inline "# comment" removed
function read_ini() {
    awk -v section="$1" -v key="$2" '
        /^[[:space:]]*\[/ { in_section = ($0 ~ "^[[:space:]]*\\[" section "\\]") ; next }
        in_section {
            line = $0; sub(/[[:space:]]+#.*$/, "", line)
            split(line, kv, "="); k = kv[1]; gsub(/[[:space:]]/, "", k)
            if (k == key) { v = substr(line, index(line, "=") + 1); gsub(/^[[:space:]]+|[[:space:]]+$/, "", v); print v; exit }
        }' "$CONFIG_FILE"
}

# Ensure the script is run from inside the project directory
if [ "$(basename "$PWD")" != "$WORKING_FOLDER" ] || [ ! -f "$CONFIG_FILE" ]; then
    echo "Please run this script from the $WORKING_FOLDER directory (with $CONFIG_FILE)."
    exit 1
fi
PROJECT_PATH="$PWD"

# Read everything needed from config.ini before the repository is deleted
LOG_FILE=$(read_ini "logging" "filename")
DATA_DIRS=""
for KEY in cert_path key_path asic_path; do
    DIR=$(read_ini "xroad" "$KEY")
    [ -n "$DIR" ] && DATA_DIRS="$DATA_DIRS $(realpath -m "$DIR")"
done

# Stop and disable the web client listeners (template unit instances) and the unit of previous versions
for INSTANCE in $DAEMON_NAME@http $DAEMON_NAME@https $DAEMON_NAME; do
    sudo systemctl disable --now $INSTANCE 2>/dev/null || true
done
sudo rm -f /etc/systemd/system/$DAEMON_NAME@.service /etc/systemd/system/$DAEMON_NAME.service
sudo systemctl daemon-reload
sudo systemctl reset-failed "$DAEMON_NAME@*" $DAEMON_NAME 2>/dev/null || true

# Remove the log file
if [ -n "$LOG_FILE" ] && [ -f "$LOG_FILE" ]; then
    sudo rm -f "$LOG_FILE"
    echo "Log file $LOG_FILE removed."
fi

# Remove certificates, private keys and ASiC files configured outside the project directory
# (by default they are inside it and are removed with it below)
for DIR in $DATA_DIRS; do
    case "$DIR" in
        "$PROJECT_PATH"/*) ;;                               # inside the project directory
        /|/etc|/etc/*|/usr|/usr/*|/var|/home|"$HOME") echo "Not removing $DIR (unsafe path), remove it manually." ;;
        *) if [ -d "$DIR" ]; then sudo rm -rf "$DIR"; echo "Removed $DIR"; fi ;;
    esac
done

# Remove the repository and virtual environment
cd ../
sudo rm -rf $WORKING_FOLDER

# Optionally remove Python from the deadsnakes PPA - only where it is not the system Python (e.g. Ubuntu 22.04)
if [ "$REMOVE_PACKAGES" = "true" ] && \
   [ "$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)" != "$PYTHON_VERSION" ]; then
    sudo apt purge -y "python$PYTHON_VERSION" "python$PYTHON_VERSION-venv"
    sudo add-apt-repository -y --remove ppa:deadsnakes/ppa 2>/dev/null || true
    sudo apt autoremove -y
fi

echo "$DAEMON_NAME has been removed."
