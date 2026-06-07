import json
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from ..utils.enums import CampaignStatus
from ..utils.enums import OfferType
from ..utils.validators import OFFER_SCHEMAS, build_client_schemas, coerce_offer_params, validate_offer, validate_window
from ..models import Campaign, Offer


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def draft_campaign():
    return Campaign.objects.create(name="API Test Campaign")


@pytest.mark.django_db
class TestCampaignList:
    def test_list_empty(self, client):
        resp = client.get(reverse("internal-campaign-list"))
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_with_campaigns(self, client, draft_campaign):
        resp = client.get(reverse("internal-campaign-list"))
        data = resp.json()
        assert len(data) == 1
        assert data[0]["name"] == "API Test Campaign"
        assert data[0]["status"] == "draft"

    def test_create_campaign(self, client):
        resp = client.post(
            reverse("internal-campaign-list"),
            {"name": "New Campaign", "description": "A test"},
            format="json",
        )
        assert resp.status_code == 201
        assert resp.json()["name"] == "New Campaign"


@pytest.mark.django_db
class TestCampaignDetail:
    def test_get_detail(self, client, draft_campaign):
        resp = client.get(reverse("internal-campaign-detail", args=[draft_campaign.pk]))
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "API Test Campaign"
        assert "allowed_actions" in data
        assert "offers" in data
        assert "version" in data

    def test_patch_draft_campaign(self, client, draft_campaign):
        resp = client.patch(
            reverse("internal-campaign-detail", args=[draft_campaign.pk]),
            {"name": "Updated Name"},
            format="json",
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Name"

    def test_patch_non_draft_returns_error(self, client, draft_campaign):
        draft_campaign.status = CampaignStatus.LIVE
        draft_campaign.save()
        resp = client.patch(
            reverse("internal-campaign-detail", args=[draft_campaign.pk]),
            {"name": "Should Fail"},
            format="json",
        )
        assert resp.status_code == 400

    def test_stale_edit_returns_409(self, client, draft_campaign):
        resp = client.patch(
            reverse("internal-campaign-detail", args=[draft_campaign.pk]),
            {"name": "Stale Edit", "expected_version": 99},
            format="json",
        )
        assert resp.status_code == 409


@pytest.mark.django_db
class TestOfferManagement:
    def test_add_offer_to_draft(self, client, draft_campaign):
        resp = client.post(
            reverse("internal-campaign-add-offer", args=[draft_campaign.pk]),
            {
                "type": "PRODUCT_PERCENT_DISCOUNT",
                "params": {"percent": 10, "applies_to": "Coffee"},
            },
            format="json",
        )
        assert resp.status_code == 201
        assert resp.json()["type"] == "PRODUCT_PERCENT_DISCOUNT"

    def test_add_offer_to_live_returns_error(self, client, draft_campaign):
        draft_campaign.status = CampaignStatus.LIVE
        draft_campaign.save()
        resp = client.post(
            reverse("internal-campaign-add-offer", args=[draft_campaign.pk]),
            {"type": "PRODUCT_PERCENT_DISCOUNT", "params": {}},
            format="json",
        )
        assert resp.status_code == 400

    def test_remove_offer(self, client, draft_campaign):
        offer = Offer.objects.create(
            campaign=draft_campaign,
            type="PRODUCT_PERCENT_DISCOUNT",
            params={"percent": 10},
        )
        resp = client.delete(
            reverse("internal-campaign-remove-offer", args=[draft_campaign.pk, offer.pk])
        )
        assert resp.status_code == 204


@pytest.mark.django_db
class TestTransitions:
    def test_launch_requires_offers(self, client, draft_campaign):
        resp = client.post(
            reverse("internal-campaign-transition", args=[draft_campaign.pk, "launch"])
        )
        assert resp.status_code == 400
        assert "offers" in resp.json()

    def test_successful_launch(self, client, draft_campaign):
        Offer.objects.create(
            campaign=draft_campaign,
            type="PRODUCT_PERCENT_DISCOUNT",
            params={"percent": 10, "applies_to": "Coffee"},
        )
        now = timezone.now()
        draft_campaign.starts_at = now
        draft_campaign.ends_at = now + timedelta(days=7)
        draft_campaign.save()
        resp = client.post(
            reverse("internal-campaign-transition", args=[draft_campaign.pk, "launch"])
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "live"

    def test_end_requires_no_validation(self, client, draft_campaign):
        resp = client.post(
            reverse("internal-campaign-transition", args=[draft_campaign.pk, "end"])
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "ended"


@pytest.mark.django_db
class TestDistribution:
    def test_distribution_not_live(self, client, draft_campaign):
        resp = client.get(
            reverse("internal-campaign-distribution", args=[draft_campaign.pk])
        )
        assert resp.status_code == 400

    def test_offer_schemas(self, client):
        resp = client.get(reverse("internal-offer-schemas"))
        assert resp.status_code == 200
        data = resp.json()
        assert "PRODUCT_PERCENT_DISCOUNT" in data
        assert "CART_FIXED_DISCOUNT" in data
        assert "STICKER_EARN" in data
