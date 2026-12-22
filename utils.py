import configparser
import uuid
import re
from urllib.parse import quote, urlsplit
import requests
# from requests import Response

from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
import datetime
import os
import logging
import sys
import json
import fcntl

logger = logging.getLogger(__name__)


class CustomResponse:
    def __init__(self, status_code: int, body: dict):
        self.status_code = status_code
        self.body = body

    def __repr__(self):
        return f"Response(status_code={self.status_code}, body={self.body})"


class Config:
    def __init__(self, filename):
        # Check if the environment variable USE_ENV_CONFIG is set to true
        use_env_config = os.getenv("USE_ENV_CONFIG", "false").lower() == "true"

        if not use_env_config:
            # If USE_ENV_CONFIG is not set to true, read the config file
            self.parser = configparser.ConfigParser(interpolation=None)
            self.parser.read(filename)
        else:
            # If USE_ENV_CONFIG is true, ignore config file
            self.parser = None

        # Function to get value from environment variable or config file
        def get_config_value(section, option, default=None, required=False):
            env_var = f"{section.upper()}_{option.upper()}"
            if use_env_config:
                # If using environment variables, read only from them
                value = os.getenv(env_var, default)
            else:
                # If USE_ENV_CONFIG is empty, use only config file
                value = self.parser.get(section, option, fallback=default)

            # Check if parameter is required
            if required and not value:
                err_str = f"Error: Environment variable '{section.upper()}_{option.upper()}' is required. Please provide a value."
                logger.critical(err_str)
                raise ValueError(err_str)

            return value

        # Reading configuration
        # X-Road section
        self.xroad_protocol = get_config_value('xroad', 'protocol', required=True)
        self.xroad_host = get_config_value('xroad', 'host', required=True)
        self.cert_path = get_config_value('xroad', 'cert_path', 'certs')
        # Private keys are kept in a separate directory that is not accessible from the web interface
        self.key_path = get_config_value('xroad', 'key_path', 'keys')
        self.asic_path = get_config_value('xroad', 'asic_path', 'asic')
        self.cert_file = get_config_value('xroad', 'cert_file', 'cert.pem')
        self.key_file = get_config_value('xroad', 'key_file', 'key.pem')
        self.xroad_cert_file = get_config_value('xroad', 'xroad_cert_file' , 'xroad.pem')
        # Download of signed message archives (ASiC) from the Security Server; disabled unless explicitly set to true
        self.asic_download_enabled = str(get_config_value('xroad', 'asic_download', 'false')).strip().lower() == 'true'
        # Client subsystem identifiers
        self.client_instance = get_config_value('client', 'instance', required=True)
        self.client_org_type = get_config_value('client', 'memberClass', required=True)
        self.client_org_code = get_config_value('client', 'memberCode', required=True)
        self.client_org_sub = get_config_value('client', 'subsystemCode', required=True)
        # Service identifiers
        self.service_instance = get_config_value('service', 'instance', required=True)
        self.service_org_type = get_config_value('service', 'memberClass', required=True)
        self.service_org_code = get_config_value('service', 'memberCode', required=True)
        self.service_org_sub = get_config_value('service', 'subsystemCode', required=True)
        self.service_org_name = get_config_value('service', 'serviceCode', required=True)
        self.service_org_version = get_config_value('service', 'serviceVersion')
        # Logging parameters
        self.log_filename = get_config_value('logging', 'filename')
        self.log_filemode = get_config_value('logging', 'filemode', 'a')
        self.log_format = get_config_value('logging', 'format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        self.log_dateformat = get_config_value('logging', 'dateformat', '%Y-%m-%d %H:%M:%S')
        self.log_level = get_config_value('logging', 'level', 'INFO', required=True)
        # OpenTelemetry parameters
        self.telemetry_enabled = get_config_value('open-telemetry', 'enabled', 'false')
        self.telemetry_own_service_name = get_config_value('open-telemetry', 'own-service-name', 'x-road_rest_client_example')
        self.telemetry_endpoint = get_config_value('open-telemetry', 'endpoint', '')
        self.telemetry_sample_ratio = get_config_value('open-telemetry', 'sample_ratio', '0.0')
        # Web (browser-facing) listeners; a listener is disabled when its port is not set (commented out)
        self.web_address = get_config_value('web', 'address', '0.0.0.0')
        self.web_http_port = get_config_value('web', 'http_port')
        self.web_https_port = get_config_value('web', 'https_port')
        self.web_tls_cert_file = get_config_value('web', 'tls_cert_file', 'web_cert.pem')
        self.web_tls_key_file = get_config_value('web', 'tls_key_file', 'web_key.pem')
        # Serve Bootstrap, jQuery, Popper and Font Awesome from the installed Flask-Bootstrap4 package instead of
        # public CDNs, so the web client works in a closed network (default true)
        self.web_serve_local_assets = str(get_config_value('web', 'serve_local_assets', 'true')).strip().lower() == 'true'


    def get(self, section, option):
        return self.parser.get(section, option)


def configure_logging(config_instance):
    log_filename = config_instance.log_filename
    log_filemode = config_instance.log_filemode
    log_format = config_instance.log_format
    log_datefmt = config_instance.log_dateformat
    log_level = config_instance.log_level

    # If log_filename is not provided, log to console
    if log_filename:
        # Logging to file
        logging.basicConfig(
            filename=log_filename,
            filemode=log_filemode,
            format=log_format,
            datefmt=log_datefmt,
            level=getattr(logging, log_level, logging.INFO)
        )
        logger.info("Logging configured")
    else:
        # Console logging for Docker
        logging.basicConfig(
            format=log_format,
            datefmt=log_datefmt,
            level=log_level,
            handlers=[logging.StreamHandler()]  # Output to stdout
        )



def write_private_key(key_full_path: str, private_key):
    # Write a private key readable only by the owner (mode 0600)
    fd = os.open(key_full_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ))
    os.chmod(key_full_path, 0o600)


def generate_key_cert_rsa(key: str, crt: str, path: str, key_path: str):
    # RSA key and certificate generation (certificate in path, private key in key_path)
    logger.info("Generating RSA key and certificate")
    logger.debug(f"Key filename: {key}, certificate filename: {crt}, directory: {path}, key directory: {key_path}")
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    # Create x509 object for certificate
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "BD"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Dhaka"),
        x509.NameAttribute(NameOID.LOCALITY_NAME, "Dhaka"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "The Best Company"),
        x509.NameAttribute(NameOID.COMMON_NAME, "test.com"),
    ])

    # Create self-signed certificate
    cert = x509.CertificateBuilder().subject_name(
        subject
    ).issuer_name(
        issuer
    ).public_key(
        private_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        datetime.datetime.utcnow()
    ).not_valid_after(
        # Certificate is valid for 1 year
        datetime.datetime.utcnow() + datetime.timedelta(days=365)
    ).add_extension(
        x509.SubjectAlternativeName([x509.DNSName("test.com")]),
        critical=False,
    ).sign(private_key, hashes.SHA256())

    # Save private key to file
    key_full_path = os.path.join(key_path, key)
    try:
        write_private_key(key_full_path, private_key)
        logger.info(f"Key saved at {key_full_path}")

        # Save certificate to file
        crt_full_path = os.path.join(path, crt)

        with open(crt_full_path, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))
        logger.info(f"Certificate saved at {crt_full_path}")
    except IOError as e:
        logger.error(f"Error saving key or certificate: {e}")
        raise


def generate_key_cert(key: str, crt: str, path: str, key_path: str):
    # Private key and certificate generation (certificate in path, private key in key_path)
    logger.info("Generating ECDSA key and certificate")
    logger.debug(f"Key filename: {key}, certificate filename: {crt}, directory: {path}, key directory: {key_path}")

    # Generate ECDSA private key
    private_key = ec.generate_private_key(ec.SECP256R1())

    # Create x509 object for certificate
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "BD"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Dhaka"),
        x509.NameAttribute(NameOID.LOCALITY_NAME, "Dhaka"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "The Best Company"),
        x509.NameAttribute(NameOID.COMMON_NAME, "test.com"),
    ])

    # Create self-signed certificate
    cert = x509.CertificateBuilder().subject_name(
        subject
    ).issuer_name(
        issuer
    ).public_key(
        private_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        datetime.datetime.utcnow()
    ).not_valid_after(
        # Certificate is valid for 1 year
        datetime.datetime.utcnow() + datetime.timedelta(days=365)
    ).add_extension(
        x509.SubjectAlternativeName([x509.DNSName("test.com")]),
        critical=False,
    ).sign(private_key, hashes.SHA256())

    # Save private key to file
    key_full_path = os.path.join(key_path, key)
    try:
        write_private_key(key_full_path, private_key)
        logger.info(f"Key saved at {key_full_path}")

        # Save certificate to file
        crt_full_path = os.path.join(path, crt)
        with open(crt_full_path, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))
        logger.info(f"Certificate saved at {crt_full_path}")
    except IOError as e:
        logger.error(f"Error saving key or certificate: {e}")
        raise


def create_private_dir_if_not_exist(dir_path: str):
    # Directory for private keys: accessible only by the owner (mode 0700)
    os.makedirs(dir_path, mode=0o700, exist_ok=True)
    os.chmod(dir_path, 0o700)


def move_legacy_private_key(key: str, cert_dir: str, key_dir: str):
    # Earlier versions kept private keys in the certificate directory, which is listed for download in the web
    # interface. Move such a key to the private key directory (only if it is not there yet), so the existing
    # certificate stays valid and no new key has to be registered on the X-Road Security Server.
    legacy_path = os.path.join(cert_dir, key)
    key_full_path = os.path.join(key_dir, key)
    if not os.path.exists(key_full_path) and os.path.isfile(legacy_path):
        try:
            os.replace(legacy_path, key_full_path)
            os.chmod(key_full_path, 0o600)
            logger.warning(f"Private key {legacy_path} moved to {key_full_path} (outside the downloadable directory)")
        except FileNotFoundError:
            pass  # already moved by another process


def is_private_key_file(file_path: str) -> bool:
    # True if a file contains a PEM private key (such files are never listed or offered for download)
    try:
        with open(file_path, "rb") as f:
            return b"PRIVATE KEY" in f.read(65536)
    except OSError:
        return True  # unreadable files are not offered either


def ensure_key_cert(key: str, crt: str, path: str, key_path: str):
    # Generate the X-Road client key (in key_path) and certificate (in path) only if they are missing.
    # Several Gunicorn workers/listeners may start at the same time, so generation is serialized with a file lock
    # (otherwise two processes could write a key and a certificate that do not belong together).
    create_private_dir_if_not_exist(key_path)
    key_full_path = os.path.join(key_path, key)
    crt_full_path = os.path.join(path, crt)
    lock_path = os.path.join(key_path, ".keygen.lock")
    with open(lock_path, "w") as lock_file:
        fcntl.flock(lock_file, fcntl.LOCK_EX)
        try:
            move_legacy_private_key(key, path, key_path)
            if not os.path.exists(key_full_path) or not os.path.exists(crt_full_path):
                logger.info(f"Key {key_full_path} or certificate {crt_full_path} not found")
                generate_key_cert(key, crt, path, key_path)
        finally:
            fcntl.flock(lock_file, fcntl.LOCK_UN)


def get_xroad_headers_from_config(config_instance) -> dict:
    # Build X-Road headers for requests
    logger.debug("Constructing X-Road headers")
    xroad_client_header_name = "X-Road-Client"
    xroad_query_id_header_name = "X-Road-Id"
    xroad_query_user_id_header_name = "X-Road-UserId"
    xroad_query_issue_header_name = "X-Road-Issue"

    xroad_client_header_value = (
        f"{config_instance.client_instance}/"
        f"{config_instance.client_org_type}/"
        f"{config_instance.client_org_code}/"
        f"{config_instance.client_org_sub}"
    )

    xroad_query_id_header_value = f"{config_instance.client_instance}-" + str(uuid.uuid4())

    xroad_query_user_id_header_value = "Flask_client"  # Any value can be set. During message exchange
    # this user id will be stored by security server within message log

    # xroad_query_issue_header_value = "example0"  # Identifies received application, issue or document that
    # was the cause of the service request. This field may be used by the client information system
    # to connect service requests (and responses) to working procedures.


    headers = {
        xroad_client_header_name: xroad_client_header_value,
        xroad_query_id_header_name: xroad_query_id_header_value,
        xroad_query_user_id_header_name: xroad_query_user_id_header_value,
        # xroad_query_issue_header_name: xroad_query_issue_header_value,
    }
    logger.debug(f"X-Road headers constructed: {headers}")
    return headers


def get_base_xroad_uri(config_instance) -> str:
    # Compose base URI for calling service via X-Road security server
    logger.debug("Composing base X-Road URL for the client")
    if config_instance.xroad_protocol == "https":
        uri = f"https://{config_instance.xroad_host}:8443"
    else:
        uri = f"http://{config_instance.xroad_host}:8080"
    logger.debug(f"Base X-Road service calling URI: {uri}")
    return uri

def get_rest_xroad_uri(config_instance) -> str:
    # Compose full URI for REST API request via security server
    logger.debug("Composing full REST URL for X-Road client")
    uri = get_base_xroad_uri(config_instance) + (
        f"/r1/{config_instance.service_instance}/"
        f"{config_instance.service_org_type}/"
        f"{config_instance.service_org_code}/"
        f"{config_instance.service_org_sub}/"
        f"{config_instance.service_org_name}"
    )
    logger.debug(f"REST X-Road service calling URI: {uri}")
    return uri


def get_client_tls_params(config_instance) -> dict:
    # TLS parameters for HTTPS connections to the Security Server (mutual authentication)
    if config_instance.xroad_protocol == "https":
        return {
            "cert": (os.path.join(config_instance.cert_path, config_instance.cert_file),
                     os.path.join(config_instance.key_path, config_instance.key_file)),
            "verify": os.path.join(config_instance.cert_path, config_instance.xroad_cert_file),
        }
    return {}


def send_via_security_server(method: str, url: str, headers: dict, config_instance, **kwargs) -> requests.Response:
    # Send a request through the Security Server (HTTP or HTTPS according to the configuration)
    # and, if ASiC download is enabled, remember the transaction so its signed archive can be downloaded later
    response = requests.request(method, url, headers=headers, **get_client_tls_params(config_instance), **kwargs)
    if config_instance.asic_download_enabled:
        # The Security Server returns the message id in the X-Road-Id response header; fall back to the sent value
        query_id = response.headers.get("X-Road-Id", headers.get("X-Road-Id"))
        path = urlsplit(url).path
        operation = f"{method} {path[path.find('/person'):] if '/person' in path else path}"
        record_transaction(config_instance, query_id, operation, response.status_code)
    return response


def get_person_from_service(parameter: str, value: str, config_instance) -> list:
    # Retrieve person information by parameter via X-Road service
    base_uri = get_rest_xroad_uri(config_instance) + "/person"
    headers = get_xroad_headers_from_config(config_instance)

    url = f"{base_uri}/{parameter}/{value}"
    encoded_url = quote(url, safe=':/')
    logger.info(f"Retrieving person information with parameter: {parameter} and value: {value}")
    try:
        response = send_via_security_server("GET", encoded_url, headers, config_instance)
    except Exception as e:
        logger.error(f"Error retrieving person information: {e}")
        raise ValueError(f"Error while sending HTTP GET: {e}")

    if response.status_code == 200:
        json_data = response.json()
        message_list = json_data.get('message', [])
        logger.info("Request for person information processed")
        logger.debug(f"Received person data: {message_list}")
        return message_list
    logger.error(f"Received HTTP code: {response.status_code}, error message: {response.text}")
    raise ValueError(f"Received HTTP code: {response.status_code}, error message: {response.text}")


def _to_custom_response(response: requests.Response, action: str) -> CustomResponse:
    # Convert the service response to CustomResponse; empty bodies (e.g. HTTP 204) and non-JSON bodies are handled
    if not response.content:
        logger.info(f"{action} complete, received empty response (HTTP {response.status_code}).")
        return CustomResponse(status_code=response.status_code, body={"message": "Nothing to display"})
    try:
        body = response.json()
    except ValueError:
        body = {"message": response.text}
    logger.info(f"{action} complete, received response (HTTP {response.status_code}): {body}")
    return CustomResponse(status_code=response.status_code, body=body)


def edit_person_in_service(data: dict, config_instance) -> CustomResponse:
    # Edit person information via X-Road service (the service finds the record by personId)
    url = get_rest_xroad_uri(config_instance) + "/person"
    headers = get_xroad_headers_from_config(config_instance)

    logger.debug(f"Editing person information: {data}")
    try:
        response = send_via_security_server("PUT", url, headers, config_instance, json=data)
    except requests.exceptions.RequestException as e:
        logger.error(f"Error editing person information: {e}")
        raise ValueError(f"Error while sending HTTP PUT: {e}")

    return _to_custom_response(response, "Edit")


def service_delete_person(person_id: str, config_instance) -> CustomResponse:
    # Delete person information via X-Road service
    base_url = get_rest_xroad_uri(config_instance) + "/person"
    headers = get_xroad_headers_from_config(config_instance)

    url = f"{base_url}/personId/{quote(person_id, safe='')}"

    logger.info(f"Deleting person with personId: {person_id}")
    try:
        response = send_via_security_server("DELETE", url, headers, config_instance)
    except Exception as e:
        json_body = {"Error while sending HTTP DELETE": f"{e}"}
        logger.error(f"Error deleting person: {e}")
        return CustomResponse(status_code=500, body=json_body)

    return _to_custom_response(response, "Delete")


def service_add_person(data: dict, config_instance) -> CustomResponse:
    # Add a new person via the X-Road service
    url = get_rest_xroad_uri(config_instance) + "/person"
    headers = get_xroad_headers_from_config(config_instance)

    logger.info(f"Adding new person: {data}")
    try:
        response = send_via_security_server("POST", url, headers, config_instance, json=data)
        if response.status_code >= 400:
            logger.error(f"An error occurred while adding the person, status code: {response.status_code}")
    except Exception as e:
        json_body = {"Error while sending HTTP POST": f"{e}"}
        logger.error(f"Error occurred while adding new person: {e}")
        return CustomResponse(status_code=500, body=json_body)

    return _to_custom_response(response, "Add")


def create_dir_if_not_exist(dir_path: str):
    # Create directory if it doesn't exist
    logger.info(f"Checking existence of directory: {dir_path}")
    if not os.path.exists(dir_path):
        # Create the directory if it's missing
        os.makedirs(dir_path)
        logger.info(f"Directory '{dir_path}' has been created.")
    else:
        logger.info(f"Directory '{dir_path}' already exists.")


# ---------------------------------------------------------------------------------------------------------------------
# Signed message archives (ASiC) - X-Road Security Server "asic" download service (X-Road manual UG-SIGDOC)
# The client remembers its own transactions (queryId = X-Road-Id) in a journal file; the archive of a transaction is
# requested from the Security Server only when the user presses "Download" on the "Signed Messages" page.
# ---------------------------------------------------------------------------------------------------------------------
TRANSACTION_JOURNAL = "transactions.jsonl"
QUERY_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,200}$")


def record_transaction(config_instance, query_id: str, operation: str, status_code: int):
    # Append one transaction to the journal (one JSON object per line); errors here must not break the request
    try:
        entry = {
            "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "queryId": query_id,
            "operation": operation,
            "status": status_code,
        }
        with open(os.path.join(config_instance.asic_path, TRANSACTION_JOURNAL), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        logger.debug(f"Transaction recorded: {entry}")
    except Exception as e:
        logger.error(f"Could not record transaction {query_id}: {e}")


def list_transactions(config_instance, limit: int = 200) -> list:
    # Return the most recent transactions (newest first), marking those whose archive was already downloaded
    journal = os.path.join(config_instance.asic_path, TRANSACTION_JOURNAL)
    if not os.path.exists(journal):
        return []
    entries = []
    with open(journal, encoding="utf-8") as f:
        for line in f:
            try:
                entries.append(json.loads(line))
            except ValueError:
                continue
    entries = entries[-limit:][::-1]
    for entry in entries:
        entry["downloaded"] = os.path.exists(get_asic_file_path(config_instance, entry.get("queryId", "")))
    return entries


def is_known_transaction(config_instance, query_id: str) -> bool:
    # Only transactions made by this client (present in the journal) may be downloaded
    journal = os.path.join(config_instance.asic_path, TRANSACTION_JOURNAL)
    if not QUERY_ID_PATTERN.fullmatch(query_id or "") or not os.path.exists(journal):
        return False
    with open(journal, encoding="utf-8") as f:
        for line in f:
            try:
                if json.loads(line).get("queryId") == query_id:
                    return True
            except ValueError:
                continue
    return False


def get_asic_file_name(query_id: str) -> str:
    return f"{query_id}.zip"


def get_asic_file_path(config_instance, query_id: str) -> str:
    return os.path.join(config_instance.asic_path, get_asic_file_name(query_id))


def download_asic_from_security_server(query_id: str, config_instance) -> str:
    # Download the signed documents (request and response, ASiC-E containers in a ZIP archive) of one transaction:
    # GET http(s)://SECURITYSERVER/asic?queryId=...&xRoadInstance=...&memberClass=...&memberCode=...&subsystemCode=...
    # The client subsystem identifier (not the service identifier) is used.
    file_path = get_asic_file_path(config_instance, query_id)
    if os.path.exists(file_path):
        logger.info(f"ASiC archive for {query_id} already downloaded: {file_path}")
        return file_path

    query_params = {
        "queryId": query_id,
        "xRoadInstance": config_instance.client_instance,
        "memberClass": config_instance.client_org_type,
        "memberCode": config_instance.client_org_code,
        "subsystemCode": config_instance.client_org_sub,
    }
    url = get_base_xroad_uri(config_instance) + "/asic"
    logger.info(f"Downloading ASiC archive from {url} with parameters {query_params}")
    try:
        response = requests.get(url, params=query_params, timeout=60, **get_client_tls_params(config_instance))
    except Exception as e:
        logger.error(f"Error downloading ASiC archive: {e}")
        raise ValueError(f"Error while requesting the signed message archive from the Security Server: {e}")

    if response.status_code != 200 or not response.content.startswith(b"PK"):
        # Not a ZIP archive: the Security Server returned an error (e.g. message logging disabled, record not found,
        # signatures not timestamped yet)
        logger.error(f"ASiC download failed, HTTP {response.status_code}: {response.text[:1000]}")
        raise ValueError(f"Security Server returned HTTP {response.status_code}: {response.text[:1000]}")

    with open(file_path, "wb") as f:
        f.write(response.content)
    logger.info(f"ASiC archive saved: {file_path}")
    return file_path
