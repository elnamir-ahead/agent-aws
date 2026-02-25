import argparse
import json
from datetime import datetime, timezone

import boto3


def iso(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def put(table, item):
    table.put_item(Item=item)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True)
    ap.add_argument("--region", default=None)
    args = ap.parse_args()

    ddb = boto3.resource("dynamodb", region_name=args.region)
    table = ddb.Table(args.table)

    now = datetime(2026, 2, 24, 12, 1, 0, tzinfo=timezone.utc)
    now2 = datetime(2026, 2, 24, 13, 45, 0, tzinfo=timezone.utc)

    # Shipments (spoofed)
    shipments = [
        {
            "id": "shipment:SH123",
            "type": "carrier",
            "title": "Carrier Tracking – SH123",
            "updated_at": iso(now2),
            "content": {
                "tracking_id": "SH123",
                "status": "In transit",
                "current_location": "Edison, NJ",
                "eta": "2026-02-26",
                "exceptions": [],
                "events": [
                    {"time": "2026-02-23T09:12:00Z", "location": "JFK Facility, NY", "event": "Arrived at facility"},
                    {"time": "2026-02-24T07:40:00Z", "location": "Edison, NJ", "event": "Departed facility"},
                    {"time": "2026-02-24T12:58:00Z", "location": "Edison, NJ", "event": "Out for transfer"},
                ],
            },
        },
        {
            "id": "shipment:SH124",
            "type": "carrier",
            "title": "Carrier Tracking – SH124",
            "updated_at": iso(now2),
            "content": {
                "tracking_id": "SH124",
                "status": "In transit (delayed)",
                "current_location": "Harrisburg, PA",
                "eta": "2026-02-27",
                "exceptions": [{"code": "WX_DELAY", "description": "Weather delay near sorting hub"}],
                "events": [
                    {"time": "2026-02-23T08:30:00Z", "location": "Columbus, OH", "event": "Arrived at facility"},
                    {"time": "2026-02-24T05:10:00Z", "location": "Harrisburg, PA", "event": "Exception: Weather delay"},
                ],
            },
        },
        {
            "id": "shipment:SH125",
            "type": "carrier",
            "title": "Carrier Tracking – SH125",
            "updated_at": iso(now2),
            "content": {
                "tracking_id": "SH125",
                "status": "Exception",
                "current_location": "Newark, NJ",
                "eta": None,
                "exceptions": [{"code": "ADDR_ISSUE", "description": "Address issue: missing apartment/unit"}],
                "events": [
                    {"time": "2026-02-24T09:05:00Z", "location": "Newark, NJ", "event": "Exception: Address issue"},
                ],
            },
        },
        {
            "id": "shipment:SH126",
            "type": "carrier",
            "title": "Carrier Tracking – SH126",
            "updated_at": iso(now2),
            "content": {
                "tracking_id": "SH126",
                "status": "Delivered",
                "current_location": "Hoboken, NJ",
                "eta": "2026-02-24",
                "exceptions": [],
                "events": [
                    {"time": "2026-02-24T08:12:00Z", "location": "Hoboken, NJ", "event": "Out for delivery"},
                    {"time": "2026-02-24T11:47:00Z", "location": "Hoboken, NJ", "event": "Delivered"},
                ],
                "pod": {"pod_ref": "POD-77821", "signed_by": "A. Rivera", "photo": "s3://demo/pod/SH126.jpg"},
            },
        },
        {
            "id": "pod:SH126",
            "type": "pod",
            "title": "Proof of Delivery – SH126",
            "updated_at": iso(now2),
            "content": {
                "tracking_id": "SH126",
                "pod_ref": "POD-77821",
                "delivered_at": "2026-02-24T11:47:00Z",
                "signed_by": "A. Rivera",
                "delivery_location": "Front desk",
                "photo_uri": "s3://logistics-demo-data/pod/SH126.jpg",
                "notes": "Recipient signature captured at front desk."
            },
        },
        {
            "id": "order:O-10021",
            "type": "oms",
            "title": "Order Record – O-10021",
            "updated_at": iso(now),
            "content": {
                "order_id": "O-10021",
                "customer": {"name": "Demo Customer", "email": "demo@example.com"},
                "items": [{"sku": "SKU-44", "name": "Widget", "qty": 1}],
                "shipments": ["SH126"],
                "return": {"return_id": "R-90011", "status": "Received", "received_at": "2026-02-22"},
            },
        },
        {
            "id": "return:R-90011",
            "type": "wms",
            "title": "Return Status – R-90011",
            "updated_at": iso(now),
            "content": {
                "return_id": "R-90011",
                "order_id": "O-10021",
                "status": "Received",
                "timeline": [
                    {"time": "2026-02-20T16:01:00Z", "event": "Return label created"},
                    {"time": "2026-02-21T10:33:00Z", "event": "In transit"},
                    {"time": "2026-02-22T14:20:00Z", "event": "Received at returns facility"},
                ],
                "next_step": "Refund processing within 3-5 business days."
            },
        },
    ]

    # Policies (spoofed)
    policies = [
        {
            "id": "policy:returns",
            "type": "policy",
            "title": "Returns Policy (Demo)",
            "updated_at": iso(now),
            "content": "Returns are accepted within 30 days of delivery. Items must be in original condition. Refunds process 3-5 business days after the return is received."
        },
        {
            "id": "policy:address_change",
            "type": "policy",
            "title": "Address Change / Reroute Policy (Demo)",
            "updated_at": iso(now),
            "content": "Address changes are allowed only before the package is out for delivery. If there is an address exception, the customer must confirm the correct unit/apartment number. Reroute may add 1-2 days."
        },
        {
            "id": "policy:claims",
            "type": "policy",
            "title": "Damaged / Missing Item Claims SOP (Demo)",
            "updated_at": iso(now),
            "content": "For damaged or missing items, file a claim within 7 days of delivery (or expected delivery). Provide photos (if damaged) and order number. Claims are reviewed within 2 business days."
        },
    ]

    for item in shipments + policies:
        put(table, item)

    print(f"Seeded {len(shipments) + len(policies)} items into {args.table}.")


if __name__ == "__main__":
    main()
