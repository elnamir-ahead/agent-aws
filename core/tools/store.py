import json
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import boto3
from aws_lambda_powertools import Logger

logger = Logger()


def _content_to_searchable(val: Any) -> str:
    """Convert content (string or Map) to searchable text."""
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    if isinstance(val, (dict, list)):
        return json.dumps(val)
    return str(val)


class KnowledgeStore(ABC):
    @abstractmethod
    def search(self, query: str) -> List[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def get_record(self, record_id: str) -> Optional[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def get_policy(self, topic: str) -> Optional[Dict[str, Any]]:
        raise NotImplementedError


class DynamoKnowledgeStore(KnowledgeStore):
    def __init__(self, table_name: str):
        self.ddb = boto3.resource("dynamodb")
        self.table = self.ddb.Table(table_name)

    def search(self, query: str) -> List[Dict[str, Any]]:
        # Generic keyword search: scan and match on id, title, type, content
        q = (query or "").strip()
        if not q:
            return []

        resp = self.table.scan(Limit=100)
        items = resp.get("Items", [])
        ql = q.lower()
        out: List[Dict[str, Any]] = []

        def match(it: Dict[str, Any]) -> bool:
            content_str = _content_to_searchable(it.get("content"))
            return (
                ql in (it.get("id", "") or "").lower()
                or ql in (it.get("title", "") or "").lower()
                or ql in (it.get("type", "") or "").lower()
                or ql in content_str.lower()
            )

        for it in items:
            if match(it):
                out.append({
                    "id": it.get("id"),
                    "type": it.get("type"),
                    "title": it.get("title"),
                    "updated_at": it.get("updated_at"),
                })

        return out[:10]

    def get_record(self, record_id: str) -> Optional[Dict[str, Any]]:
        if not record_id:
            return None
        resp = self.table.get_item(Key={"id": record_id})
        return resp.get("Item")

    def get_policy(self, topic: str) -> Optional[Dict[str, Any]]:
        """Get policy/document by topic. Tries policy:{topic} first, then scans."""
        if not topic:
            return None
        normalized = topic.strip().lower().replace(" ", "_")
        direct = self.get_record(f"policy:{normalized}")
        if direct:
            return direct

        # Fallback scan for documents/policies/faq
        resp = self.table.scan(Limit=50)
        items = resp.get("Items", [])
        for it in items:
            if it.get("type") in ("faq", "policy", "document") and normalized in ((it.get("id") or "") + " " + (it.get("title") or "")).lower():
                return it
        return None
