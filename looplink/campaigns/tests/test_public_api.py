from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from ..utils.enums import CampaignStatus
from ..models import Campaign, Enrollment, Offer


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def live_campaign():
    c = Campaign.objects.create(
        name="Live Campaign",
        status=CampaignStatus.LIVE,
        starts_at=timezone.now(),
        ends_at=timezone.now() + timedelta(days=7),
    )
    Offer.objects.create(campaign=c, type="PRODUCT_PERCENT_DISCOUNT", params={"percent": 10, "applies_to": "Coffee"})
    return c


@pytest.fixture
def draft_campaign():
    return Campaign.objects.create(name="Draft Campaign")


@pytest.mark.django_db
class TestPublicCampaignView:
    def test_live_campaign_returns_offers(self, client, live_campaign):
        resp = client.get(
            reverse("public-campaign-view", args=[live_campaign.public_token])
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["state"] == "live"
        assert len(data["offers"]) == 1

    def test_draft_campaign_no_offers(self, client, draft_campaign):
        resp = client.get(
            reverse("public-campaign-view", args=[draft_campaign.public_token])
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["state"] == "not_started"
        assert data["offers"] == []

    def test_invalid_token_returns_404(self, client):
        resp = client.get(
            reverse("public-campaign-view", args=["00000000-0000-0000-0000-000000000000"])
        )
        assert resp.status_code == 404


@pytest.mark.django_db
class TestPublicEnroll:
    def test_enroll_new_email(self, client, live_campaign):
        resp = client.post(
            reverse("public-campaign-enroll", args=[live_campaign.public_token]),
            {"identity": "user@example.com"},
            format="json",
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["created"] is True
        assert data["message"] == "You're in!"

    def test_enroll_duplicate_recognized(self, client, live_campaign):
        Enrollment.objects.create(
            campaign=live_campaign,
            identity_type="email",
            identity_raw="user@example.com",
            identity_norm="user@example.com",
        )
        resp = client.post(
            reverse("public-campaign-enroll", args=[live_campaign.public_token]),
            {"identity": "user@example.com"},
            format="json",
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["created"] is False
        assert "already enrolled" in data["message"]

    def test_enroll_draft_campaign_fails(self, client, draft_campaign):
        resp = client.post(
            reverse("public-campaign-enroll", args=[draft_campaign.public_token]),
            {"identity": "user@example.com"},
            format="json",
        )
        assert resp.status_code == 400

    def test_enroll_invalid_token(self, client):
        resp = client.post(
            reverse("public-campaign-enroll", args=["00000000-0000-0000-0000-000000000000"]),
            {"identity": "user@example.com"},
            format="json",
        )
        assert resp.status_code == 404

    def test_enroll_normalization_dedup(self, client, live_campaign):
        resp1 = client.post(
            reverse("public-campaign-enroll", args=[live_campaign.public_token]),
            {"identity": "  A@B.COM "},
            format="json",
        )
        assert resp1.status_code == 200
        assert resp1.json()["created"] is True

        resp2 = client.post(
            reverse("public-campaign-enroll", args=[live_campaign.public_token]),
            {"identity": "a@b.com"},
            format="json",
        )
        assert resp2.status_code == 200
        assert resp2.json()["created"] is False
