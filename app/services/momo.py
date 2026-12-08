import base64
import re
import time
import uuid

import requests

from flask import current_app

_token_cache = {"token": None, "expires_at": 0}

MSISDN_RE = re.compile(r"[^0-9]")


def normalize_msisdn(raw: str) -> str:
    """Normalise un numéro (Cameroun par défaut) au format MSISDN 237XXXXXXXXX."""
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
        "base_url": current_app.config["MOMO_BASE_URL"].rstrip("/"),
        "subscription_key": current_app.config["MOMO_SUBSCRIPTION_KEY"],
        "api_user": current_app.config["MOMO_API_USER"],
        "api_key": current_app.config["MOMO_API_KEY"],
        "target_env": current_app.config["MOMO_TARGET_ENV"],
        "callback_url": current_app.config["MOMO_CALLBACK_URL"],
        "currency": current_app.config["MOMO_CURRENCY"],
    }


def _get_token() -> str | None:
    now = time.time()
    if _token_cache["token"] and _token_cache["expires_at"] > now + 30:
        return _token_cache["token"]

    settings = _settings()
    if not (settings["api_user"] and settings["api_key"] and settings["subscription_key"]):
        return None
    basic = base64.b64encode(
        f"{settings['api_user']}:{settings['api_key']}".encode()
    ).decode()
    try:
        resp = requests.post(
            f"{settings['base_url']}/collection/token/",
            headers={
                "Ocp-Apim-Subscription-Key": settings["subscription_key"],
                "Authorization": f"Basic {basic}",
                "X-Reference-Id": str(uuid.uuid4()),
            },
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError):
        current_app.logger.exception("momo token error")
        return None

    _token_cache["token"] = data.get("access_token")
    _token_cache["expires_at"] = now + int(data.get("expires_in", 3600))
    return _token_cache["token"]


def request_to_pay(amount: float, payer_msisdn: str, external_id: str) -> tuple[str | None, str | None]:
    """Déclenche une demande de paiement. Retourne (reference_id, erreur)."""
    settings = _settings()
    token = _get_token()
    if token is None:
        return None, "config_momo_absente"
    reference_id = str(uuid.uuid4())
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Reference-Id": reference_id,
        "X-Target-Environment": settings["target_env"],
        "Ocp-Apim-Subscription-Key": settings["subscription_key"],
        "Content-Type": "application/json",
    }
    body = {
        "amount": str(amount),
        "currency": settings["currency"],
        "externalId": external_id,
        "payer": {"partyIdType": "MSISDN", "partyId": payer_msisdn},
        "payerMessage": "LAURE-UNIVERSEL Premium",
        "payeeNote": "Abonnement LAURE-UNIVERSEL",
    }
    if settings["callback_url"]:
        headers["X-Callback-Url"] = settings["callback_url"]
    try:
        resp = requests.post(
            f"{settings['base_url']}/collection/v1_0/requesttopay",
            headers=headers,
            json=body,
            timeout=30,
        )
        if resp.status_code == 202:
            return reference_id, None
        current_app.logger.error("momo requesttopay %s: %s", resp.status_code, resp.text[:300])
        return None, f"momo_http_{resp.status_code}"
    except requests.RequestException:
        current_app.logger.exception("momo requesttopay error")
        return None, "momo_reseau"


def get_status(reference_id: str) -> str:
    """Statut d'une demande : SUCCESSFUL, FAILED ou PENDING."""
    settings = _settings()
    token = _get_token()
    if token is None:
        return "PENDING"
    try:
        resp = requests.get(
            f"{settings['base_url']}/collection/v1_0/requesttopay/{reference_id}",
            headers={
                "Authorization": f"Bearer {token}",
                "X-Target-Environment": settings["target_env"],
                "Ocp-Apim-Subscription-Key": settings["subscription_key"],
            },
            timeout=20,
        )
        resp.raise_for_status()
        return resp.json().get("status", "PENDING")
    except requests.RequestException:
        current_app.logger.exception("momo status error")
        return "PENDING"
