import json
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import boto3
from aws_lambda_powertools import Logger

from core.tools.store import KnowledgeStore

logger = Logger()


SYSTEM_PROMPT = """You are a logistics customer service assistant for a demo system.

Rules:
- Always produce 3 sections in this exact order:
  1) Structured Summary
  2) Recommended Next Action
  3) Sources (numbered citations like [1], [2] ...)
- Never fabricate facts. If information is missing, ask exactly ONE follow-up question and explicitly state what is missing.
- Prefer tool calls to retrieve shipment/order/policy data instead of guessing.
- When sources conflict, state the conflict and then prioritize reliability:
  Carrier scan > TMS/OMS > WMS notes > FAQ/Policy.
- Keep answers concise and customer-facing.

You have tools:
- search_logistics_records(query)
- get_logistics_record(id)
- get_policy(topic)

Use tools as needed to answer accurately and cite sources."""


@dataclass
class ToolSource:
    source_id: str
    title: str
    record_id: str
    source_type: str
    last_updated: str


def _get_bedrock_token() -> str:
    """Get Bedrock API key from Secrets Manager (preferred) or env var."""
    secret_arn = os.environ.get("BEDROCK_SECRET_ARN", "").strip()
    if secret_arn:
        try:
            client = boto3.client("secretsmanager")
            resp = client.get_secret_value(SecretId=secret_arn)
            return (resp.get("SecretString") or "").strip()
        except Exception as e:
            logger.warning("Failed to fetch Bedrock secret", extra={"error": str(e)})
    return os.environ.get("BEDROCK_BEARER_TOKEN", "").strip()


class LogisticsOrchestrator:
    def __init__(self, store: KnowledgeStore, model_id: str):
        self.store = store
        self.model_id = model_id
        # Optional: use Bedrock API key if IAM auth fails (e.g. model access not yet enabled)
        bearer_token = _get_bedrock_token()
        if bearer_token:
            os.environ["AWS_BEARER_TOKEN_BEDROCK"] = bearer_token
        self.bedrock = boto3.client("bedrock-runtime")

    def _tool_config(self) -> Dict[str, Any]:
        # Bedrock Converse tool schema
        return {
            "tools": [
                {
                    "toolSpec": {
                        "name": "search_logistics_records",
                        "description": "Search demo logistics records by shipment/order/customer fragments. Returns lightweight metadata for matching records.",
                        "inputSchema": {
                            "json": {
                                "type": "object",
                                "properties": {"query": {"type": "string"}},
                                "required": ["query"],
                            }
                        },
                    }
                },
                {
                    "toolSpec": {
                        "name": "get_logistics_record",
                        "description": "Fetch a demo logistics record by id, returning raw data for citations and source viewing.",
                        "inputSchema": {
                            "json": {
                                "type": "object",
                                "properties": {"id": {"type": "string"}},
                                "required": ["id"],
                            }
                        },
                    }
                },
                {
                    "toolSpec": {
                        "name": "get_policy",
                        "description": "Look up a policy/SOP (returns, address change, claims).",
                        "inputSchema": {
                            "json": {
                                "type": "object",
                                "properties": {"topic": {"type": "string"}},
                                "required": ["topic"],
                            }
                        },
                    }
                },
            ]
        }

    def _messages_from_conversation(self, conversation: List[Dict[str, str]]) -> List[Dict[str, Any]]:
        # Bedrock Converse expects blocks; keep it simple: one text block per message.
        messages = []
        for m in conversation[-20:]:
            role = m.get("role")
            content = m.get("content", "")
            if role not in ("user", "assistant"):
                continue
            messages.append({"role": role, "content": [{"text": content}]})
        return messages

    def _run_tool(self, name: str, tool_input: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[ToolSource]]:
        if name == "search_logistics_records":
            query = tool_input.get("query", "")
            results = self.store.search(query=query)
            return {"results": results}, None

        if name == "get_logistics_record":
            rid = tool_input.get("id")
            record = self.store.get_record(rid) if rid else None
            if not record:
                return {"error": "not_found", "id": rid}, None

            src = ToolSource(
                source_id=f"{record.get('type')}:{rid}",
                title=record.get("title", rid),
                record_id=rid,
                source_type=record.get("type", "unknown"),
                last_updated=record.get("updated_at", ""),
            )
            return {
                "id": rid,
                "type": record.get("type"),
                "title": record.get("title"),
                "data": record.get("content"),
                "updated_at": record.get("updated_at"),
                "source": {
                    "source_id": src.source_id,
                    "source_type": src.source_type,
                    "title": src.title,
                    "last_updated": src.last_updated,
                    "record_id": src.record_id,
                },
            }, src

        if name == "get_policy":
            topic = tool_input.get("topic", "")
            policy = self.store.get_policy(topic=topic)
            if not policy:
                return {"error": "not_found", "topic": topic}, None

            src = ToolSource(
                source_id=f"policy:{policy.get('id')}",
                title=policy.get("title", f"Policy - {topic}"),
                record_id=policy.get("id"),
                source_type=policy.get("type", "faq"),
                last_updated=policy.get("updated_at", ""),
            )
            return {
                "topic": topic,
                "policy_text": policy.get("content", ""),
                "source": {
                    "source_id": src.source_id,
                    "source_type": src.source_type,
                    "title": src.title,
                    "last_updated": src.last_updated,
                    "record_id": src.record_id,
                },
            }, src

        return {"error": "unknown_tool", "name": name}, None

    def run(self, conversation: List[Dict[str, str]]) -> Dict[str, Any]:
        messages = self._messages_from_conversation(conversation)
        system = [{"text": SYSTEM_PROMPT}]
        citations: List[ToolSource] = []

        # Tool-use loop: model -> toolUse -> toolResult -> model ...
        for _ in range(8):
            resp = self.bedrock.converse(
                modelId=self.model_id,
                system=system,
                messages=messages,
                toolConfig=self._tool_config(),
            )

            out_msg = resp.get("output", {}).get("message", {})
            blocks = out_msg.get("content", [])

            tool_uses = [b.get("toolUse") for b in blocks if "toolUse" in b]
            text_blocks = [b.get("text") for b in blocks if "text" in b and b.get("text")]

            if tool_uses:
                # Execute each tool_use and append tool_result as a USER message (per Bedrock tool-use pattern).
                tool_results_blocks = []
                for tu in tool_uses:
                    name = tu.get("name")
                    tool_use_id = tu.get("toolUseId")
                    tool_input = tu.get("input") or {}
                    result, src = self._run_tool(name, tool_input)
                    if src:
                        citations.append(src)
                    tool_results_blocks.append({
                        "toolResult": {
                            "toolUseId": tool_use_id,
                            "content": [{"json": result}],
                        }
                    })

                messages.append({"role": "user", "content": tool_results_blocks})
                continue

            # No tool calls -> final text
            final_text = "\n".join([t for t in text_blocks if t]).strip()
            if not final_text:
                final_text = "I couldn't generate a response. Please try again."

            # De-duplicate sources by record_id (keep most recent entry)
            uniq: Dict[str, ToolSource] = {}
            for s in citations:
                uniq[s.record_id] = s
            ordered = list(uniq.values())

            # Assign stable numbers [1..N] and provide citations metadata for the UI.
            citation_meta = []
            for i, s in enumerate(ordered, start=1):
                citation_meta.append({
                    "key": str(i),
                    "source_id": s.source_id,
                    "title": s.title,
                    "record_id": s.record_id,
                    "source_type": s.source_type,
                    "last_updated": s.last_updated,
                })

            # If the model forgot to add Sources, we still provide citations metadata.
            return {"content": final_text, "citations": citation_meta}

        return {
            "content": "I hit the tool-call limit while trying to answer. Please rephrase your question.",
            "citations": [],
        }
