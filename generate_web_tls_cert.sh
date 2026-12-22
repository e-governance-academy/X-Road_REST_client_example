#!/bin/bash
# Generates a self-signed TLS certificate and private key for the HTTPS listener of the web client (browser access).
# This is NOT the certificate used for mutual TLS with the X-Road Security Server (cert.pem / key.pem).
#
# Usage: ./generate_web_tls_cert.sh [CERTS_DIR] [CERT_FILE_NAME] [KEY_FILE_NAME] [KEYS_DIR]
#        defaults: ./certs web_cert.pem web_key.pem ./keys
#        (must match [xroad] cert_path, [web] tls_cert_file, [web] tls_key_file and [xroad] key_path in config.ini)
#
# The private key is written to KEYS_DIR (mode 0700), outside CERTS_DIR, which is offered for download in the web
# interface. A key left in CERTS_DIR by an earlier version is moved to KEYS_DIR.
# Existing files are reused: delete both files to generate a new certificate.
# The certificate contains the host names and all IP addresses of this host in subjectAltName, so a browser can
# accept it (after confirming the self-signed certificate warning) via any of these addresses.
set -e

CERTS_DIR="${1:-./certs}"
KEYS_DIR="${4:-./keys}"
CERT_FILE="$CERTS_DIR/${2:-web_cert.pem}"
KEY_FILE="$KEYS_DIR/${3:-web_key.pem}"
DAYS=365

mkdir -p "$CERTS_DIR"
mkdir -p "$KEYS_DIR"
chmod 700 "$KEYS_DIR"

# Move a private key of an earlier version out of the downloadable certificate directory
LEGACY_KEY_FILE="$CERTS_DIR/${3:-web_key.pem}"
if [ ! -f "$KEY_FILE" ] && [ -f "$LEGACY_KEY_FILE" ]; then
    mv "$LEGACY_KEY_FILE" "$KEY_FILE"
    chmod 600 "$KEY_FILE"
    echo "Private key $LEGACY_KEY_FILE moved to $KEY_FILE."
fi

if [ -f "$CERT_FILE" ] && [ -f "$KEY_FILE" ]; then
    echo "HTTPS certificate $CERT_FILE and key $KEY_FILE already exist, reusing them."
    exit 0
fi
if [ -f "$CERT_FILE" ] || [ -f "$KEY_FILE" ]; then
    echo "ERROR: only one of $CERT_FILE and $KEY_FILE exists. Remove it and run this script again."
    exit 1
fi

# Collect host names and IP addresses for subjectAltName
HOST_SHORT="$(hostname -s 2>/dev/null || uname -n)"
HOST_FQDN="$(hostname -f 2>/dev/null || true)"
CN="${HOST_FQDN:-$HOST_SHORT}"
SAN="DNS:localhost"
for NAME in $HOST_SHORT $HOST_FQDN; do
    case ",$SAN," in *",DNS:$NAME,"*) ;; *) SAN="$SAN,DNS:$NAME" ;; esac
done
SAN="$SAN,IP:127.0.0.1"
for IP in $(hostname -I 2>/dev/null || true); do
    case ",$SAN," in *",IP:$IP,"*) ;; *) SAN="$SAN,IP:$IP" ;; esac
done

# Private key - ECDSA P-256 (default)
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 -out "$KEY_FILE"
# Private key - ECDSA P-384 (alternative)
# openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:secp384r1 -out "$KEY_FILE"
# Private key - RSA 4096 (alternative)
# openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out "$KEY_FILE"
chmod 600 "$KEY_FILE"

# Self-signed server certificate with subjectAltName
OPENSSL_CONF_FILE="$(mktemp)"
trap 'rm -f "$OPENSSL_CONF_FILE"' EXIT
cat > "$OPENSSL_CONF_FILE" <<EOC
[req]
distinguished_name = dn
x509_extensions = v3_web
prompt = no

[dn]
CN = $CN

[v3_web]
basicConstraints = critical,CA:FALSE
subjectAltName = $SAN
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
EOC
openssl req -new -x509 -key "$KEY_FILE" -out "$CERT_FILE" -days "$DAYS" -sha256 -config "$OPENSSL_CONF_FILE"

echo "HTTPS certificate $CERT_FILE and key $KEY_FILE generated (CN=$CN)."
echo "subjectAltName: $SAN"
