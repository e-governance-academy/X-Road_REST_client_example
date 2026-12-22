# syntax=docker/dockerfile:1

# Comments are provided throughout this file to help you get started.
# If you need more help, visit the Dockerfile reference guide at
# https://docs.docker.com/go/dockerfile-reference/

# Want to help us make this template better? Share your feedback here: https://forms.gle/ybq9Krt8jtBL3iCk7

ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim as base

# Prevents Python from writing pyc files.
ENV PYTHONDONTWRITEBYTECODE=1

# Keeps Python from buffering stdout and stderr to avoid situations where
# the application crashes without emitting any logs due to buffering.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Create a non-privileged user that the app will run under.
# See https://docs.docker.com/go/dockerfile-user-best-practices/
ARG UID=10001
RUN adduser \
    --disabled-password \
    --gecos "" \
    --home "/nonexistent" \
    --shell "/sbin/nologin" \
    --no-create-home \
    --uid "${UID}" \
    appuser

# Create the certs directory and set correct permissions
RUN mkdir -p /app/certs && chown -R appuser:appuser /app/certs
# Private keys are kept outside the certificate directory offered for download in the web interface
RUN mkdir -p /app/keys && chown -R appuser:appuser /app/keys && chmod 700 /app/keys
RUN mkdir -p /app/asic && chown -R appuser:appuser /app/asic

# Download dependencies as a separate step to take advantage of Docker's caching.
# Leverage a cache mount to /root/.cache/pip to speed up subsequent builds.
# Leverage a bind mount to requirements.txt to avoid having to copy them into
# into this layer.
RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=bind,source=requirements.txt,target=requirements.txt \
    python -m pip install -r requirements.txt

# Copy the source code into the container.
COPY . .

# Fix ownership of certs, keys and asic after copying
RUN chown -R appuser:appuser /app/certs /app/keys /app/asic && chmod 700 /app/keys

# Switch to the non-privileged user to run the application.
USER appuser

# Expose the ports that the application listens on (5000 - HTTP, 5001 - HTTPS).
EXPOSE 5000 5001

# Listener defaults used with USE_ENV_CONFIG=true (with a mounted config.ini, its [web] section is used).
# WEB_LISTENER selects the listener of this container: http or https.
ENV WEB_LISTENER=http \
    WEB_HTTP_PORT=5000 \
    WEB_HTTPS_PORT=5001

# Run the application.
CMD ["gunicorn", "-c", "gunicorn_conf.py", "app:app"]