#!/bin/bash
set -e

GREEN="\033[32m"
RESET="\033[0m"

KEY_FILE_NAME="key.pem"
CERT_FILE_NAME="cert.pem"
CERTS_DIR="./certs"
KEYS_DIR="./keys"   # private keys are kept outside the certificate directory offered for download

KEY_FILE="$KEYS_DIR/$KEY_FILE_NAME"        # PKCS#8
CERT_FILE="$CERTS_DIR/$CERT_FILE_NAME"
SUBJ="/C=BD/ST=Dhaka/L=Dhaka/O=X-Road/OU=Dev/CN=localhost"

# Create the directories
mkdir -p "$CERTS_DIR"
mkdir -p "$KEYS_DIR"
chmod 700 "$KEYS_DIR"

# Generate an ECDSA P-256 private key in PKCS#8 format (default)
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 -out "$KEY_FILE"
# ECDSA P-384 (alternative)
# openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:secp384r1 -out "$KEY_FILE"
# RSA 4096 (alternative)
# openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out "$KEY_FILE"

chmod 600 "$KEY_FILE"

# Generate a self-signed certificate
openssl req -new -x509 -key "$KEY_FILE" -out "$CERT_FILE" -days 365 -subj "$SUBJ"

# Message
echo -e "${GREEN}Certificate ${CERT_FILE_NAME} has been generated in the ${CERTS_DIR} directory and key ${KEY_FILE_NAME} in the ${KEYS_DIR} directory. You can now add the X-Road Security Server certificate and start the Docker container build. The file name should be passed via the XROAD_XROAD_CERT_FILE environment variable.${RESET}"