# 🛠️ Manual Client Installation

You can install the web client manually without using the installation script. The steps below produce the same result as the [installation script](./script_installation.md).

To begin, you need a clean Ubuntu system (24.04 recommended, 22.04 supported). All required packages and repositories will be set up during installation.

**To install this web client manually, follow these steps:**

### 1. Install required packages:

```bash
sudo apt update
sudo apt install -y git openssl
```

### 2. Install Python 3.12

On Ubuntu 24.04 Python 3.12 is available from the standard repositories. On Ubuntu 22.04 (where the system Python is 3.10, e.g. required by the X-Road Security Server) add the deadsnakes PPA first; Python 3.12 is installed alongside and the system `python3` stays unchanged:

```bash
# Ubuntu 22.04 only:
sudo apt install -y software-properties-common
sudo add-apt-repository -y ppa:deadsnakes/ppa
sudo apt update
```

```bash
sudo apt install -y python3.12 python3.12-venv
```

### 3. Clone the repository

```bash
git clone https://github.com/e-governance-academy/X-Road_REST_client_example.git
```

### 4. Navigate to the web client directory

```bash
cd X-Road_REST_client_example
```

### 5. Create a virtual environment
```bash
python3.12 -m venv venv
```

### 6. Activate the virtual environment
```bash
source venv/bin/activate
```

### 7. Install dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 8. Configure the web client according to the [configuration instructions](./configuration.md)

In the `[web]` section choose the browser listeners: `http_port = 5000` (plain HTTP) and `https_port = 5001` (HTTPS). Comment out the port of a listener you do not need.

To enable the download of signed messages (ASiC), set `asic_download = true` in the `[xroad]` section (only if message logging is enabled on the X-Road Security Server).

### 9. Generate the self-signed HTTPS certificate (only if HTTPS is enabled)

```bash
bash ./generate_web_tls_cert.sh certs web_cert.pem web_key.pem keys
```

The arguments must match `cert_path`, `tls_cert_file`, `tls_key_file` and `key_path` in `config.ini`. The private key is written to the `keys` directory, which is not accessible from the web interface. The certificate contains the host names and all IP addresses of the server. If the files already exist, they are reused.

### 10. Create a systemd template unit file for starting the web client:

```bash
sudo bash -c "cat > /etc/systemd/system/x-road_rest_client_example@.service" << EOL
[Unit]
Description=X-Road REST client example (%i listener)
After=network.target

[Service]
User=$USER
WorkingDirectory=$(pwd)
Environment="PATH=$(pwd)/venv/bin"
Environment="WEB_LISTENER=%i"
ExecStart=$(pwd)/venv/bin/gunicorn -c gunicorn_conf.py app:app
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOL
```

If a previous version of the web client was installed with the single unit `x-road_rest_client_example.service`, remove it first to free port 5000:

```bash
sudo systemctl disable --now x-road_rest_client_example
sudo rm -f /etc/systemd/system/x-road_rest_client_example.service
```

### 11. Reload systemd configuration:

```bash
sudo systemctl daemon-reload
```

### 12. Enable the listeners to start automatically

Enable the instance of each listener configured in `config.ini` (omit the one you have disabled):

```bash
sudo systemctl enable x-road_rest_client_example@http x-road_rest_client_example@https
```

Administration of the web client should follow the [web client administration guidelines](/README.md#client-administration)

##
The materials were created with support from the international technical assistance project “Bangladesh e-governance (BGD)”.
