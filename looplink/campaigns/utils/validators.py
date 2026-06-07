"""
Validation helpers for campaign windows and offer parameters.

``OFFER_SCHEMAS`` is the **single source of truth** for what fields each offer
type requires, how to validate them, what HTML input type to render, and how
to coerce raw POST string values to the correct Python type.  Both the REST
API serializers and the HTML builder views consume this dict so they can never
drift apart.
"""
from django.utils import timezone

from .enums import OfferType


def validate_window(starts_at, ends_at, *, at_launch: bool):
    errors = {}
    if not starts_at:
        errors["starts_at"] = "Required."
    if not ends_at:
        errors["ends_at"] = "Required."
    if starts_at and ends_at and ends_at <= starts_at:
        errors["ends_at"] = "Must be after starts_at."
    if at_launch and ends_at and ends_at <= timezone.now():
        errors["ends_at"] = "Window already in the past."
    return errors


# Each field entry is a dict with:
#   "validate" : callable(value) -> bool   — validation predicate
#   "input_type": str                      — HTML <input type="…"> value
#   "coerce"   : callable(str) -> Any      — converts raw POST string to the
#                                            correct Python type for storage
OFFER_SCHEMAS: dict[str, dict[str, dict]] = {
    OfferType.PRODUCT_PERCENT_DISCOUNT: {
        "percent": {
            "validate": lambda v: 0 < float(v) <= 100,
            "input_type": "number",
            "coerce": float,
        },
        "applies_to": {
            "validate": lambda v: isinstance(v, str) and v.strip() != "",
            "input_type": "text",
            "coerce": str,
        },
    },
    OfferType.CART_FIXED_DISCOUNT: {
        "amount_off": {
            "validate": lambda v: float(v) > 0,
            "input_type": "number",
            "coerce": float,
        },
        "min_basket": {
            "validate": lambda v: float(v) >= 0,
            "input_type": "number",
            "coerce": float,
        },
    },
    OfferType.STICKER_EARN: {
        "stickers": {
            "validate": lambda v: int(v) > 0,
            "input_type": "number",
            "coerce": int,
        },
        "per_amount": {
            "validate": lambda v: float(v) > 0,
            "input_type": "number",
            "coerce": float,
        },
    },
}


def validate_offer(offer_type, params: dict) -> dict:
    """Return a dict of field-level error messages (empty dict = valid)."""
    schema = OFFER_SCHEMAS.get(offer_type)
    if schema is None:
        return {"type": "Unknown offer type."}
    errors = {}
    for field, spec in schema.items():
        if field not in params:
            errors[field] = "Required."
            continue
        try:
            if not spec["validate"](params[field]):
                errors[field] = "Invalid value."
        except (TypeError, ValueError):
            errors[field] = "Invalid type."
    return errors


def coerce_offer_params(offer_type: str, raw_params: dict) -> dict:
    """Return a new dict with each value coerced to its declared Python type.

    Raw POST data arrives as strings; this function converts them using the
    ``coerce`` callable declared in ``OFFER_SCHEMAS``.  Unknown offer types or
    unknown fields are returned as-is — ``validate_offer`` will catch them.

    Example
    -------
    >>> coerce_offer_params("PRODUCT_PERCENT_DISCOUNT", {"percent": "10", "applies_to": "Coffee"})
    {"percent": 10.0, "applies_to": "Coffee"}
    """
    schema = OFFER_SCHEMAS.get(offer_type, {})
    result = {}
    for key, value in raw_params.items():
        spec = schema.get(key)
        if spec is None:
            # Unknown field — pass through; validate_offer will reject it.
            result[key] = value
            continue
        try:
            result[key] = spec["coerce"](value)
        except (TypeError, ValueError):
            # Leave as-is; validate_offer will report the type error.
            result[key] = value
    return result


def build_client_schemas() -> dict:
    """Return a JSON-serialisable dict suitable for driving the builder UI.

    Shape::

        {
            "PRODUCT_PERCENT_DISCOUNT": {
                "percent": "number",
                "applies_to": "text"
            },
            ...
        }

    This is rendered into the template context so the JS never needs to
    hardcode field names or input types separately from the server schema.
    """
    return {
        offer_type: {field: spec["input_type"] for field, spec in fields.items()}
        for offer_type, fields in OFFER_SCHEMAS.items()
    }
