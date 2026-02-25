import json
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import boto3
from aws_lambda_powertools import Logger

logger = Logger()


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
        # Demo-grade search:
        # - If query contains SH### or O-#####, try direct gets for known id patterns
        # - Otherwise do a Scan with contains() on title/type/id (OK for small demo tables)
        q = (query or "").strip()
        if not q:
            return []

        candidates = set()
        for m in re.findall(r"(SH\d+)", q, flags=re.IGNORECASE):
            candidates.add(f"shipment:{m.upper()}")
        for m in re.findall(r"(O-\d+)", q, flags=re.IGNORECASE):
            candidates.add(f"order:{m.upper()}")

        out: List[Dict[str, Any]] = []
        for rid in candidates:
            r = self.get_record(rid)
            if r:
                out.append({
                    "id": r["id"],
                    "type": r.get("type"),
                    "title": r.get("title"),
                    "updated_at": r.get("updated_at"),
                })

        if out:
            return out[:10]

        # Fallback scan for small demo table
        resp = self.table.scan(Limit=50)
        items = resp.get("Items", [])
        ql = q.lower()

        def match(it: Dict[str, Any]) -> bool:
            return (
                ql in (it.get("id","").lower())
                or ql in (it.get("title","").lower())
                or ql in (it.get("type","").lower())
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
        # Policies are stored as id like "policy:returns" etc.
        if not topic:
            return None
        normalized = topic.strip().lower()
        direct = self.get_record(f"policy:{normalized}")
        if direct:
            return direct

        # Fallback scan small table for policies/faq
        resp = self.table.scan(Limit=50)
        items = resp.get("Items", [])
        for it in items:
            if it.get("type") in ("faq", "policy") and normalized in (it.get("id","") + " " + it.get("title","")).lower():
                return it
        return None
