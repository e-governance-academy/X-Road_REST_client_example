#!/bin/bash

set -e

# ----------------------------------------------------------------------------------------------------------------------
# Deployment options
# ----------------------------------------------------------------------------------------------------------------------
SERVICE_NAME=x-road_rest_client_example
GIT_REPO=https://github.com/e-governance-academy/X-Road_REST_client_example.git
WORKING_FOLDER=X-Road_REST_client_example
VENV_DIR=venv
PYTHON_VERSION="3.12" # Python version used by the web client; on Ubuntu 22.04 it is installed from the deadsnakes PPA
                      # alongside the system Python 3.10 (which stays the default python3)
PYTHON_BIN="python$PYTHON_VERSION"

# Browser access to the web client. Comment out a line to disable that listener (at least one must stay enabled).
HTTP_PORT="5000"      # plain HTTP
HTTPS_PORT="5001"     # HTTPS with a self-signed certificate (generated automatically, reused on redeployment)

# Download of signed messages (ASiC) from the X-Road Security Server.
# Keep "false" unless message logging is enabled on the Security Server.
ASIC_DOWNLOAD="false"

# ----------------------------------------------------------------------------------------------------------------------

HTTP_PORT="${HTTP_PORT:-}"
HTTPS_PORT="${HTTPS_PORT:-}"
if [ -z "$HTTP_PORT" ] && [ -z "$HTTPS_PORT" ]; then
    echo "ERROR: both HTTP_PORT and HTTPS_PORT are disabled, enable at least one of them."
    exit 1
fi

# Updating packages and installing required dependencies
sudo apt update
sudo apt install -y git openssl

# Installing the required Python version (from the deadsnakes PPA if Ubuntu does not provide it, e.g. Ubuntu 22.04)
if ! apt-cache show "$PYTHON_BIN-venv" > /dev/null 2>&1; then
    sudo apt install -y software-properties-common
    sudo add-apt-repository -y ppa:deadsnakes/ppa
    sudo apt update
fi
sudo apt install -y "$PYTHON_BIN" "$PYTHON_BIN-venv"
if ! command -v "$PYTHON_BIN" > /dev/null 2>&1; then
    echo "ERROR: $PYTHON_BIN is not available, aborting."
    exit 1
fi

# Cloning the repository (skipped on redeployment)
if [ -d "$WORKING_FOLDER" ]; then
    echo "Directory $WORKING_FOLDER already exists, skipping clone."
else
    git clone $GIT_REPO
fi
cd $WORKING_FOLDER

# Creating and activating a virtual environment
# (recreated if it was created with another Python version)
if [ -x "$VENV_DIR/bin/python" ] && [ "$($VENV_DIR/bin/python -c 'import sys; print("%d.%d" % sys.version_info[:2])')" != "$PYTHON_VERSION" ]; then
    echo "Existing virtual environment uses another Python version, recreating..."
    rm -rf "$VENV_DIR"
fi
"$PYTHON_BIN" -m venv $VENV_DIR
source $VENV_DIR/bin/activate

# Installing dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Writing the deployment options to config.ini (an empty value comments the option out)
set_ini_option() {
    local key="$1" value="$2"
    if [ -n "$value" ]; then
        sed -i -E "s|^[#[:space:]]*${key}[[:space:]]*=.*$|${key} = ${value}|" config.ini
    else
        sed -i -E "s|^[[:space:]]*(${key}[[:space:]]*=.*)$|# \1|" config.ini
    fi
}
set_ini_option http_port "$HTTP_PORT"
set_ini_option https_port "$HTTPS_PORT"
set_ini_option asic_download "$ASIC_DOWNLOAD"

# Generating the self-signed HTTPS certificate (existing certificate and key are reused)
if [ -n "$HTTPS_PORT" ]; then
    CERT_PATH=$(sed -n -E 's/^cert_path[[:space:]]*=[[:space:]]*(.*)$/\1/p' config.ini | head -n 1)
    WEB_CERT=$(sed -n -E 's/^tls_cert_file[[:space:]]*=[[:space:]]*(.*)$/\1/p' config.ini | head -n 1)
    WEB_KEY=$(sed -n -E 's/^tls_key_file[[:space:]]*=[[:space:]]*(.*)$/\1/p' config.ini | head -n 1)
    KEY_PATH=$(sed -n -E 's/^key_path[[:space:]]*=[[:space:]]*(.*)$/\1/p' config.ini | head -n 1)
    bash ./generate_web_tls_cert.sh "${CERT_PATH:-certs}" "${WEB_CERT:-web_cert.pem}" "${WEB_KEY:-web_key.pem}" "${KEY_PATH:-keys}"
fi

# Removing the unit of previous versions (single plain-HTTP unit) to free its port
if [ -f /etc/systemd/system/$SERVICE_NAME.service ]; then
    sudo systemctl disable --now $SERVICE_NAME || true
    sudo rm -f /etc/systemd/system/$SERVICE_NAME.service
fi

# Creating the systemd template unit file: one instance per listener (@http, @https)
sudo bash -c "cat > /etc/systemd/system/$SERVICE_NAME@.service" <<EOL
[Unit]
Description=X-Road REST client example (%i listener)
After=network.target

[Service]
User=$USER
WorkingDirectory=$(pwd)
Environment="PATH=$(pwd)/$VENV_DIR/bin"
Environment="WEB_LISTENER=%i"
ExecStart=$(pwd)/$VENV_DIR/bin/gunicorn -c gunicorn_conf.py app:app
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOL

# Reloading systemd to apply the changes
sudo systemctl daemon-reload

# Enabling the configured listeners and disabling the others
INSTANCES=""
for LISTENER in http https; do
    if { [ "$LISTENER" = "http" ] && [ -n "$HTTP_PORT" ]; } || { [ "$LISTENER" = "https" ] && [ -n "$HTTPS_PORT" ]; }; then
        sudo systemctl enable $SERVICE_NAME@$LISTENER
        INSTANCES="$INSTANCES $SERVICE_NAME@$LISTENER"
    else
        sudo systemctl disable --now $SERVICE_NAME@$LISTENER 2>/dev/null || true
    fi
done

echo "✔️ Service instance(s) enabled:$INSTANCES"
[ -n "$HTTP_PORT" ]  && echo "    HTTP:  http://<your_server_ip>:$HTTP_PORT"
[ -n "$HTTPS_PORT" ] && echo "    HTTPS: https://<your_server_ip>:$HTTPS_PORT (self-signed certificate)"
echo "ℹ️  Please fill the configuration file if needed."
echo "▶️  Start service with:"
echo "    sudo systemctl start$INSTANCES"
