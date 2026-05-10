"""PII-классификатор: regex по имени колонки + regex по сэмплу значений.

Метод: comb метаданных и контента.
  1) Сначала пытаемся по имени (быстро, надёжно если поле названо conventional).
  2) Если name-match нет — гоняем regex по сэмплу значений и считаем match-rate.
  3) Если name-match есть — value-regex используется для confidence-boost.

Возвращает type-код в верхнем регистре (`EMAIL`, `PHONE`, ...) — match с
backend-side `pii_type` поля DataField.
"""
from __future__ import annotations

import re
from typing import Iterable, Optional


# ─────────────────────────────────────────────────────────────────────
# Patterns
# ─────────────────────────────────────────────────────────────────────


# Колонок-имена → тип
_NAME_PATTERNS: dict[str, list[str]] = {
    "FULL_NAME": [
        r"^(full_?name|name|fio|fullname|first_?name|last_?name|middle_?name|surname|patronymic)$",
        r".*_(name|fio)$",
    ],
    "EMAIL": [
        r"^(e?mail|email_address|email_addr)$",
        r".*_email$",
    ],
    "PHONE": [
        r"^(phone|tel|telephone|mobile|cell|phone_number|tel_number)$",
        r".*_phone$",
    ],
    "PASSPORT": [
        r"^(passport|passport_number|passport_no|passport_series|series|passport_issued)$",
        r".*passport.*",
    ],
    "ADDRESS": [
        r"^(address|addr|location|city|street|zip|postal_?code|country)$",
        r".*_address$",
    ],
    "BIRTH_DATE": [
        r"^(birth_?date|date_of_birth|dob|birthday|born_?on)$",
    ],
    "INN": [
        r"^(inn|tax_?id|tax_?number|individual_tax_number)$",
    ],
    "SNILS": [
        r"^(snils|insurance_number|pension_number)$",
    ],
    "BANK": [
        r"^(account_?number|iban|bik|bic|bank_account|card_number|cvv|cvc)$",
        r".*_account$",
    ],
    "BIOMETRIC": [
        r"^(fingerprint|face_id|biometric|iris_scan|voice_print)$",
    ],
    "IP": [
        r"^(ip|ip_address|ipv4|ipv6|client_ip|remote_addr)$",
    ],
    "LOGIN": [
        r"^(login|username|user_name|nickname)$",
    ],
}

PII_TYPE_TO_LABEL = {
    "FULL_NAME": "ФИО",
    "EMAIL": "Email",
    "PHONE": "Телефон",
    "PASSPORT": "Паспортные данные",
    "ADDRESS": "Адрес",
    "BIRTH_DATE": "Дата рождения",
    "INN": "ИНН",
    "SNILS": "СНИЛС",
    "BANK": "Банковские данные",
    "BIOMETRIC": "Биометрия",
    "IP": "IP-адрес",
    "LOGIN": "Логин",
}


# Value-regex для уточнения. Если match по содержимому ≥ 50% — это сильный сигнал.
_VALUE_REGEX: dict[str, re.Pattern] = {
    "EMAIL": re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$"),
    "PHONE": re.compile(r"^[\+\d][\d\s\-\(\)]{8,17}\d$"),
    "INN": re.compile(r"^\d{10}$|^\d{12}$"),
    "SNILS": re.compile(r"^\d{3}-\d{3}-\d{3}\s\d{2}$|^\d{11}$"),
    # IPv4 = 4 октета через точку; IPv6 = минимум одно двоеточие.
    # Без этого простые числа (id, age) матчились как IP.
    "IP": re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$|^[0-9a-fA-F:]*:[0-9a-fA-F:]+$"),
    "PASSPORT": re.compile(r"^\d{4}\s?\d{6}$"),  # российский: 4 цифры серия + 6 номер
}


# ─────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────


def _match_by_name(column_name: str) -> Optional[str]:
    name = column_name.lower().strip()
    for pii_type, patterns in _NAME_PATTERNS.items():
        for pattern in patterns:
            if re.match(pattern, name, re.IGNORECASE):
                return pii_type
    return None


def _match_by_values(values: Iterable, pii_type: str) -> tuple[int, int]:
    """Возвращает (matched, total_non_empty)."""
    regex = _VALUE_REGEX.get(pii_type)
    if regex is None:
        return 0, 0
    total = 0
    matched = 0
    for v in values:
        if v is None:
            continue
        s = str(v).strip()
        if not s:
            continue
        total += 1
        if regex.match(s):
            matched += 1
    return matched, total


def classify_column(
    column_name: str,
    sample_values: Iterable,
) -> Optional[dict]:
    """Возвращает {pii_type, confidence, evidence{...}} или None если не PII.

    Стратегия:
      - Имя match → confidence 0.85, value-regex поднимает до 0.99.
      - Только value match (≥50% сэмпла) на одном из «строгих» типов
        (EMAIL/PHONE/INN/SNILS/IP) → confidence 0.80.
      - Иначе None.
    """
    sample_list = list(sample_values)
    name_type = _match_by_name(column_name)

    if name_type:
        matched, total = _match_by_values(sample_list, name_type)
        confidence = 0.85
        method = "regex+column_name"
        if total > 0 and matched / total >= 0.5:
            confidence = 0.99
            method = "regex+column_name+value_match"
        return {
            "pii_type": name_type,
            "confidence": round(confidence, 2),
            "evidence": {
                "method": method,
                "sample_count": total,
                "matched_count": matched,
            },
        }

    # Value-only — пытаем «строгие» паттерны, у которых regex точный
    for strict_type in ("EMAIL", "PHONE", "INN", "SNILS", "IP", "PASSPORT"):
        matched, total = _match_by_values(sample_list, strict_type)
        if total >= 5 and matched / total >= 0.5:
            return {
                "pii_type": strict_type,
                "confidence": 0.80,
                "evidence": {
                    "method": "value_regex_only",
                    "sample_count": total,
                    "matched_count": matched,
                },
            }

    return None
