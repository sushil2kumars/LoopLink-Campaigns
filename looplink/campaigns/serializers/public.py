from rest_framework import serializers

from ..utils.enums import CampaignStatus
from ..models import Campaign, Enrollment
from ..utils.validators import OFFER_SCHEMAS


class PublicOfferSerializer(serializers.Serializer):
    type = serializers.CharField()
    display_params = serializers.SerializerMethodField()

    def get_display_params(self, obj):
        # OFFER_SCHEMAS fields are now dicts with validate/input_type/coerce;
        # we just need the field names to filter stored params for display.
        schema = OFFER_SCHEMAS.get(obj.type, {})
        return {field: obj.params[field] for field in schema if field in obj.params}


class PublicCampaignSerializer(serializers.ModelSerializer):
    offers = PublicOfferSerializer(many=True, read_only=True)
    state = serializers.SerializerMethodField()

    class Meta:
        model = Campaign
        fields = ["name", "description", "offers", "state"]

    def get_state(self, obj):
        if obj.status == CampaignStatus.LIVE:
            return "live"
        if obj.status == CampaignStatus.ENDED:
            return "ended"
        return "not_started"


class PublicEnrollInputSerializer(serializers.Serializer):
    identity = serializers.CharField(max_length=255)


class PublicEnrollResponseSerializer(serializers.Serializer):
    created = serializers.BooleanField()
    identity_type = serializers.CharField()
    identity_preview = serializers.CharField()
    message = serializers.CharField()
