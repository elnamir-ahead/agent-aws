#!/bin/bash
# Create a Secrets Manager secret for the Bedrock API key.
# Usage: ./scripts/create_bedrock_secret.sh "bedrock-api-key-YOUR_KEY"
# Or:   ./scripts/create_bedrock_secret.sh   (will prompt for key)

set -e
SECRET_NAME="general-knowledge-agent-bedrock-api-key"
KEY_VALUE="${1:-}"

if [ -z "$KEY_VALUE" ]; then
  echo "Paste your Bedrock API key (from Bedrock console > API keys):"
  read -r KEY_VALUE
fi

if [ -z "$KEY_VALUE" ]; then
  echo "Error: No key provided."
  exit 1
fi

aws secretsmanager create-secret \
  --name "$SECRET_NAME" \
  --secret-string "$KEY_VALUE" \
  --region us-east-1

echo ""
echo "Secret created. Deploy with:"
echo "  sam deploy --parameter-overrides BedrockSecretArn=arn:aws:secretsmanager:us-east-1:\$(aws sts get-caller-identity --query Account --output text):secret:$SECRET_NAME-*"
echo ""
echo "Or get the ARN:"
aws secretsmanager describe-secret --secret-id "$SECRET_NAME" --region us-east-1 --query ARN --output text
