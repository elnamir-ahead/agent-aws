# Enterprise Architecture Review & Improvement Plan

## Current State Assessment

### ✅ What's Working
- Bedrock Agent with DynamoDB knowledge base
- Lambda action group for search, get_record, get_document
- Basic IAM least-privilege for agent
- SAM deployment with CloudFormation

### ⚠️ Gaps for Enterprise

| Area | Current | Enterprise Need |
|------|---------|-----------------|
| **Model** | Fixed model ID; may be deprecated | Parameterized, enable model access in Bedrock console |
| **Search** | Full table scan, keyword match | Pagination, handle Map content, consider OpenSearch/Kendra |
| **Lambda** | No timeout, default memory | Explicit timeout, memory, concurrency |
| **Observability** | Minimal | X-Ray, structured logs, CloudWatch alarms |
| **Security** | No encryption at rest | DynamoDB encryption, KMS |
| **Environments** | Single prod | Dev/staging/prod stages |
| **Error handling** | Generic exceptions | Structured errors, retries, dead-letter |
| **Guardrails** | None | Content filters, PII redaction |

---

## Architecture Improvements

### 1. Infrastructure (template.yaml)

```
┌─────────────────────────────────────────────────────────────────┐
│                     Enterprise Knowledge Agent                    │
├─────────────────────────────────────────────────────────────────┤
│  Bedrock Agent (Claude)                                          │
│    ├── Instruction (enhanced)                                    │
│    ├── Guardrails (optional)                                     │
│    └── Action Group → Lambda                                     │
│                          │                                       │
│                          ▼                                       │
│  AgentActionsFunction (Lambda)                                   │
│    ├── Timeout: 30s, Memory: 512MB                                │
│    ├── X-Ray tracing                                             │
│    ├── Reserved concurrency (optional)                           │
│    └── Environment: stage, table, log_level                      │
│                          │                                       │
│                          ▼                                       │
│  KnowledgeTable (DynamoDB)                                       │
│    ├── Server-side encryption (KMS)                              │
│    ├── Point-in-time recovery                                    │
│    └── Tags: Environment, Project                                │
└─────────────────────────────────────────────────────────────────┘
```

### 2. Search Robustness

- **Content format**: DynamoDB stores `content` as Map (nested JSON). Store must serialize to string for keyword match.
- **Pagination**: Use `LastEvaluatedKey` for tables > 100 items.
- **Future**: Amazon OpenSearch Serverless or Amazon Kendra for semantic search at scale.

### 3. Model Access (ARN Error Fix)

If you see *"The ARN you specified was not found. Check if you have enabled model access for that model"*:

1. Open [Bedrock Model Access](https://us-east-1.console.aws.amazon.com/bedrock/home?region=us-east-1#/modelaccess)
2. Click **Manage model access**
3. Enable **Claude 3.5 Sonnet** (or your chosen model from the list)
4. Wait for **Access granted** (can take a few minutes)
5. In Bedrock → Agents → your agent → Edit → Foundation model, ensure the model matches
6. If needed, redeploy: `sam build && sam deploy --no-confirm-changeset`

### 4. Deployment Stages

| Stage | Use Case | DynamoDB | Agent Alias |
|-------|----------|----------|-------------|
| dev | Local testing | Small table | dev |
| staging | Pre-prod validation | Copy of prod | staging |
| prod | Production | Full data | prod |

---

## Implementation Checklist

- [ ] Enable Bedrock model access for your chosen model
- [ ] Add Lambda timeout (30s), memory (512MB)
- [ ] Add X-Ray tracing
- [ ] Fix store.search for Map content
- [ ] Add DynamoDB encryption (SSE)
- [ ] Add deployment stage parameter
- [ ] Add structured logging in Lambda
- [ ] Add CloudWatch alarm for Lambda errors
- [ ] Document runbook for operations
