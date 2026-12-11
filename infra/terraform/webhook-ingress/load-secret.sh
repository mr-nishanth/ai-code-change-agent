#!/bin/sh
# Lambda wrapper script (AWS_LAMBDA_EXEC_WRAPPER=/opt/load-secret): reads the webhook secret from
# Secrets Manager into JIRA_WEBHOOK_SECRET, then starts the runtime. boto3 is in the function ZIP.
# APP_AWS_ENDPOINT_URL is set only by the local Floci test; unset, boto3 calls real AWS.
set -eu
JIRA_WEBHOOK_SECRET=$(PYTHONPATH="/var/task${PYTHONPATH:+:$PYTHONPATH}" python3 -c '
import os, boto3
client = boto3.client("secretsmanager", endpoint_url=os.environ.get("APP_AWS_ENDPOINT_URL"))
print(client.get_secret_value(SecretId=os.environ["JIRA_WEBHOOK_SECRET_ARN"])["SecretString"], end="")
')
export JIRA_WEBHOOK_SECRET
exec "$@"
