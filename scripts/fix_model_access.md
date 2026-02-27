# Fix "ARN not found" / Model Access Error

The agent uses **Claude 3.5 Sonnet** (`anthropic.claude-3-5-sonnet-20240620-v1:0`). You must enable model access in the Bedrock console.

## Step-by-step fix

### 1. Open Model Access

Go to: **https://us-east-1.console.aws.amazon.com/bedrock/home?region=us-east-1#/modelaccess**

### 2. Enable Claude 3.5 Sonnet

1. Click **"Manage model access"** (or "Edit" if you see existing models)
2. Find **"Claude 3.5 Sonnet"** (or "Anthropic Claude 3.5 Sonnet")
3. Check the box next to it
4. Click **"Save changes"** or **"Request model access"**
5. Wait for status to show **"Access granted"** (can take 2–15 minutes)

### 3. Verify

Run the agent again:

```bash
python3 scripts/run_agent.py --one-shot "What is the status of shipment SH123?"
```

---

## If access stays "Pending"

- Ensure your AWS account has a valid payment method
- For some regions, complete the Anthropic First Time Use (FTU) form if prompted
- Try a different model (see below)

---

## Alternative: Use a different model

If Claude 3.5 Sonnet access fails, redeploy with a newer model:

```bash
sam build
sam deploy --no-confirm-changeset --parameter-overrides ModelId=anthropic.claude-3-5-sonnet-20241022-v2:0
```

Or use Claude Sonnet 4:

```bash
sam deploy --no-confirm-changeset --parameter-overrides ModelId=anthropic.claude-sonnet-4-6
```

Enable the chosen model in Model Access before deploying.
