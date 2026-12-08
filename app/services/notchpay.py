import hashlib
import hmac

import requests

from flask import current_app


def _headers() -> dict | None:
    key = current_app.config.get("NOTCHPAY_PUBLIC_KEY", "")
    if not key:
        return None
    return {"Authorization": key, "Content-Type": "application/json"}


def _base_url() -> str:
    return current_app.config["NOTCHPAY_BASE_URL"].rstrip("/")


def create_payment(amount: float, reference: str, description: str, phone: str = ""):
    """Cree une session de paiement NotchPay (agregateur Orange Money/MTN).

    Retourne (authorization_url, transaction_reference, erreur).
    """
    headers = _headers()
    if headers is None:
        return None, None, "config_notchpay_absente"

    body = {
        "amount": int(amount),
        "currency": current_app.config.get("NOTCHPAY_CURRENCY", "XAF"),
        "customer": {
            "name": "Utilisateur LAURE-UNIVERSEL",
            "email": f"{reference.lower()}@laure-universel.bot",
            "phone": f"+{phone}" if phone else "",
        },
        "description": description,
        "reference": reference,
        "callback": current_app.config.get("NOTCHPAY_CALLBACK_URL") or None,
    }
    try:
        resp = requests.post(f"{_base_url()}/payments", headers=headers, json=body, timeout=30)
        if resp.status_code in (200, 201):
            data = resp.json()
            txn = data.get("transaction") or {}
            return data.get("authorization_url"), txn.get("reference"), None
        current_app.logger.error(
            "notchpay payments %s: %s", resp.status_code, resp.text[:300]
        )
        return None, None, f"notchpay_http_{resp.status_code}"
    except requests.RequestException:
        current_app.logger.exception("notchpay create_payment error")
        return None, None, "notchpay_reseau"


_STATUS_MAP = {
    "complete": "SUCCESS",
    "completed": "SUCCESS",
    "success": "SUCCESS",
    "failed": "FAILED",
    "canceled": "FAILED",
    "cancelled": "FAILED",
}


def get_payment_status(reference: str) -> str:
    """Statut d'une transaction : SUCCESS, FAILED ou PENDING."""
    headers = _headers()
    if headers is None or not reference:
        return "PENDING"
    try:
        resp = requests.get(
            f"{_base_url()}/payments/{reference}", headers=headers, timeout=20
        )
        resp.raise_for_status()
        txn = (resp.json() or {}).get("transaction") or {}
        return _STATUS_MAP.get(str(txn.get("status", "")).lower(), "PENDING")
    except requests.RequestException:
        current_app.logger.exception("notchpay get_payment_status error")
        return "PENDING"


def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
    """Verifie la signature HMAC-SHA256 du webhook NotchPay."""
    secret = current_app.config.get("NOTCHPAY_WEBHOOK_SECRET", "")
    if not secret:
        return True
    if not signature:
        return False
    expected = hmac.new(secret.encode(), raw_body or b"", hashlib.sha256).hexdigest()
    provided = signature.strip().lower()
    if provided.startswith("sha256="):
        provided = provided.split("=", 1)[1]
    return hmac.compare_digest(expected, provided)
