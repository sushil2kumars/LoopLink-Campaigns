from datetime import timedelta

from django.utils import timezone

from ..utils.enums import OfferType
from ..utils.validators import OFFER_SCHEMAS, build_client_schemas, coerce_offer_params, validate_offer, validate_window


class TestValidateWindow:
    def test_missing_starts_at(self):
        errs = validate_window(None, timezone.now(), at_launch=False)
        assert "starts_at" in errs

    def test_missing_ends_at(self):
        errs = validate_window(timezone.now(), None, at_launch=False)
        assert "ends_at" in errs

    def test_ends_before_starts(self):
        start = timezone.now()
        end = start - timedelta(hours=1)
        errs = validate_window(start, end, at_launch=False)
        assert "ends_at" in errs

    def test_valid_window_passes(self):
        start = timezone.now() + timedelta(days=1)
        end = start + timedelta(days=7)
        errs = validate_window(start, end, at_launch=False)
        assert errs == {}

    def test_past_window_at_launch(self):
        end = timezone.now() - timedelta(hours=1)
        start = end - timedelta(days=7)
        errs = validate_window(start, end, at_launch=True)
        assert "ends_at" in errs


class TestValidateOffer:
    def test_valid_percent_discount(self):
        errs = validate_offer(
            OfferType.PRODUCT_PERCENT_DISCOUNT,
            {"percent": 10, "applies_to": "Coffee"},
        )
        assert errs == {}

    def test_percent_out_of_range(self):
        errs = validate_offer(
            OfferType.PRODUCT_PERCENT_DISCOUNT,
            {"percent": 150, "applies_to": "Coffee"},
        )
        assert "percent" in errs

    def test_missing_percent_field(self):
        errs = validate_offer(
            OfferType.PRODUCT_PERCENT_DISCOUNT,
            {"applies_to": "Coffee"},
        )
        assert "percent" in errs

    def test_valid_cart_fixed_discount(self):
        errs = validate_offer(
            OfferType.CART_FIXED_DISCOUNT,
            {"amount_off": 5, "min_basket": 30},
        )
        assert errs == {}

    def test_zero_amount_off(self):
        errs = validate_offer(
            OfferType.CART_FIXED_DISCOUNT,
            {"amount_off": 0, "min_basket": 0},
        )
        assert "amount_off" in errs

    def test_valid_sticker_earn(self):
        errs = validate_offer(
            OfferType.STICKER_EARN,
            {"stickers": 1, "per_amount": 10},
        )
        assert errs == {}

    def test_unknown_type(self):
        errs = validate_offer("UNKNOWN_TYPE", {})
        assert "type" in errs

    def test_wrong_type_for_field(self):
        errs = validate_offer(
            OfferType.PRODUCT_PERCENT_DISCOUNT,
            {"percent": "not-a-number", "applies_to": "Coffee"},
        )
        assert "percent" in errs


class TestOfferSchemasIntegrity:
    def test_all_offer_types_have_schemas(self):
        for offer_type in OfferType:
            assert offer_type in OFFER_SCHEMAS, f"Missing schema for {offer_type}"

    def test_each_schema_has_at_least_one_field(self):
        for offer_type, schema in OFFER_SCHEMAS.items():
            assert len(schema) > 0, f"Empty schema for {offer_type}"

    def test_each_field_has_required_keys(self):
        """Ensure each field spec has validate, input_type, and coerce keys."""
        for offer_type, schema in OFFER_SCHEMAS.items():
            for field, spec in schema.items():
                assert "validate" in spec, f"{offer_type}.{field} missing 'validate'"
                assert "input_type" in spec, f"{offer_type}.{field} missing 'input_type'"
                assert "coerce" in spec, f"{offer_type}.{field} missing 'coerce'"

    def test_input_type_is_valid_html(self):
        valid_types = {"text", "number", "email", "tel"}
        for offer_type, schema in OFFER_SCHEMAS.items():
            for field, spec in schema.items():
                assert spec["input_type"] in valid_types, (
                    f"{offer_type}.{field} has invalid input_type '{spec['input_type']}'"
                )


class TestCoerceOfferParams:
    def test_strings_coerced_to_float(self):
        result = coerce_offer_params(
            OfferType.PRODUCT_PERCENT_DISCOUNT,
            {"percent": "10", "applies_to": "Coffee"},
        )
        assert result["percent"] == 10.0
        assert isinstance(result["percent"], float)
        assert result["applies_to"] == "Coffee"

    def test_stickers_coerced_to_int(self):
        result = coerce_offer_params(
            OfferType.STICKER_EARN,
            {"stickers": "3", "per_amount": "5.50"},
        )
        assert result["stickers"] == 3
        assert isinstance(result["stickers"], int)
        assert result["per_amount"] == 5.5

    def test_invalid_value_passed_through(self):
        # Non-numeric string cannot be coerced to float; passed through as-is
        # so that validate_offer can report the type error.
        result = coerce_offer_params(
            OfferType.CART_FIXED_DISCOUNT,
            {"amount_off": "not-a-number", "min_basket": "0"},
        )
        assert result["amount_off"] == "not-a-number"

    def test_unknown_offer_type_passes_through(self):
        result = coerce_offer_params("UNKNOWN", {"foo": "bar"})
        assert result == {"foo": "bar"}


class TestBuildClientSchemas:
    def test_returns_all_offer_types(self):
        schemas = build_client_schemas()
        for offer_type in OfferType:
            assert offer_type in schemas

    def test_values_are_input_type_strings(self):
        schemas = build_client_schemas()
        for offer_type, fields in schemas.items():
            for field, input_type in fields.items():
                assert isinstance(input_type, str), (
                    f"{offer_type}.{field} input_type should be str, got {type(input_type)}"
                )

    def test_structure_matches_offer_schemas(self):
        schemas = build_client_schemas()
        for offer_type, schema in OFFER_SCHEMAS.items():
            assert set(schemas[offer_type].keys()) == set(schema.keys())
