## Installation via the `x-road_rest_client_example_deploy.sh` Script

To automate the installation process and further operation of the web client, a script named `x-road_rest_client_example_deploy.sh` was created.

**This script:**

1. Installs the system software dependencies required for the web client, including Python 3.12 (from the deadsnakes PPA on Ubuntu 22.04, alongside the system Python 3.10).
2. Clones the repository (skipped if the directory already exists, e.g. on redeployment).
3. Creates and activates a virtual environment with Python 3.12 (recreated if it was created with another Python version).
4. Installs Python dependencies.
5. Writes the deployment options (listener ports, ASiC download) to `config.ini`.
6. Generates the self-signed HTTPS certificate if HTTPS is enabled (an existing certificate and key are reused). The certificate is stored in `certs`, the private key in `keys` (not accessible from the web interface).
7. Creates the systemd template unit `x-road_rest_client_example@.service` and enables one instance per enabled listener (`@http`, `@https`); the unit of previous versions (`x-road_rest_client_example.service`) is removed.

**Deployment options** are set at the top of the script before running it:

| Variable         | Default   | Meaning                                                                                                                  |
|:-----------------|:---------:|:-------------------------------------------------------------------------------------------------------------------------|
| `HTTP_PORT`      | `"5000"`  | Plain HTTP port for browsers. Comment out the line to disable the HTTP listener.                                         |
| `HTTPS_PORT`     | `"5001"`  | HTTPS port for browsers (self-signed certificate). Comment out the line to disable the HTTPS listener.                   |
| `ASIC_DOWNLOAD`  | `"false"` | `"true"` enables the download of signed messages (ASiC); use only if message logging is enabled on the Security Server. |
| `PYTHON_VERSION` | `"3.12"`  | Python version of the virtual environment.                                                                               |

At least one of `HTTP_PORT` and `HTTPS_PORT` must stay enabled. The values are written to `config.ini` (`[web] http_port`, `[web] https_port`, `[xroad] asic_download`); a disabled port is commented out there.

**To install the web client using the script, follow these steps:**

1. Download the script:
```bash
wget https://raw.githubusercontent.com/e-governance-academy/X-Road_REST_client_example/refs/heads/master/x-road_rest_client_example_deploy.sh
```

2. Make the file executable:
```bash
chmod +x x-road_rest_client_example_deploy.sh
```

3. (Optional) Edit the deployment options at the top of the script:
```bash
nano x-road_rest_client_example_deploy.sh
```

4. Run the script:
```bash
./x-road_rest_client_example_deploy.sh
```

5. Navigate to the client directory:
```bash
cd X-Road_REST_client_example
```

6. Configure the web client according to the [configuration guide](./configuration.md).

7. Start the enabled listeners (the script prints the exact command), for example:
```bash
sudo systemctl start x-road_rest_client_example@http x-road_rest_client_example@https
```

Administration of the web client is carried out according to the [web client administration guide](/README.md#client-administration).

##

Materials created with support from the EU Technical Assistance Project "Bangladesh e-governance (BGD)".
