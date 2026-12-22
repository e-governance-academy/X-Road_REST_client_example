## Manual Web Client Removal

The steps below remove everything installed by the [installation script](./script_installation.md). They do the same as `remove.sh`.

**Run the commands from the `X-Road_REST_client_example` directory** (step 5 leaves it).

### 1. Note the log file and the certificate, key and ASiC directories

```bash
grep -E '^(filename|cert_path|key_path|asic_path)' config.ini
```

### 2. Stop and remove the listeners and the systemd unit

```bash
sudo systemctl disable --now x-road_rest_client_example@http x-road_rest_client_example@https
sudo rm -f /etc/systemd/system/x-road_rest_client_example@.service /etc/systemd/system/x-road_rest_client_example.service
sudo systemctl daemon-reload
```

### 3. Delete the log file

```bash
sudo rm -f /tmp/x-road_rest_client_example.log
```

(or the `filename` value from step 1, if it was changed).

### 4. Delete certificates, private keys and ASiC files configured outside the project directory

By default (`certs`, `keys`, `asic`) they are inside the project directory and are deleted in step 5. If `cert_path`, `key_path` or `asic_path` point elsewhere, delete those directories:

```bash
sudo rm -rf /path/from/step/1
```

### 5. Delete the project directory (repository, virtual environment, certificates, keys, ASiC files)

```bash
cd ..
sudo rm -rf X-Road_REST_client_example
```

### 6. Remove Python 3.12 (optional, Ubuntu 22.04 only)

On Ubuntu 22.04 Python 3.12 was installed from the deadsnakes PPA. If no other software uses it:

```bash
sudo apt purge -y python3.12 python3.12-venv
sudo add-apt-repository -y --remove ppa:deadsnakes/ppa
sudo apt autoremove -y
```

Do **not** remove `python3.12` on Ubuntu 24.04 (it is the system Python there), and do not remove `git` or `openssl`, which the operating system or other software may need.

**Note:** the output of the web client processes is kept in the systemd journal (`journalctl -u 'x-road_rest_client_example@*'`) until the journal rotates it; it cannot be deleted for a single service.

##
The materials were created with support from the international technical assistance project “Bangladesh e-governance (BGD)”.
