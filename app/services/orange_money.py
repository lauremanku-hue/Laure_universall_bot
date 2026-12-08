import base64
import re
import time

import requests

from flask import current_app

_token_cache = {"token": None, "expires_at": 0}

MSISDN_RE = re.compile(r"[^0-9]")


def normalize_msisdn(raw: str) -> str:
    """Normalise un numéro (Cameroun par défaut) au format 237XXXXXXXXX."""
    digits = MSISDN_RE.sub("", raw or "")
    if not digits:
        return ""
    if digits.startswith("237") and len(digits) == 12:
        return digits
    if len(digits) == 9:
        return "237" + digits
    return digits


def _settings():
    return {
        "base_url": current_app.config["ORANGE_BASE_URL"].rstrip("/"),
        "client_id": current_app.config["ORANGE_CLIENT_ID"],
        "client_secret": current_app.config["ORANGE_CLIENT_SECRET"],
        "merchant_key": current_app.config["ORANGE_MERCHANT_KEY"],
        "env": current_app.config["ORANGE_ENV"],
        "currency": current_app.config["ORANGE_CURRENCY"],
        "return_url": current_app.config["ORANGE_RETURN_URL"],
        "cancel_url": current_app.config["ORANGE_CANCEL_URL"],
        "notif_url": current_app.config["ORANGE_NOTIF_URL"],
    }


def _get_token() -> str | None:
    now = time.time()
    if _token_cache["token"] and _token_cache["expires_at"] > now + 30:
        return _token_cache["token"]

    settings = _settings()
    if not (settings["client_id"] and settings["client_secret"]):
        return None
    basic = base64.b64encode(
        f"{settings['client_id']}:{settings['client_secret']}".encode()
    ).decode()
    try:
        resp = requests.post(
            f"{settings['base_url']}/oauth/v3/token",
            headers={
                "Authorization": f"Basic {basic}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={"grant_type": "client_credentials"},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError):
        current_app.logger.exception("orange token error")
        return None

    _token_cache["token"] = data.get("access_token")
    _token_cache["expires_at"] = now + int(data.get("expires_in", 3600))
    return _token_cache["token"]


def create_web_payment(amount: float, order_id: str, reference: str = "LAURE-UNIVERSEL"):
    """Crée une session de paiement Orange Money.

    Retourne (payment_url, pay_token, notif_token, erreur).
    """
    settings = _settings()
    token = _get_token()
    if token is None:
        return None, None, None, "config_orange_absente"

    body = {
        "merchant_key": settings["merchant_key"],
        "currency": settings["currency"],
        "order_id": order_id,
        "amount": int(amount),
        "return_url": settings["return_url"],
        "cancel_url": settings["cancel_url"],
        "notif_url": settings["notif_url"],
        "lang": "fr",
        "reference": reference,
    }
    try:
        resp = requests.post(
            f"{settings['base_url']}/orange-money-webpay/{settings['env']}/v1/webpayment",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=30,
        )
        if resp.status_code in (200, 201):
            data = resp.json()
            return (
                data.get("payment_url"),
                data.get("pay_token"),
                data.get("notif_token"),
                None,
            )
        current_app.logger.error(
            "orange webpayment %s: %s", resp.status_code, resp.text[:300]
        )
        return None, None, None, f"orange_http_{resp.status_code}"
    except requests.RequestException:
        current_app.logger.exception("orange webpayment error")
        return None, None, None, "orange_reseau"


def get_transaction_status(order_id: str, amount: float, pay_token: str) -> str:
    """Statut d'une transaction : SUCCESS, FAILED ou PENDING."""
    settings = _settings()
    token = _get_token()
    if token is None:
        return "PENDING"
    try:
        resp = requests.post(
            f"{settings['base_url']}/orange-money-webpay/{settings['env']}/v1/transactionstatus",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={
                "order_id": order_id,
                "amount": int(amount),
                "pay_token": pay_token,
            },
            timeout=20,
        )
        resp.raise_for_status()
        return resp.json().get("status", "PENDING")
    except requests.RequestException:
        current_app.logger.exception("orange transactionstatus error")
        return "PENDING"
