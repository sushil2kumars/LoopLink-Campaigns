from rest_framework import serializers

from ..utils.enums import CampaignStatus, OfferType
from ..lifecycle import allowed_actions
from ..models import Campaign, Offer
from ..utils.validators import validate_offer, validate_window


class OfferSerializer(serializers.ModelSerializer):
    class Meta:
        model = Offer
        fields = ["id", "type", "position", "params"]

    def validate(self, attrs):
        errs = validate_offer(attrs.get("type"), attrs.get("params", {}))
        if errs:
            raise serializers.ValidationError(errs)
        return attrs


class CampaignListSerializer(serializers.ModelSerializer):
    offer_count = serializers.IntegerField(read_only=True)
    enrollment_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Campaign
        fields = [
            "id",
            "name",
            "status",
            "starts_at",
            "ends_at",
            "offer_count",
            "enrollment_count",
            "version",
            "created_at",
            "updated_at",
        ]


class CampaignDetailSerializer(serializers.ModelSerializer):
    """Read-only serializer for the internal campaign detail response.

    This serializer is intentionally **read-only** — it is only ever used to
    serialise the response after a write (create / transition / update).
    All write validation for campaign fields lives in ``CampaignCreateSerializer``
    plus the ``update_campaign_fields`` service.  The ``validate`` method
    below is therefore purposefully absent to avoid dead code that could
    drift from the service-layer rules.
    """

    offers = OfferSerializer(many=True, read_only=True)
    allowed_actions = serializers.SerializerMethodField()
    offer_count = serializers.IntegerField(read_only=True)
    enrollment_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Campaign
        fields = [
            "id",
            "name",
            "description",
            "status",
            "starts_at",
            "ends_at",
            "version",
            "offers",
            "offer_count",
            "enrollment_count",
            "allowed_actions",
            "public_token",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "version",
            "public_token",
            "created_at",
            "updated_at",
            "status",
        ]

    def get_allowed_actions(self, obj):
        return allowed_actions(obj.status)


class CampaignCreateSerializer(serializers.ModelSerializer):
    """Write serializer — validates the payload shape for campaign create/patch.

    Draft-status enforcement and stale-version checking are handled by
    ``update_campaign_fields`` in the service layer, not here, so the
    serializer stays focused on field-level shape validation only.
    """

    class Meta:
        model = Campaign
        fields = [
            "id",
            "name",
            "description",
            "starts_at",
            "ends_at",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "version", "created_at", "updated_at"]
