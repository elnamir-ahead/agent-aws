"""
Bedrock Agent Action Group Lambda.
Handles search_records, get_record, get_document for the Knowledge Agent.
"""
import json
import os
from typing import Any, Dict

from aws_lambda_powertools import Logger
from core.tools.store import DynamoKnowledgeStore

KNOWLEDGE_TABLE = os.environ.get("KNOWLEDGE_TABLE", "")
LOG = Logger()


def _get_params(event: Dict[str, Any]) -> Dict[str, Any]:
    """Extract parameters from Bedrock agent event (API schema format)."""
    params = {}
    for p in event.get("parameters", []):
        params[p.get("name", "")] = p.get("value", "")
    body = event.get("requestBody", {}).get("content", {}).get("application/json", {})
    for prop in body.get("properties", []):
        params[prop.get("name", "")] = prop.get("value", "")
    return params


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle Bedrock Agent action group invocations."""
    api_path = event.get("apiPath", "")
    LOG.info("invocation", extra={"apiPath": api_path, "actionGroup": event.get("actionGroup", "")})

    if not KNOWLEDGE_TABLE:
        LOG.error("KNOWLEDGE_TABLE not configured")
        return _error_response(event, "KNOWLEDGE_TABLE not configured")

    store = DynamoKnowledgeStore(table_name=KNOWLEDGE_TABLE)
    params = _get_params(event)
    body = {}

    try:
        if api_path == "/search":
            query = params.get("query", "")
            results = store.search(query=query)
            body = {"results": results}

        elif api_path == "/record":
            rid = params.get("id", "")
            record = store.get_record(rid) if rid else None
            if not record:
                body = {"error": "not_found", "id": rid}
            else:
                body = {
                    "id": rid,
                    "type": record.get("type"),
                    "title": record.get("title"),
                    "data": record.get("content"),
                    "updated_at": record.get("updated_at"),
                    "source": {
                        "source_id": f"{record.get('type')}:{rid}",
                        "source_type": record.get("type", "unknown"),
                        "title": record.get("title", rid),
                        "last_updated": record.get("updated_at", ""),
                        "record_id": rid,
                    },
                }

        elif api_path in ("/policy", "/document"):
            topic = params.get("topic", "")
            policy = store.get_policy(topic=topic)
            if not policy:
                body = {"error": "not_found", "topic": topic}
            else:
                body = {
                    "topic": topic,
                    "policy_text": policy.get("content", ""),
                    "source": {
                        "source_id": f"policy:{policy.get('id')}",
                        "source_type": policy.get("type", "faq"),
                        "title": policy.get("title", f"Policy - {topic}"),
                        "last_updated": policy.get("updated_at", ""),
                        "record_id": policy.get("id"),
                    },
                }

        else:
            body = {"error": "unknown_api_path", "apiPath": api_path}

    except Exception as e:
        LOG.exception("action_failed", extra={"apiPath": api_path})
        body = {"error": str(e)}

    return _success_response(event, body)


def _success_response(event: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "messageVersion": "1.0",
        "response": {
            "actionGroup": event.get("actionGroup", ""),
            "apiPath": event.get("apiPath", ""),
            "httpMethod": event.get("httpMethod", ""),
            "httpStatusCode": 200,
            "responseBody": {
                "application/json": {
                    "body": json.dumps(body),
                }
            },
        },
        "sessionAttributes": event.get("sessionAttributes", {}),
        "promptSessionAttributes": event.get("promptSessionAttributes", {}),
    }


def _error_response(event: Dict[str, Any], message: str) -> Dict[str, Any]:
    return _success_response(
        event,
        {"error": message},
    )
