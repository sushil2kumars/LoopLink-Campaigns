from ..utils.identity import classify_identity, normalize_identity


class TestNormalizeEmail:
    def test_trim_and_lower(self):
        assert normalize_identity("email", "  A@B.COM ") == "a@b.com"

    def test_already_normal(self):
        assert normalize_identity("email", "user@example.com") == "user@example.com"


class TestNormalizePhone:
    def test_strip_spaces_and_punctuation(self):
        assert normalize_identity("phone", "+1 (555) 123") == "+1555123"

    def test_keep_plus_sign(self):
        assert normalize_identity("phone", "+1-555-1234") == "+15551234"

    def test_plain_digits(self):
        assert normalize_identity("phone", "5551234") == "5551234"


class TestNormalizeErrors:
    def test_unknown_type(self):
        import pytest

        with pytest.raises(ValueError, match="Unknown identity type"):
            normalize_identity("fax", "123")


class TestClassifyIdentity:
    def test_email_detection(self):
        assert classify_identity("user@example.com") == "email"

    def test_phone_detection(self):
        assert classify_identity("+15551234") == "phone"

    def test_empty_string_defaults_to_phone(self):
        assert classify_identity("") == "phone"
