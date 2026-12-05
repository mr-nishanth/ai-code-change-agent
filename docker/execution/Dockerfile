# Execution image for the "python" toolchain profile: the Deep Agent sandbox and the independent
# validation workspace both run it.
#
# Built once by an operator (network at BUILD time only). At RUN time the application starts it
# with --network none, a read-only root filesystem, all capabilities dropped, no-new-privileges,
# Docker's default seccomp profile, resource limits and a non-root --user. It contains no
# credentials. Repositories whose dependencies are not in this image are reported as BLOCKED
# (dependency preparation needs network) instead of enabling network access.
# Build: make image-build  (docker build -t ai-code-change-agent/execution-python:0.3.0 docker/execution)
# 0.3.0 adds the platform pytest result launcher (/opt/acca, root-owned, read-only); validation
# fails closed (BLOCKED, execution_image_outdated) on an older image.
# The base image is pinned by digest; Python packages are pinned with hashes (--require-hashes).
FROM python:3.12-slim@sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
# Optional corporate CA for TLS-inspecting networks (BuildKit secret, never a layer):
#   ACCA_CORPORATE_CA_FILE=/path/to/ca.pem make image-build
# The secret exists only while this RUN executes. The CA is appended to a temporary copy of the
# system bundle that lives in /tmp and is deleted in the same step; it is not COPYed, not set as
# ENV/ARG, and update-ca-certificates is not run, so no layer and no run-time trust store holds it.
# Without the secret (ordinary networks) the step is identical. Verification is never disabled and
# the hash-locked requirements still reject any altered wheel.
RUN --mount=type=secret,id=corporate_ca,required=false \
    set -eu; \
    ca=/run/secrets/corporate_ca; bundle=; \
    if [ -s "$ca" ]; then \
        bundle=$(mktemp); trap 'rm -f "$bundle"' EXIT; \
        cat /etc/ssl/certs/ca-certificates.crt "$ca" > "$bundle"; \
        export SSL_CERT_FILE="$bundle" PIP_CERT="$bundle" REQUESTS_CA_BUNDLE="$bundle"; \
    fi; \
    pip install --require-hashes --no-deps -r /tmp/requirements.txt; \
    rm -f /tmp/requirements.txt; \
    pip check

# Platform test result capture (docs/architecture/LLD.md): validation runs pytest test commands
# through this launcher. Copied, never mounted: root-owned and read-only, so the non-root
# sandbox user cannot change it; the root filesystem is read-only at run time anyway.
RUN install -d -o 0 -g 0 -m 0755 /opt/acca
COPY --chown=0:0 --chmod=0444 acca_pytest_launcher.py /opt/acca/acca_pytest_launcher.py

# python3 (file reads by the Deep Agents sandbox tools), /bin/sh, coreutils timeout, grep and
# find come from the base image. Nothing here needs root at run time.
WORKDIR /workspace
LABEL ai-code-change-agent.test-result-protocol="v3" \
      org.opencontainers.image.title="ai-code-change-agent-execution-python" \
      org.opencontainers.image.description="Network-less execution sandbox (python toolchain: pytest, ruff, mypy; fastapi, uvicorn, pydantic, httpx)"
