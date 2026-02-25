# Customer Service for Logistics — Rapid Prototype (AWS SAM)

A demo logistics customer-service chatbot built on **API Gateway WebSocket + Lambda + DynamoDB** and **Amazon Bedrock** tool-use.
It returns **(1) Structured Summary (2) Recommended Next Action (3) Sources w/ numbered citations**.
Clicking a citation in the UI requests the raw underlying record and renders it in a right-side **Source Viewer** panel.

## Architecture (high level)

- **API Gateway WebSocket API**
  - Route selection expression: `$request.body.action`
  - Routes:
    - `$connect` / `$disconnect` (handled by the same Lambda)
    - `message` → runs the agent and returns a `type=final` payload with `citations[]`
    - `source` → fetches a raw record and returns `type=source` payload

- **AWS Lambda (Python 3.12)**
  - `lambda/chat.py`: router for websocket events + source requests
  - `core/orchestrators/logistics_orchestrator.py`: Bedrock Converse tool-use loop + citations

- **DynamoDB**
  - Table `KnowledgeTable` stores spoofed logistics records (shipments, scans, exceptions, POD, policies)

- **Frontend**
  - `frontend/index.html` + `frontend/static/app.js`
  - Connects to the WebSocket URL output by SAM deploy
  - Renders citations as clickable chips → requests `action=source`

## Prereqs

- AWS CLI configured
- AWS SAM CLI
- Python 3.12
- Bedrock model access in your region (see `MODEL_ID` default in SAM parameters)

## Deploy

```bash
cd logistics-cs-agent-demo

sam build
sam deploy --guided
```

**Optional – if chat doesn't respond (IAM/model access issues):** Use a Bedrock API key.

**Option A – Store in Secrets Manager (recommended):**

```bash
# 1. Create the secret
aws secretsmanager create-secret \
  --name logistics-bedrock-api-key \
  --secret-string "bedrock-api-key-YOUR_KEY" \
  --region us-east-1

# 2. Get the ARN
ARN=$(aws secretsmanager describe-secret --secret-id logistics-bedrock-api-key --region us-east-1 --query ARN --output text)

# 3. Deploy with the secret ARN
sam deploy --parameter-overrides BedrockSecretArn="$ARN"
```

**Option B – Pass directly (simpler, less secure):**

```bash
sam deploy --parameter-overrides BedrockBearerToken="bedrock-api-key-YOUR_KEY"
```

> **Note:** Short-term keys expire in 12 hours. For production, enable [Bedrock model access](https://us-east-1.console.aws.amazon.com/bedrock/home?region=us-east-1#/modelaccess) (Claude 3.5 Sonnet) so IAM works without a key.

After deploy, SAM outputs:
- `WebSocketUrl` (wss://.../Prod)
- `FrontendBucket` (if you enable website hosting)
- `KnowledgeTableName`

## Seed demo data

```bash
python scripts/seed_knowledge.py --table <KnowledgeTableName> --region <your-region>
```

## Run the frontend

### Option 1: Open locally (fastest)
1. Edit `frontend/static/config.js` and set `WS_URL` to your `WebSocketUrl`.
2. Open `frontend/index.html` in a browser.

### Option 2: Upload to S3 (optional)
If you enabled the Frontend bucket in the template:

```bash
aws s3 sync frontend/ s3://<FrontendBucket> --delete
```

Then open the bucket website endpoint (or add CloudFront if you want HTTPS).

## Example questions

- Where is shipment SH123 and what is the latest scan?
- What is the ETA for SH124 and are there any exceptions?
- Can I reroute SH125 to a different address?
- Has SH126 been delivered and is there proof of delivery?
- What is the return status for order O-10021 and what's the policy?

## Alternative: Terraform deployment

```bash
cd terraform
./build.sh                    # Build Lambda zip with deps
terraform init
terraform plan
terraform apply
```

## Alternative: Docker / container image

```bash
# Build image
docker build -t logistics-cs-agent .

# Deploy with SAM (builds and pushes to ECR)
sam build -t template.docker.yaml --use-container
sam deploy -t template.docker.yaml --no-confirm-changeset
```

## Notes

- No real carrier/TMS/WMS/OMS integrations. All data is demo.
- No server-side conversation memory. Client sends transcript every turn.
- Security is demo-grade (no auth). Do not use as-is for production.
