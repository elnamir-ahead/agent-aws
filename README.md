# Knowledge Agent (Amazon Q)

A **Bedrock Agent** with a knowledge base, designed to connect to **Amazon Q** (Slack, Teams, etc.).
Works for any domain—seed the DynamoDB table with your data (HR, product docs, FAQs, etc.).
Users chat in Amazon Q; the agent searches the knowledge base and cites sources.

## Architecture

- **Bedrock Agent** – General-purpose assistant with tools: search_records, get_record, get_document
- **AgentActionsFunction** – Lambda invoked by the agent for tool execution
- **KnowledgeTable** – DynamoDB table (id, type, title, content, updated_at). Seed with your data.

Connect the agent to **Amazon Q Developer** (Slack, Teams, etc.) in the Bedrock console.

## Prereqs

- AWS CLI configured
- AWS SAM CLI
- Python 3.9+
- Bedrock model access in your region

## Deploy

```bash
cd knowledge-agent

sam build
sam deploy --no-confirm-changeset
```

After deploy, SAM outputs:
- `KnowledgeTableName` – Seed with your data
- `AgentId` – Use when connecting to Amazon Q
- `AgentAliasId`

## Connect to Amazon Q

1. Open [Bedrock console](https://console.aws.amazon.com/bedrock) → Agents → your agent
2. Connect to Amazon Q Developer (Slack, Teams, etc.) using the agent alias ARN
3. Users can then ask questions via `@Amazon Q` in their chat channel

## Seed knowledge data

```bash
python scripts/seed_knowledge.py --table <KnowledgeTableName> --region <your-region>
```

Records use: `id`, `type`, `title`, `content`, `updated_at`. Add any domain data.

## Optional: Bedrock API key

If IAM model access is not yet enabled:

```bash
aws secretsmanager create-secret \
  --name knowledge-agent-bedrock-api-key \
  --secret-string "bedrock-api-key-YOUR_KEY" \
  --region us-east-1

ARN=$(aws secretsmanager describe-secret --secret-id knowledge-agent-bedrock-api-key --region us-east-1 --query ARN --output text)
# Note: This template uses IAM for the agent; API key is for Converse/other use cases if needed
```

For production, enable [Bedrock model access](https://us-east-1.console.aws.amazon.com/bedrock/home?region=us-east-1#/modelaccess).

## Git

Project name: **knowledge-agent**. Stack and S3 prefix in `samconfig.toml`.

**Push to remote:**
```bash
git push origin main
```

**Add as new repo (rename folder first):**
```bash
mv <current-folder-name> knowledge-agent
cd knowledge-agent
git remote set-url origin <your-repo-url>
git push -u origin main
```

## Enterprise Improvements

See [docs/ENTERPRISE_ARCHITECTURE.md](docs/ENTERPRISE_ARCHITECTURE.md) for:
- Deployment stages (dev/staging/prod)
- DynamoDB encryption & point-in-time recovery
- Lambda timeout, memory, X-Ray tracing
- Structured logging
- Model access troubleshooting (ARN not found)

Deploy with a stage:
```bash
sam deploy --no-confirm-changeset --parameter-overrides Stage=dev
```

## Notes

- **Generic knowledge base**: Seed the table with any domain. The agent searches and cites sources.
- Security is demo-grade (no auth). Do not use as-is for production.
