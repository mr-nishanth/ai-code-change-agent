# Browser image for S2138 (restricted browser access): Chromium driven by the Playwright runner.
#
# Built once by an operator (network at BUILD time only):
#   docker build -t ai-code-change-agent/browser:0.2.0 docker/browser
# At RUN time the application starts it on a Docker --internal network whose only peer is the policy
# proxy, as a non-root user, with a read-only root filesystem, all capabilities dropped,
# no-new-privileges, Playwright's seccomp profile and resource limits (see
# docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md). It contains no credentials and no application code:
# the runner is bind-mounted read-only at run time.
#
# The base image is the official Playwright Python image (browsers only), pinned by tag AND digest.
# The Playwright client is pinned with hashes (--require-hashes) and must equal the tag's version.
FROM mcr.microsoft.com/playwright/python:v1.64.1-noble@sha256:330d401ae23c905896a0c26c66c36fc971b621519e7b11b435a8328d7bf6e031

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
# --break-system-packages: Ubuntu 24.04 marks its Python as externally managed; this image holds
# nothing else, so installing into it is the point.
RUN pip install --require-hashes --no-deps --break-system-packages -r /tmp/requirements.txt \
 && rm -f /tmp/requirements.txt \
 && pip check \
 && python3 -c "import playwright, importlib.metadata as m; assert m.version('playwright') == '1.64.1'"

# iproute2: the session runs this image ONCE, as a short-lived helper sharing the browser container's
# network namespace with NET_ADMIN, to blackhole the Docker network gateway (Docker keeps it reachable
# from an --internal network). The browser container itself never has NET_ADMIN.
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends iproute2 \
 && rm -rf /var/lib/apt/lists/*

USER pwuser
LABEL org.opencontainers.image.title="ai-code-change-agent-browser" \
      org.opencontainers.image.description="Chromium + Playwright client for the restricted, disposable browser session"
