# Deploy ACCA

One Terraform stack, [`infra/terraform/aws`](../../infra/terraform/aws), creates everything: three
DynamoDB tables, the job queue and its dead-letter queue (with an alarm), the S3 bucket, the webhook
API Gateway and Lambda, two empty Secrets Manager secrets, log groups, and one EC2 worker (Ubuntu
24.04, its own Docker daemon, no inbound ports, access through SSM Session Manager).

Test it locally first (part 1), then deploy to AWS (parts 2 to 6).

## 1. Test the whole stack locally on Floci

```bash
make aws-local-test      # about 10 minutes; needs Docker, Terraform and internet access
make floci-up            # afterwards: Floci back to its normal configuration
```

It applies the same stack to Floci, with the worker on a Floci EC2 instance that runs the same
install script as AWS, then checks: the instance boots and the install succeeds; Docker works inside
it; the worker service is active; a signed webhook goes through API Gateway, Lambda and DynamoDB and
the worker takes the job from SQS; the worker log reaches CloudWatch; the sandbox acceptance tests
pass on the instance. Then it destroys everything. Secrets are dummy values; no model, GitHub or Jira
is called (the job fails on purpose at `jira.invalid`).

Know before you run it:

- The Floci EC2 instance is a **privileged container** on your Docker host. A privileged guest can
  load kernel modules into the Docker VM, so only run code you trust in it. The host's Docker socket
  is not mounted into it.
- It **restarts Floci** (data is kept) with the local instance image
  ([`infra/floci/ec2`](../../infra/floci/ec2)). Do not run it while Floci tests are running.
- The instance image is arm64 (Apple Silicon). On an x86 host change `architecture` in
  `infra/floci/ec2/image-catalog.yaml`, and `instance_type` in `floci.tfvars`.
- Its Terraform state is separate (`dist/aws-local/`), every endpoint is `127.0.0.1:4566`, and the
  credentials are `test`/`test`. It cannot reach your AWS account.

Floci does **not** show: IAM enforcement, Bedrock, SSM Session Manager, security groups, the
instance metadata hop limit, volume encryption, the alarm firing, or the approved linux/amd64 images.

### A real run on the local instance (optional; calls Jira, GitHub and a paid model)

1. Put your values in a file outside the repository, for example `~/acca-local.tfvars`:

   ```hcl
   jira_project_keys         = ["KAN"]
   jira_base_url             = "https://your-site.atlassian.net"
   jira_email                = "you@example.com"
   git_commit_identity_name  = "Your Name"
   git_commit_identity_email = "you@example.com"
   llm_model                 = "claude-haiku-4-5"
   worker_environment = {
     APP_ENV              = "development"
     APP_AWS_ENDPOINT_URL = "http://acca-floci:4566"
     AWS_ENDPOINT_URL     = "http://acca-floci:4566"
     WORKSPACE_IMAGE      = "ai-code-change-agent/execution-python:0.3.0"
     LLM_PROVIDER         = "anthropic"
   }
   ```

2. `make aws-local-test` once (it builds the instance image), then
   `uv run python scripts/aws_local_test.py --apply-only --var-file ~/acca-local.tfvars`.
3. Set the two secrets as in part 4, adding `--endpoint-url http://127.0.0.1:4566` and the
   credentials `test`/`test`; the names are `acca-tftest/worker` and
   `acca-tftest/jira-webhook-secret`. Add `ANTHROPIC_API_KEY` to the worker secret.
4. Find the instance and build the sandbox image on it:
   `docker exec "$(docker ps -qf name=floci-aws-ec2-i-)" docker build -t ai-code-change-agent/execution-python:0.3.0 /opt/acca/app/docker/execution`
5. Add a repository mapping with
   `DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME=acca-tftest-repository-mappings uv run ai-code-change mappings add ...`,
   then send one real issue to the `webhook_api_id` that step 2 printed:
   `JIRA_WEBHOOK_SECRET=<the value you set> uv run python scripts/send_test_webhook.py --url 'http://127.0.0.1:4566/execute-api/<webhook_api_id>/$default/webhooks/jira' --project KAN --issue-key KAN-1 --issue-id <numeric issue id>`
6. Watch `docker exec <instance> tail -f /var/log/acca/worker.log`. Clean up with `make aws-local-test`.

## 2. What you need for AWS

- An AWS account and region, and credentials for Terraform (SSO, not access keys in files).
- An existing VPC and subnet with outbound internet access (NAT gateway, or a public subnet with
  `associate_public_ip_address = true`).
- Bedrock model access, the model or inference profile id, and its ARNs.
- Jira site URL, account email, API token and project keys; a GitHub token
  ([SETUP-GITHUB-PAT.md](../SETUP-GITHUB-PAT.md)); the commit author name and email.
- The instance must be able to pull the approved images named in `release/*.json` from GHCR. If the
  packages are private, run `sudo docker login ghcr.io` once on the instance.

## 3. Apply

1. `cp infra/terraform/aws/terraform.tfvars.example infra/terraform/aws/terraform.tfvars` and fill
   it in. It holds no secrets. Other worker settings go into `worker_environment`, for example your
   team's branch names, `GIT_BRANCH_FORMAT = "feature/{key}"`
   ([CONFIGURATION.md](../CONFIGURATION.md#branch-names)).
2. Build what is deployed, from the commit you want to run:

   ```bash
   make lambda-build
   git archive --format=tar.gz -o dist/acca-source.tar.gz HEAD
   ```

3. Apply:

   ```bash
   cd infra/terraform/aws
   terraform init
   terraform plan -out acca.tfplan
   terraform apply acca.tfplan
   ```

State is the local file `terraform.tfstate`: keep it safe (it holds no secret values), or configure
an [S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3) before the first apply.

## 4. Set the secrets

Write each value to a private file so it stays out of your shell history, then delete the file.

```bash
umask 077
openssl rand -hex 32 | tr -d '\n' > /tmp/webhook-secret
aws secretsmanager put-secret-value --secret-id acca/jira-webhook-secret --secret-string file:///tmp/webhook-secret

# edit /tmp/worker.json:
# {"APP_GITHUB_TOKEN": "...", "JIRA_API_TOKEN": "...", "APPROVAL_SIGNING_KEY": "<openssl rand -hex 32>"}
aws secretsmanager put-secret-value --secret-id acca/worker --secret-string file:///tmp/worker.json
```

Register the Jira webhook ([SETUP-JIRA-WEBHOOK.md](../SETUP-JIRA-WEBHOOK.md)) with the URL
`terraform output -raw webhook_url`, the content of `/tmp/webhook-secret`, and the events issue
created and comment created. Then `rm /tmp/webhook-secret /tmp/worker.json`.

The worker retries every 30 seconds until its secret is there. The Lambda reads the webhook secret
when it starts: after changing it later, run
`aws lambda update-function-configuration --function-name acca-webhook-ingress --description rotated`.

## 5. Check

```bash
aws ssm start-session --target "$(terraform output -raw worker_instance_id)"
# on the instance:
sudo tail -n 20 /var/log/acca-bootstrap.log      # ends with: acca-bootstrap: done
systemctl status acca-worker
sudo tail -f /var/log/acca/worker.log            # also in CloudWatch: /acca/acca/worker
```

- Add the repository mappings from your machine with operator credentials (the worker role can only
  read them): `APP_ENV=staging APP_AWS_REGION=<region> DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME=acca-repository-mappings uv run ai-code-change mappings add ...`
  with `APP_AWS_ENDPOINT_URL` empty.
- Create a Jira issue in a configured project and follow it in the worker log.
- In staging and production the final gate is a person. On the instance:

  ```bash
  sudo systemd-run --pipe --wait -p User=acca -p WorkingDirectory=/opt/acca/app \
    -p EnvironmentFile=/etc/acca/worker.env -p EnvironmentFile=/run/acca/secrets.env \
    /opt/acca/venv/bin/ai-code-change changes show <attempt>
  # then the same with: changes approve --gate FINAL --sha256 <hash> <attempt>
  ```

## 6. Update and destroy

**New code or settings:** rebuild (part 3, step 2) and apply again. A change to the code or to a
worker setting replaces the instance; jobs it held are redelivered. A newer Ubuntu AMI alone does
not.

**Destroy:** this deletes all data.

```bash
terraform apply -var deletion_protection=false
terraform destroy -var deletion_protection=false
```
