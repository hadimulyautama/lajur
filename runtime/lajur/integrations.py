"""Versioned offline contract projections. Intentionally contains no network transport.

The fixture signing key is public test data, NEVER an authentication boundary for a live
endpoint. Live requests, credentials and arbitrary destinations are unsupported.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import re
import sqlite3
import time
from typing import Any

from . import accounting as ac
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role

VERSION = "lajur.integrations.v1"
SHOPIFY_VERSION = "2026-10"
FIXTURE_KEY = b"LAJUR-PUBLIC-SYNTHETIC-FIXTURE-ONLY"  # noqa: S105 — public test vector, never a live secret.
LABEL = "KONTRAK OFFLINE / DATA SINTETIS — BUKAN INTEGRASI LIVE"
MAX_BYTES = 1024 * 1024
SOURCES = {
    "shopify_hmac": "https://shopify.dev/docs/apps/build/webhooks/verify-deliveries",
    "shopify_orders": "https://shopify.dev/docs/api/webhooks/2026-10",
    "slack_hmac": "https://docs.slack.dev/authentication/verifying-requests-from-slack/",
    "slack_message": "https://docs.slack.dev/reference/methods/chat.postMessage/",
    "discord_message": "https://docs.discord.com/developers/resources/webhook#execute-webhook",
    "discord_security": "https://docs.discord.com/developers/interactions/overview#validating-security-request-headers",
}


class ContractError(ac.ValidationError):
    def __init__(self, code: str):
        self.code = code
        super().__init__("Kontrak offline ditolak: " + code)


def capabilities() -> list[dict[str, Any]]:
    rows = [
        (
            "shopify",
            "Shopify",
            ["order_webhook"],
            "offline_contract_partial",
            "Proyeksi orders/create IDR + HMAC fixture; bukan sinkronisasi/import/pemetaan produk/pajak.",
            [SOURCES["shopify_hmac"], SOURCES["shopify_orders"]],
        ),
        (
            "slack",
            "Slack",
            ["message"],
            "offline_contract_partial",
            "Proyeksi chat.postMessage teks saja + verifier HMAC fixture terpisah; tidak mengirim pesan atau memasang app.",
            [SOURCES["slack_hmac"], SOURCES["slack_message"]],
        ),
        (
            "discord",
            "Discord",
            ["message"],
            "offline_contract_partial",
            "Proyeksi content webhook saja; signature inbound Ed25519 unavailable (runtime crypto belum tersedia), tidak memakai HMAC pengganti.",
            [SOURCES["discord_message"], SOURCES["discord_security"]],
        ),
        (
            "webhook",
            "Webhook generik lokal",
            ["event_webhook"],
            "offline_contract_application_owned",
            "Skema Lajur sendiri + HMAC fixture bertimestamp; bukan kontrak webhook Kledo atau vendor tertentu.",
            [],
        ),
        (
            "marketplace",
            "Marketplace (vendor belum diketahui)",
            [],
            "unavailable_unknown_contract",
            "Vendor/kontrak belum terbukti. Draft staging milik aplikasi tersedia, tidak mengklaim dukungan marketplace tertentu.",
            [],
        ),
        (
            "ecsys",
            "Ecsys",
            [],
            "unavailable_unknown_contract",
            "Identitas API, kontrak, endpoint dan semantik belum dibuktikan; payload tidak ditebak.",
            [],
        ),
    ]
    return [
        {
            "id": identity,
            "name": name,
            "operations": operations,
            "state": state,
            "live_state": "not_configured",
            "live_enabled": False,
            "contract_complete": False,
            "label": LABEL,
            "notes": notes,
            "sources": sources,
            "fixture_mode": "unsupported_probe" if not operations else "fake",
        }
        for identity, name, operations, state, notes, sources in rows
    ]


def _text(value: Any, maximum: int = 500) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > maximum
        or any(ord(x) < 32 and x not in "\n\t" for x in value)
    ):
        raise ContractError("invalid_text")
    return value


def _identifier(value: Any) -> str:
    text = _text(value, 100)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", text):
        raise ContractError("invalid_identifier")
    return text


def _json(value: Any) -> str:
    try:
        encoded = json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        )
        if len(encoded.encode()) > MAX_BYTES:
            raise ContractError("payload_too_large")
        return encoded
    except (ValueError, TypeError, RecursionError):
        raise ContractError("invalid_json") from None


SENSITIVE = re.compile(
    r"token|secret|password|authorization|cookie|credential|api.?key|private.?key|signing.?key|webhook.?key|oauth|endpoint|url",
    re.I,
)
CREDENTIAL_TEXT = re.compile(
    r"(?:Bearer\s+\S+|xox[baprs]-[A-Za-z0-9-]+|shp(?:at|ca|pa|ss)_[A-Za-z0-9_]+|https?://\S+)", re.I
)


def redact(value: Any, depth: int = 0) -> Any:
    """Safe diagnostics only; raw values never enter audit/error output."""
    if depth > 12:
        return "[DEPTH REDACTED]"
    if isinstance(value, dict):
        return {
            str(k): "[REDACTED]" if SENSITIVE.search(str(k)) else redact(v, depth + 1)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(x, depth + 1) for x in value[:500]]
    if isinstance(value, str):
        return CREDENTIAL_TEXT.sub("[REDACTED]", value)[:8000]
    return value if value is None or type(value) in {int, bool} else "[UNSUPPORTED REDACTED]"


def _safe(value: Any, depth: int = 0) -> None:
    if depth > 12:
        raise ContractError("payload_too_deep")
    if isinstance(value, dict):
        if len(value) > 100:
            raise ContractError("too_many_fields")
        for key, item in value.items():
            if not isinstance(key, str) or len(key) > 100 or SENSITIVE.search(key):
                raise ContractError("credentials_or_destination_forbidden")
            _safe(item, depth + 1)
    elif isinstance(value, list):
        if len(value) > 500:
            raise ContractError("too_many_rows")
        for item in value:
            _safe(item, depth + 1)
    elif isinstance(value, str):
        if len(value) > MAX_BYTES or CREDENTIAL_TEXT.search(value):
            raise ContractError("credentials_or_destination_forbidden")
    elif value is not None and type(value) not in {int, bool}:
        raise ContractError("unsupported_scalar")


def _shape(value: Any, allowed: set[str], required: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) - allowed or not required <= set(value):
        raise ContractError("unsupported_or_missing_fields")
    return value


def fixture_headers(adapter: str, body: bytes, timestamp: int) -> dict[str, str]:
    """Sign only synthetic fixture bodies with the PUBLIC key; no secret argument."""
    if not isinstance(body, bytes) or len(body) > MAX_BYTES or type(timestamp) is not int:
        raise ContractError("invalid_fixture_body")
    if adapter == "shopify":
        signature = base64.b64encode(hmac.digest(FIXTURE_KEY, body, "sha256")).decode()
        return {
            "X-Lajur-Fixture": "1",
            "X-Shopify-Hmac-Sha256": signature,
            "X-Shopify-API-Version": SHOPIFY_VERSION,
            "X-Shopify-Topic": "orders/create",
        }
    if adapter in {"slack", "webhook"}:
        prefix = "v0" if adapter == "slack" else "lajur-v1"
        digest = hmac.digest(
            FIXTURE_KEY, prefix.encode() + b":" + str(timestamp).encode() + b":" + body, "sha256"
        ).hex()
        return {
            "X-Lajur-Fixture": "1",
            "X-Slack-Request-Timestamp" if adapter == "slack" else "X-Lajur-Timestamp": str(timestamp),
            "X-Slack-Signature" if adapter == "slack" else "X-Lajur-Signature": prefix + "=" + digest,
        }
    raise ContractError("signature_algorithm_unavailable")


def verify_fixture_signature(adapter: str, body: bytes, headers: dict[str, str], *, now_seconds: int) -> bool:
    """Algorithm tests only. Never expose as a live webhook authentication handler."""
    if (
        not isinstance(body, bytes)
        or len(body) > MAX_BYTES
        or type(now_seconds) is not int
        or not isinstance(headers, dict)
    ):
        return False
    if any(not isinstance(k, str) or not isinstance(v, str) or len(v) > 1000 for k, v in headers.items()):
        return False
    normalized = {k.lower(): v for k, v in headers.items()}
    if len(normalized) != len(headers) or normalized.get("x-lajur-fixture") != "1":
        return False
    if adapter == "shopify":
        try:
            actual = base64.b64decode(normalized.get("x-shopify-hmac-sha256", ""), validate=True)
        except (ValueError, binascii.Error):
            return False
        return len(actual) == 32 and hmac.compare_digest(actual, hmac.digest(FIXTURE_KEY, body, "sha256"))
    if adapter not in {"slack", "webhook"}:
        return False
    stamp_key, signature_key = (
        ("x-slack-request-timestamp", "x-slack-signature")
        if adapter == "slack"
        else ("x-lajur-timestamp", "x-lajur-signature")
    )
    stamp = normalized.get(stamp_key, "")
    if not re.fullmatch(r"[0-9]{1,12}", stamp) or abs(now_seconds - int(stamp)) > 300:
        return False
    expected = fixture_headers(adapter, body, int(stamp))
    expected_signature = next(v for k, v in expected.items() if k.lower() == signature_key)
    return hmac.compare_digest(expected_signature, normalized.get(signature_key, ""))


def _parse_body(payload: dict[str, Any], adapter: str, current: int) -> tuple[dict[str, Any], dict[str, str]]:
    _shape(payload, {"raw_body", "headers"}, {"raw_body", "headers"})
    body = _text(payload["raw_body"], MAX_BYTES).encode()
    if not verify_fixture_signature(adapter, body, payload["headers"], now_seconds=current):
        raise ContractError("invalid_fixture_signature")
    allowed_headers = {"x-lajur-fixture"} | (
        {"x-shopify-hmac-sha256", "x-shopify-api-version", "x-shopify-topic", "x-shopify-webhook-id"}
        if adapter == "shopify"
        else {"x-lajur-timestamp", "x-lajur-signature"}
    )
    if {k.lower() for k in payload["headers"]} - allowed_headers:
        raise ContractError("unsupported_or_sensitive_headers")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            if key in result:
                raise ContractError("duplicate_json_key")
            result[key] = value
        return result

    try:
        value = json.loads(body, object_pairs_hook=pairs)
    except (ValueError, UnicodeError, RecursionError):
        raise ContractError("invalid_body_json") from None
    if not isinstance(value, dict):
        raise ContractError("invalid_body_shape")
    _safe(value)
    return value, {k.lower(): v for k, v in payload["headers"].items()}


def normalize_event(
    event: dict[str, Any], *, company_id: str, now_seconds: int | None = None
) -> dict[str, Any]:
    company = _identifier(company_id)
    _shape(
        event,
        {"company_id", "adapter", "schema_version", "event_key", "source_system", "operation", "payload"},
        {"company_id", "adapter", "schema_version", "event_key", "source_system", "operation", "payload"},
    )
    if event["company_id"] != company:
        raise ContractError("company_context_mismatch")
    if event["schema_version"] != VERSION or event["source_system"] != "synthetic":
        raise ContractError("unsupported_version_or_source")
    adapter, operation = event["adapter"], event["operation"]
    descriptor = next((x for x in capabilities() if x["id"] == adapter), None)
    if not descriptor or operation not in descriptor["operations"]:
        raise ContractError("unsupported_contract")
    key = _identifier(event["event_key"])
    payload = event["payload"]
    _json(event)
    if adapter in {"slack", "discord"}:
        _safe(payload)
        fields = {"channel", "text"} if adapter == "slack" else {"content"}
        _shape(payload, fields, fields)
        if adapter == "slack":
            projection = {
                "channel": _identifier(payload["channel"]),
                "text": _text(payload["text"], 4000),
                "mrkdwn": False,
                "parse": "none",
                "unfurl_links": False,
                "unfurl_media": False,
            }
        else:
            projection = {
                "content": _text(payload["content"], 2000),
                "tts": False,
                "allowed_mentions": {"parse": []},
            }
        return {"source_key": key, "request_projection": projection, "rows": [], "posting_allowed": False}
    value, headers = _parse_body(payload, adapter, int(time.time()) if now_seconds is None else now_seconds)
    if adapter == "webhook":
        _shape(value, {"id", "schema_version", "event", "data"}, {"id", "schema_version", "event", "data"})
        if value["schema_version"] != "lajur.webhook.v1" or _identifier(value["id"]) != key:
            raise ContractError("webhook_version_or_key_mismatch")
        _shape(value["data"], {"document_ref", "amount"}, {"document_ref", "amount"})
        return {
            "source_key": key,
            "event": _identifier(value["event"]),
            "rows": [
                {
                    "document_ref": _identifier(value["data"]["document_ref"]),
                    "amount_minor": ac.money(value["data"]["amount"], positive=False),
                }
            ],
            "posting_allowed": False,
        }
    if (
        headers.get("x-shopify-api-version") != SHOPIFY_VERSION
        or headers.get("x-shopify-topic") != "orders/create"
        or headers.get("x-shopify-webhook-id") != key
    ):
        raise ContractError("unsupported_shopify_version_topic_or_id")
    _shape(
        value,
        {"id", "name", "currency", "total_price", "line_items"},
        {"id", "name", "currency", "total_price", "line_items"},
    )
    if value["currency"] != "IDR":
        raise ContractError("unsupported_currency")
    external_id = str(value["id"])
    if type(value["id"]) not in {str, int} or not re.fullmatch(r"[0-9]{1,25}", external_id):
        raise ContractError("invalid_external_order_id")
    lines = value["line_items"]
    if not isinstance(lines, list) or not 1 <= len(lines) <= 500:
        raise ContractError("invalid_order_lines")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in lines:
        _shape(item, {"id", "sku", "title", "quantity", "price"}, {"id", "sku", "title", "quantity", "price"})
        line_id = str(item["id"])
        if (
            type(item["id"]) not in {str, int}
            or not re.fullmatch(r"[0-9]{1,25}", line_id)
            or line_id in seen
            or type(item["quantity"]) is not int
            or not 1 <= item["quantity"] <= 1000000
        ):
            raise ContractError("invalid_or_duplicate_line")
        seen.add(line_id)
        price = ac.money(item["price"], positive=False)
        if price * item["quantity"] > ac.MAX_MINOR:
            raise ContractError("line_amount_overflow")
        rows.append(
            {
                "external_id": line_id,
                "sku": _text(item["sku"], 100),
                "title": _text(item["title"], 500),
                "quantity_milli": item["quantity"] * 1000,
                "unit_price_minor": price,
                "subtotal_minor": price * item["quantity"],
            }
        )
    total = ac.money(value["total_price"], positive=False)
    subtotal = sum(x["subtotal_minor"] for x in rows)
    if subtotal > ac.MAX_MINOR:
        raise ContractError("order_amount_overflow")
    return {
        "source_key": key,
        "external_order_id": external_id,
        "name": _text(value["name"], 100),
        "currency": "IDR",
        "rows": rows,
        "reported_total_minor": total,
        "line_subtotal_minor": subtotal,
        "unmapped_difference_minor": total - subtotal,
        "posting_allowed": False,
        "unmapped": ["tax", "discount", "shipping", "returns", "payment", "customer", "local_product_ids"],
    }


def offline_transport(event: dict[str, Any], *, company_id: str) -> dict[str, Any]:
    """Called only by a tenant-pinned durable outbox. Retry/leases belong to the caller."""
    try:
        normalized = normalize_event(event, company_id=company_id)
        digest = hashlib.sha256(_json(normalized).encode()).hexdigest()
        return {
            "status": "simulated",
            "detailcode": "offline_contract_validated",
            "local_payload": normalized,
            "result_id": "SIM-" + digest[:24],
            "mode": "offline",
            "external_sent": False,
            "retryable": False,
            "label": LABEL,
        }
    except ac.ValidationError as error:
        return {
            "status": "rejected",
            "detailcode": error.code if isinstance(error, ContractError) else "invalid_value",
            "local_payload": {},
            "mode": "offline",
            "external_sent": False,
            "retryable": False,
            "label": LABEL,
        }


def fixture_event(adapter: str, company_id: str, event_key: str | None = None) -> dict[str, Any]:
    company = _identifier(company_id)
    key = _identifier(event_key or "SIM-" + adapter + "-fixture-v1")
    payload: dict[str, Any]
    if adapter == "slack":
        operation, payload = (
            "message",
            {"channel": "CSYNTHETIC", "text": "SIMULASI Lajur: journal uji seimbang."},
        )
    elif adapter == "discord":
        operation, payload = "message", {"content": "SIMULASI Lajur: ringkasan data sintetis."}
    elif adapter == "shopify":
        operation = "order_webhook"
        value = {
            "id": 90000001,
            "name": "SIM-ORDER-1",
            "currency": "IDR",
            "total_price": "200.20",
            "line_items": [
                {
                    "id": 90000002,
                    "sku": "SIM-PRODUCT",
                    "title": "Barang sintetis",
                    "quantity": 2,
                    "price": "100.10",
                }
            ],
        }
        body = _json(value).encode()
        payload = {
            "raw_body": body.decode(),
            "headers": {**fixture_headers(adapter, body, int(time.time())), "X-Shopify-Webhook-Id": key},
        }
    elif adapter == "webhook":
        operation = "event_webhook"
        value = {
            "id": key,
            "schema_version": "lajur.webhook.v1",
            "event": "document_posted",
            "data": {"document_ref": "SIM-DOC-1", "amount": "100.10"},
        }
        body = _json(value).encode()
        payload = {"raw_body": body.decode(), "headers": fixture_headers(adapter, body, int(time.time()))}
    else:
        operation, payload = "contract_unavailable", {}
    return {
        "company_id": company,
        "adapter": adapter,
        "schema_version": VERSION,
        "event_key": key,
        "source_system": "synthetic",
        "operation": operation,
        "payload": payload,
    }


def normalize_marketplace_draft(value: dict[str, Any], *, company_id: str) -> dict[str, Any]:
    """Application-owned staging draft, expressly not any vendor's API contract."""
    _identifier(company_id)
    _safe(value)
    _shape(value, {"schema_version", "id", "amount"}, {"schema_version", "id", "amount"})
    if value["schema_version"] != "lajur.marketplace-draft.v1":
        raise ContractError("unsupported_draft_version")
    return {
        "company_id": company_id,
        "source_key": _identifier(value["id"]),
        "amount_minor": ac.money(value["amount"], positive=False),
        "vendor_supported": False,
        "posting_allowed": False,
        "state": "application_owned_draft_only",
    }


def _company(conn: sqlite3.Connection) -> str:
    try:
        row = conn.execute("SELECT value FROM tenant_metadata WHERE key='company_id'").fetchone()
    except sqlite3.OperationalError:
        raise AccessDenied("Konteks perusahaan terikat diperlukan.") from None
    if not row:
        raise AccessDenied("Konteks perusahaan terikat diperlukan.")
    return _identifier(row[0])


def _reader(actor: sqlite3.Row | None) -> None:
    if not actor or not actor["active"] or actor["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Autentikasi aktif diperlukan.")


def run_fixture(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _shape(data, {"adapter"}, {"adapter"})
    adapter = data["adapter"]
    if adapter not in {x["id"] for x in capabilities()}:
        raise ContractError("unsupported_contract")
    company = _company(conn)
    event = fixture_event(adapter, company)
    result = offline_transport(event, company_id=company)
    # Hash semantic fixture inputs, never timestamps/signatures, so ordinary reruns dedup.
    request_hash = hashlib.sha256(
        _json(
            {
                "company_id": company,
                "adapter": adapter,
                "schema_version": VERSION,
                "fixture": event["event_key"],
            }
        ).encode()
    ).hexdigest()
    result_json = _json(result)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "integration.fixture", key, data):
            return previous
        previous = conn.execute(
            "SELECT * FROM integration_contract_runs WHERE adapter=? AND source_key=?",
            (adapter, event["event_key"]),
        ).fetchone()
        if previous:
            if (
                previous["request_sha256"] != request_hash
                or previous["result_sha256"] != hashlib.sha256(result_json.encode()).hexdigest()
            ):
                raise ContractError("source_payload_conflict")
            identity = str(previous["id"])
        else:
            identity = uid()
            conn.execute(
                "INSERT INTO integration_contract_runs VALUES(?,?,?,?,?,?,?,?,?,0,?,?)",
                (
                    identity,
                    adapter,
                    event["event_key"],
                    VERSION,
                    request_hash,
                    hashlib.sha256(result_json.encode()).hexdigest(),
                    result["status"],
                    result["detailcode"],
                    result_json,
                    actor["id"],
                    now(),
                ),
            )
            audit(
                conn,
                actor["id"],
                "integration.fixture.validated",
                "integration_contract_run",
                identity,
                {
                    "adapter": adapter,
                    "state": result["status"],
                    "detailcode": result["detailcode"],
                    "external_sent": False,
                    "schema_version": VERSION,
                },
            )
        ac.remember(conn, actor, "integration.fixture", key, data, identity)
        return identity


def list_runs(conn: sqlite3.Connection, actor: sqlite3.Row) -> list[dict[str, Any]]:
    _reader(actor)
    _company(conn)
    return [
        dict(x)
        for x in conn.execute(
            "SELECT id,adapter,source_key,state,detail_code,result_sha256,created_at,external_sent FROM integration_contract_runs ORDER BY rowid DESC LIMIT 100"
        )
    ]


def get_run(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str) -> dict[str, Any]:
    _reader(actor)
    _company(conn)
    row = conn.execute("SELECT * FROM integration_contract_runs WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ContractError("run_not_found_in_company")
    return dict(row) | {"result": json.loads(row["result_json"])}
