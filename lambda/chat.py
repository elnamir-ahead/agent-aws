import json
import os
from typing import Any, Dict, Optional

import boto3
from aws_lambda_powertools import Logger
from aws_lambda_powertools.utilities.typing import LambdaContext

from core.orchestrators.logistics_orchestrator import LogisticsOrchestrator
from core.tools.store import DynamoKnowledgeStore

logger = Logger()

WEBSOCKET_ENDPOINT = os.environ.get("WEBSOCKET_ENDPOINT")
KNOWLEDGE_TABLE = os.environ.get("KNOWLEDGE_TABLE")
MODEL_ID = os.environ.get("MODEL_ID")


def _apigw_management_client():
    # For WebSocket, you must call the Management API at the deployed endpoint for your stage.
    return boto3.client("apigatewaymanagementapi", endpoint_url=WEBSOCKET_ENDPOINT)


def _post_to_connection(connection_id: str, payload: Dict[str, Any]) -> None:
    client = _apigw_management_client()
    client.post_to_connection(ConnectionId=connection_id, Data=json.dumps(payload).encode("utf-8"))


def _safe_json(body: Optional[str]) -> Dict[str, Any]:
    if not body:
        return {}
    try:
        return json.loads(body)
    except Exception:
        return {}


def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    request_ctx = event.get("requestContext") or {}
    route_key = request_ctx.get("routeKey")  # "$connect" | "$disconnect" | "$default" | "message" | "source"
    connection_id = request_ctx.get("connectionId")

    body = _safe_json(event.get("body"))
    action = body.get("action")  # route selection expression is $request.body.action

    logger.info({"route_key": route_key, "action": action})

    # Connect/disconnect - accept
    if route_key in ("$connect", "$disconnect"):
        return {"statusCode": 200, "body": "ok"}

    # Everything below needs a connection_id (WebSocket)
    if not connection_id:
        return {"statusCode": 400, "body": "missing connectionId"}

    store = DynamoKnowledgeStore(table_name=KNOWLEDGE_TABLE)
    orchestrator = LogisticsOrchestrator(store=store, model_id=MODEL_ID)

    # Citation click → return raw record for the Source Viewer panel
    if action == "source" or route_key == "source":
        record_id = body.get("record_id")
        if not record_id:
            _post_to_connection(connection_id, {"type": "source", "error": "missing record_id"})
            return {"statusCode": 200, "body": "ok"}

        record = store.get_record(record_id)
        if not record:
            _post_to_connection(connection_id, {"type": "source", "record_id": record_id, "error": "not found"})
            return {"statusCode": 200, "body": "ok"}

        _post_to_connection(connection_id, {
            "type": "source",
            "source_id": body.get("source_id"),
            "title": record.get("title"),
            "record_id": record_id,
            "data": record.get("content"),
            "updated_at": record.get("updated_at"),
            "record_type": record.get("type"),
        })
        return {"statusCode": 200, "body": "ok"}

    # Chat message → run the agent and respond with final + citations[]
    if action == "message" or route_key in ("message", "$default"):
        conversation = body.get("conversation") or []
        user_text = body.get("text") or body.get("message") or ""
        if not user_text:
            _post_to_connection(connection_id, {"type": "final", "content": "Send a message in `text`.", "citations": []})
            return {"statusCode": 200, "body": "ok"}

        # The client should include transcript; we append the new user message here for safety.
        conversation.append({"role": "user", "content": user_text})

        try:
            result = orchestrator.run(conversation=conversation)
            _post_to_connection(connection_id, {
                "type": "final",
                "content": result["content"],
                "citations": result.get("citations", []),
            })
        except Exception as e:
            logger.exception("Orchestrator error")
            _post_to_connection(connection_id, {
                "type": "final",
                "content": f"Error: {str(e)}. Check Bedrock model access in us-east-1.",
                "citations": [],
            })
        return {"statusCode": 200, "body": "ok"}

    # Unknown action
    _post_to_connection(connection_id, {"type": "final", "content": "Unknown action. Use action='message' or action='source'.", "citations": []})
    return {"statusCode": 200, "body": "ok"}
