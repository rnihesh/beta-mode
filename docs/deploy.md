# Deploying to AWS

Everything lives in one CloudFormation stack in ap-south-1: `family/infra/template.yaml`.

| Piece | What it is |
|---|---|
| Server | One t4g.small (Graviton) running `compose.yaml` plus `compose.server.yaml`: API, web and Caddy for HTTPS. Caddy joins the server's `edge` network to front other apps on the box |
| Storage | DynamoDB table with TTL |
| Alerts | Step Functions workflow calling one Lambda function |
| Email | SES, only for sign-in codes and alerts to the signed-in email |
| Deploys | A role GitHub Actions on `main` can assume, allowed only to run commands on the server |

The server has no SSH port. Shell access is through Systems Manager:

```sh
aws ssm start-session --target <ServerId> --region ap-south-1
```

## How a change reaches the site

1. A push to `main` runs CI.
2. When CI passes, `deploy.yml` builds the api and web images for arm64 and pushes them to GitHub Packages, tagged with the commit.
3. It then asks the server, through Systems Manager, to pull those images and restart, and checks `/api/health`.

Repository variables: `DEPLOY_ROLE_ARN` (stack output) and `SERVER_ID` (stack output).

## Settings on the server

`/opt/beta/.env` (mode 600) holds the keys and:

```sh
SITE=your.domain
EARS_ENGINE=transcribe
STORE=dynamodb
TABLE_NAME=...            # stack output
WORKFLOW=stepfunctions
STATE_MACHINE_ARN=...     # stack output
EMAIL_FROM=no-reply@your.domain
```

The server uses its instance role, so no AWS keys are stored on it.

## Telegram

Register `https://your.domain/api/telegram` with Telegram's `setWebhook`, passing `TELEGRAM_WEBHOOK_SECRET` as `secret_token`.

## Take it down

Delete the stack, then the DNS record. The table and its data go with the stack.
