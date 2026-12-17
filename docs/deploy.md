# Deploying to AWS

Nothing here runs by itself. Each step creates or changes something in an AWS account, so get the account owner's yes before each one.

| Step | Creates | Cost |
|---|---|---|
| 1. Try Bedrock and Transcribe from a laptop | Nothing. Uses the services directly | Pay per use |
| 2. Upload `build/alerts.zip` (`make lambda`) | One file in an S3 bucket | Close to zero |
| 3. Deploy `family/infra/template.yaml` in ap-south-1 | DynamoDB table, Lambda, Step Functions, one t4g.small server, one IP address | The server and its address bill by the hour. The rest bills per use |
| 4. Copy the code to the server and start `compose.yaml` | Nothing new | None |
| 5. Verify an SES address | Email sending, sandboxed | Close to zero |

Check current prices in the AWS Pricing Calculator before step 3, and set a budget alarm.

## Settings on the server

```sh
SITE=your.domain
EARS_ENGINE=transcribe
BRAIN_ENGINE=bedrock
STORE=dynamodb
TABLE_NAME=...            # stack output
WORKFLOW=stepfunctions
STATE_MACHINE_ARN=...     # stack output
```

The server uses its instance role, so no AWS keys are stored on it. Run one API process: call limits and practice sessions are kept in memory.

## Telegram

Create a bot with BotFather and set the token, name and a random webhook secret. Then register `https://your.domain/api/telegram` with Telegram's `setWebhook`, passing the same secret as `secret_token`.

## Take it down

Delete the stack. The table and its data go with it.
