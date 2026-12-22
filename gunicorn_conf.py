# Gunicorn configuration of the web client.
#
# One Gunicorn process serves one listener, selected by the WEB_LISTENER environment variable:
#   WEB_LISTENER=http  - plain HTTP on [web] http_port  (default 5000)
#   WEB_LISTENER=https - HTTPS on [web] https_port      (default 5001) with [web] tls_cert_file (in [xroad] cert_path)
#                        and tls_key_file (in [xroad] key_path)
# The systemd template unit x-road_rest_client_example@.service starts one process per listener:
#   x-road_rest_client_example@http and x-road_rest_client_example@https
import os
import sys

import utils

_conf = utils.Config('config.ini')
_listener = os.getenv('WEB_LISTENER', 'http').strip().lower()

workers = int(os.getenv('WEB_WORKERS', '3'))

if _listener == 'http':
    if not _conf.web_http_port:
        sys.exit("HTTP listener is disabled: [web] http_port is not set in config.ini")
    bind = [f"{_conf.web_address}:{_conf.web_http_port}"]
elif _listener == 'https':
    if not _conf.web_https_port:
        sys.exit("HTTPS listener is disabled: [web] https_port is not set in config.ini")
    # The private key is kept in [xroad] key_path, outside the downloadable certificate directory;
    # a key left in cert_path by an earlier version is moved there
    utils.create_private_dir_if_not_exist(_conf.key_path)
    utils.move_legacy_private_key(_conf.web_tls_key_file, _conf.cert_path, _conf.key_path)
    certfile = os.path.join(_conf.cert_path, _conf.web_tls_cert_file)
    keyfile = os.path.join(_conf.key_path, _conf.web_tls_key_file)
    if not os.path.exists(certfile) or not os.path.exists(keyfile):
        sys.exit(f"HTTPS certificate {certfile} or key {keyfile} not found. Generate them with: "
                 f"bash ./generate_web_tls_cert.sh {_conf.cert_path} {_conf.web_tls_cert_file} "
                 f"{_conf.web_tls_key_file} {_conf.key_path}")
    bind = [f"{_conf.web_address}:{_conf.web_https_port}"]
else:
    sys.exit(f"Unknown WEB_LISTENER '{_listener}', expected 'http' or 'https'")
