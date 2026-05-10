"""Отправка envelope'а в DP360.

Privacy: отправляются ТОЛЬКО метаданные (asset, pii_type, confidence,
evidence без values). Тело payload'а можно увидеть с флагом --dry-run.
"""
from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)

DEFAULT_API = "https://dataprivacy360.ru/api/v1"


def upload(envelope: dict, token: str, api_url: str = DEFAULT_API, timeout: float = 30.0) -> dict:
    url = api_url.rstrip("/") + "/discovery/findings"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(url, headers=headers, json=envelope)
    if resp.status_code >= 400:
        raise RuntimeError(f"DP360 {resp.status_code}: {resp.text[:300]}")
    return resp.json()
