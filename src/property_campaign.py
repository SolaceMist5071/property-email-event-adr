"""Property-management email workflow backed by Infrai."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class _EmailSend:
    def __init__(self, client: "InfraiClient"):
        self.client = client

    def __call__(self, payload: dict[str, str]) -> dict[str, Any]:
        return self.client.request("POST", "/v1/email/send", payload)


class _EmailEventList:
    def __init__(self, client: "InfraiClient"):
        self.client = client

    def __call__(self, message_id: str) -> dict[str, Any]:
        query = urllib.parse.urlencode({"message_id": message_id})
        return self.client.request("GET", f"/v1/email/event/list?{query}")


class _Email:
    def __init__(self, client: "InfraiClient"):
        self.send = _EmailSend(client)
        self.event = type("_Event", (), {"list": _EmailEventList(client)})()


class InfraiClient:
    def __init__(self, key: str, opener: Callable[..., Any] | None = None):
        self.key = key
        self.opener = opener or urllib.request.urlopen
        self.email = _Email(self)

    def request(self, method: str, path: str, payload: dict[str, str] | None = None) -> dict[str, Any]:
        body = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(
            f"https://api.infrai.cc{path}",
            data=body,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(3):
            try:
                response = self.opener(request)
                status = getattr(response, "status", 200)
                envelope = json.loads(response.read().decode())
            except urllib.error.HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode())
                if status == 429 and attempt < 2:
                    delay = error.headers.get("Retry-After", str(2**attempt))
                    time.sleep(float(delay))
                    continue
                return self._decode(envelope, status)
            if status == 429 and attempt < 2:
                time.sleep(float(getattr(response, "headers", {}).get("Retry-After", 2**attempt)))
                continue
            return self._decode(envelope, status)
        raise RuntimeError("request retry budget exhausted")

    @staticmethod
    def _decode(envelope: dict[str, Any], status: int) -> dict[str, Any]:
        if not envelope.get("ok"):
            error = envelope.get("error") or {}
            raise InfraiError(str(error.get("code", "REQUEST_FAILED")), error, status)
        return envelope.get("data") or {}


@dataclass(frozen=True)
class MaintenanceRequest:
    unit: str
    issue: str


@dataclass(frozen=True)
class TenantDocument:
    name: str
    document_type: str


@dataclass(frozen=True)
class InspectionReminder:
    unit: str
    date: str


@dataclass(frozen=True)
class CampaignMessage:
    to: str
    subject: str
    body: str


def event_status(events: list[dict[str, Any]]) -> str:
    """Return the first meaningful delivery state for the campaign view."""
    labels = {"open": "opened", "bounce": "bounced", "delivered": "delivered"}
    found = "sent"
    for event in events:
        raw = str(event.get("type", event.get("event", event.get("status", "")))).lower()
        for label, result in labels.items():
            if label in raw:
                if result == "opened":
                    return result
                if found == "sent" or (found == "delivered" and result == "bounced"):
                    found = result
    return found


def send_property_reminder(
    infrai: InfraiClient,
    message: CampaignMessage,
    request: MaintenanceRequest,
    document: TenantDocument,
    inspection: InspectionReminder,
) -> dict[str, Any]:
    body = (
        f"Maintenance request for unit {request.unit}: {request.issue}\n"
        f"Document to review: {document.name} ({document.document_type})\n"
        f"Inspection reminder: {inspection.unit} on {inspection.date}"
    )
    sent = infrai.email.send({"to": message.to, "subject": message.subject, "body": body})
    message_id = str(sent["message_id"])
    events = infrai.email.event.list(message_id)
    raw_events = events.get("events", events.get("data", []))
    return {"message_id": message_id, "status": event_status(raw_events)}


def main() -> None:
    recipient = os.environ.get("DEMO_EMAIL_TO")
    key = os.environ.get("INFRAI_API_KEY")
    if not recipient or not key:
        raise SystemExit("Set INFRAI_API_KEY and DEMO_EMAIL_TO before running the example")
    result = send_property_reminder(
        InfraiClient(key),
        CampaignMessage(recipient, "Inspection reminder for unit 4B", "placeholder"),
        MaintenanceRequest("4B", "kitchen tap leak"),
        TenantDocument("lease-4B.pdf", "lease"),
        InspectionReminder("4B", "2026-11-03"),
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
