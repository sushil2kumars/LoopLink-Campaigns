import re


def normalize_identity(identity_type: str, raw: str) -> str:
    if identity_type == "email":
        return raw.strip().lower()
    if identity_type == "phone":
        return re.sub(r"[^\d+]", "", raw)
    raise ValueError("Unknown identity type")


def classify_identity(raw: str) -> str:
    return "email" if "@" in raw else "phone"
