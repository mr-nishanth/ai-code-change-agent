#!/bin/sh
# Runs as root before every start of acca-worker.service: writes the worker secret to a root-only
# env file and loads the approved images. Secret values are never printed.
# Environment (from /etc/acca/worker.env): WORKER_SECRET_ID, WORKER_SECRET_REGION,
# WORKSPACE_IMAGE, BROWSER_ENABLED, BROWSER_IMAGE.
set -eu
umask 077
run_dir=${ACCA_RUN_DIR:-/run/acca}
mkdir -p "$run_dir"
chmod 0700 "$run_dir"

secret=$(aws secretsmanager get-secret-value --region "$WORKER_SECRET_REGION" \
  --secret-id "$WORKER_SECRET_ID" --query SecretString --output text)
# printf is a shell builtin, so the value never appears in a process list.
printf '%s' "$secret" | python3 -c '
import json, sys

# ANTHROPIC_API_KEY: only for a development instance (the local Floci one); AWS uses Bedrock.
ALLOWED = ("APP_GITHUB_TOKEN", "JIRA_API_TOKEN", "APPROVAL_SIGNING_KEY", "ANTHROPIC_API_KEY")
try:
    items = json.load(sys.stdin).items()
except (ValueError, AttributeError):
    sys.exit("acca-prepare: the worker secret is not a JSON object")
for key, value in items:
    if key not in ALLOWED or not isinstance(value, str) or "\n" in value or "\r" in value:
        sys.exit("acca-prepare: the worker secret may only hold one-line " + ", ".join(ALLOWED))
    for char in ("\\", "\"", "`", "$"):  # systemd EnvironmentFile quoting, backslash first
        value = value.replace(char, "\\" + char)
    print(key + "=\"" + value + "\"")
' >"$run_dir/secrets.env.new"
mv "$run_dir/secrets.env.new" "$run_dir/secrets.env"

# The sandbox never pulls (--pull never), so the images are loaded here, by digest. For private
# packages run once on the instance: sudo docker login ghcr.io
load_image() {
  docker image inspect "$1" >/dev/null 2>&1 || docker pull --quiet "$1"
}
load_image "$WORKSPACE_IMAGE"
if [ "${BROWSER_ENABLED:-false}" = true ]; then
  load_image "$BROWSER_IMAGE"
fi
