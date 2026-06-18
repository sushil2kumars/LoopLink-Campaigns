import pytest
from django.urls import reverse

from looplink.campaigns.models import Campaign, Offer
from looplink.campaigns.utils.enums import CampaignStatus


@pytest.fixture
def draft_campaign():
    return Campaign.objects.create(name="Test Campaign")


@pytest.mark.django_db
class TestAddOfferViaHtmx:
    def test_adds_offer_and_returns_partial(self, client, draft_campaign):
        resp = client.post(
            reverse("builder-campaign-detail", args=[draft_campaign.pk]),
            {"offer_type": "PRODUCT_PERCENT_DISCOUNT", "param_percent": "10", "param_applies_to": "Coffee"},
            HTTP_DJ_HX_ACTION="add_offer",
        )
        assert resp.status_code == 200
        assert b'id="offers-panel"' in resp.content
        assert draft_campaign.offers.count() == 1
        offer = draft_campaign.offers.first()
        assert offer.params == {"percent": 10.0, "applies_to": "Coffee"}

    def test_invalid_params_shows_inline_error(self, client, draft_campaign):
        resp = client.post(
            reverse("builder-campaign-detail", args=[draft_campaign.pk]),
            {"offer_type": "PRODUCT_PERCENT_DISCOUNT", "param_percent": "150"},
            HTTP_DJ_HX_ACTION="add_offer",
        )
        assert b"offer_error" in resp.content or b"percent" in resp.content
        assert draft_campaign.offers.count() == 0

    def test_non_draft_returns_error(self, client, draft_campaign):
        draft_campaign.status = CampaignStatus.LIVE
        draft_campaign.save()
        resp = client.post(
            reverse("builder-campaign-detail", args=[draft_campaign.pk]),
            {"offer_type": "PRODUCT_PERCENT_DISCOUNT", "param_percent": "10", "param_applies_to": "Coffee"},
            HTTP_DJ_HX_ACTION="add_offer",
        )
        assert b"draft" in resp.content
        assert draft_campaign.offers.count() == 0


@pytest.mark.django_db
class TestRemoveOfferViaHtmx:
    def test_removes_offer_and_returns_partial(self, client, draft_campaign):
        offer = draft_campaign.offers.create(
            type="PRODUCT_PERCENT_DISCOUNT",
            params={"percent": 10.0, "applies_to": "Coffee"},
            position=1,
        )
        resp = client.post(
            reverse("builder-campaign-detail", args=[draft_campaign.pk]),
            {"offer_id": str(offer.id)},
            HTTP_DJ_HX_ACTION="remove_offer",
        )
        assert resp.status_code == 200
        assert b'id="offers-panel"' in resp.content
        assert draft_campaign.offers.count() == 0

    def test_missing_offer_returns_error(self, client, draft_campaign):
        resp = client.post(
            reverse("builder-campaign-detail", args=[draft_campaign.pk]),
            {"offer_id": "00000000-0000-0000-0000-000000000000"},
            HTTP_DJ_HX_ACTION="remove_offer",
        )
        assert resp.status_code == 200
        assert b"not found" in resp.content.lower() or b"offer_error" in resp.content
