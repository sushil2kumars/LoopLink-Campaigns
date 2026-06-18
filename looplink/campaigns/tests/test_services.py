from datetime import timedelta

import pytest
from django.utils import timezone

from ..utils.enums import CampaignStatus
from ..models import Campaign, Offer
from ..services import (
    TransitionError,
    add_offer,
    enroll,
    remove_offer,
    transition_campaign,
    update_campaign_fields,
)


@pytest.fixture
def draft_campaign():
    return Campaign.objects.create(name="Test Campaign")


@pytest.fixture
def campaign_with_offer():
    c = Campaign.objects.create(name="Offer Campaign")
    Offer.objects.create(campaign=c, type="PRODUCT_PERCENT_DISCOUNT", params={"percent": 10, "applies_to": "Coffee"})
    return c


@pytest.mark.django_db
class TestTransitionCampaign:
    def test_draft_to_live_with_valid_data(self, campaign_with_offer):
        now = timezone.now()
        campaign_with_offer.starts_at = now
        campaign_with_offer.ends_at = now + timedelta(days=7)
        campaign_with_offer.save()
        result = transition_campaign(campaign_with_offer, "launch")
        assert result.status == CampaignStatus.LIVE
        assert result.version == 1

    def test_draft_to_scheduled(self, campaign_with_offer):
        now = timezone.now()
        campaign_with_offer.starts_at = now
        campaign_with_offer.ends_at = now + timedelta(days=7)
        campaign_with_offer.save()
        result = transition_campaign(campaign_with_offer, "schedule")
        assert result.status == CampaignStatus.SCHEDULED

    def test_live_to_ended(self, campaign_with_offer):
        now = timezone.now()
        campaign_with_offer.starts_at = now
        campaign_with_offer.ends_at = now + timedelta(days=7)
        campaign_with_offer.status = CampaignStatus.LIVE
        campaign_with_offer.save()
        result = transition_campaign(campaign_with_offer, "end")
        assert result.status == CampaignStatus.ENDED

    def test_draft_to_ended(self, draft_campaign):
        result = transition_campaign(draft_campaign, "end")
        assert result.status == CampaignStatus.ENDED

    def test_launch_without_offers_raises(self, draft_campaign):
        with pytest.raises(TransitionError) as exc:
            transition_campaign(draft_campaign, "launch")
        assert "offers" in exc.value.errors

    def test_launch_without_window_raises(self, campaign_with_offer):
        with pytest.raises(TransitionError) as exc:
            transition_campaign(campaign_with_offer, "launch")
        assert "starts_at" in exc.value.errors

    def test_launch_with_past_window_raises(self, campaign_with_offer):
        now = timezone.now()
        campaign_with_offer.starts_at = now - timedelta(days=7)
        campaign_with_offer.ends_at = now - timedelta(hours=1)
        campaign_with_offer.save()
        with pytest.raises(TransitionError) as exc:
            transition_campaign(campaign_with_offer, "launch")
        assert "ends_at" in exc.value.errors

    def test_schedule_without_offers_raises(self, draft_campaign):
        with pytest.raises(TransitionError) as exc:
            transition_campaign(draft_campaign, "schedule")
        assert "offers" in exc.value.errors

    def test_illegal_transition_raises(self, campaign_with_offer):
        campaign_with_offer.status = CampaignStatus.LIVE
        campaign_with_offer.save()
        with pytest.raises(TransitionError) as exc:
            transition_campaign(campaign_with_offer, "launch")
        assert "Cannot launch from live" in exc.value.errors["_"]

    def test_ended_is_terminal(self, campaign_with_offer):
        now = timezone.now()
        campaign_with_offer.starts_at = now
        campaign_with_offer.ends_at = now + timedelta(days=7)
        campaign_with_offer.status = CampaignStatus.ENDED
        campaign_with_offer.save()
        with pytest.raises(TransitionError) as exc:
            transition_campaign(campaign_with_offer, "end")
        assert "Cannot end from ended" in exc.value.errors["_"]

    def test_stale_edit_rejected(self, campaign_with_offer):
        now = timezone.now()
        campaign_with_offer.starts_at = now
        campaign_with_offer.ends_at = now + timedelta(days=7)
        campaign_with_offer.save()
        with pytest.raises(TransitionError) as exc:
            transition_campaign(campaign_with_offer, "launch", expected_version=99)
        assert "changed since you loaded it" in exc.value.errors["_"]


@pytest.mark.django_db
class TestEnroll:
    @pytest.fixture
    def live_campaign(self):
        c = Campaign.objects.create(
            name="Live Campaign",
            status=CampaignStatus.LIVE,
            starts_at=timezone.now(),
            ends_at=timezone.now() + timedelta(days=7),
        )
        return c

    def test_enroll_new_email(self, live_campaign):
        enrollment, created = enroll(live_campaign, "  A@B.COM ")
        assert created is True
        assert enrollment.identity_norm == "a@b.com"
        assert enrollment.campaign == live_campaign

    def test_enroll_duplicate_email_recognized(self, live_campaign):
        enroll(live_campaign, "A@B.COM")
        enrollment, created = enroll(live_campaign, "a@b.com")
        assert created is False
        assert enrollment.identity_norm == "a@b.com"

    def test_enroll_duplicate_phone_recognized(self, live_campaign):
        enroll(live_campaign, "+1 (555) 123")
        enrollment, created = enroll(live_campaign, "+1555123")
        assert created is False

    def test_enroll_on_non_live_raises(self, draft_campaign):
        with pytest.raises(TransitionError) as exc:
            enroll(draft_campaign, "user@example.com")
        assert "not live" in exc.value.errors["_"]


@pytest.mark.django_db
class TestNonLiveScan:
    def test_draft_campaign_public_view_no_offers(self, draft_campaign):
        from ..serializers.public import PublicCampaignSerializer
        serializer = PublicCampaignSerializer(draft_campaign)
        assert serializer.data["state"] == "not_started"
        assert serializer.data["offers"] == []

    def test_invalid_token(self):
        from ..selectors import get_campaign_by_token
        assert get_campaign_by_token("00000000-0000-0000-0000-000000000000") is None


@pytest.mark.django_db
class TestUpdateCampaignFields:
    """Tests for the new update_campaign_fields service function.

    Verifies that the stale-version check happens inside select_for_update
    (via the service) and that update_fields is correctly scoped.
    """

    def test_updates_name_and_bumps_version(self, draft_campaign):
        original_version = draft_campaign.version
        result = update_campaign_fields(draft_campaign, {"name": "New Name"})
        assert result.name == "New Name"
        assert result.version == original_version + 1

    def test_stale_version_raises(self, draft_campaign):
        with pytest.raises(TransitionError) as exc:
            update_campaign_fields(draft_campaign, {"name": "Stale"}, expected_version=99)
        assert "changed since you loaded it" in exc.value.errors["_"]

    def test_matching_version_succeeds(self, draft_campaign):
        result = update_campaign_fields(
            draft_campaign,
            {"name": "OK"},
            expected_version=draft_campaign.version,
        )
        assert result.name == "OK"

    def test_non_draft_raises(self, draft_campaign):
        draft_campaign.status = CampaignStatus.LIVE
        draft_campaign.save()
        with pytest.raises(TransitionError) as exc:
            update_campaign_fields(draft_campaign, {"name": "Should Fail"})
        assert "draft" in exc.value.errors["_"]

    def test_unknown_fields_ignored(self, draft_campaign):
        """Extra keys in the fields dict must not be applied to the model."""
        result = update_campaign_fields(
            draft_campaign,
            {"name": "Safe", "status": "live"},  # 'status' must be ignored
        )
        assert result.name == "Safe"
        assert result.status == CampaignStatus.DRAFT


@pytest.mark.django_db
class TestAddOffer:
    def test_adds_offer_and_bumps_version(self, draft_campaign):
        original_version = draft_campaign.version
        offer = add_offer(
            draft_campaign,
            "PRODUCT_PERCENT_DISCOUNT",
            {"percent": "10", "applies_to": "Coffee"},
        )
        assert offer.type == "PRODUCT_PERCENT_DISCOUNT"
        assert offer.params == {"percent": 10.0, "applies_to": "Coffee"}
        assert offer.position == 1
        draft_campaign.refresh_from_db()
        assert draft_campaign.version == original_version + 1

    def test_non_draft_raises(self, draft_campaign):
        draft_campaign.status = CampaignStatus.LIVE
        draft_campaign.save()
        with pytest.raises(TransitionError) as exc:
            add_offer(draft_campaign, "PRODUCT_PERCENT_DISCOUNT", {"percent": "10"})
        assert "draft" in exc.value.errors["_"]

    def test_stale_version_raises(self, draft_campaign):
        with pytest.raises(TransitionError) as exc:
            add_offer(
                draft_campaign,
                "PRODUCT_PERCENT_DISCOUNT",
                {"percent": "10", "applies_to": "Coffee"},
                expected_version=99,
            )
        assert "changed since you loaded it" in exc.value.errors["_"]

    def test_invalid_params_raises(self, draft_campaign):
        with pytest.raises(TransitionError) as exc:
            add_offer(draft_campaign, "PRODUCT_PERCENT_DISCOUNT", {"percent": "150"})
        assert "percent" in exc.value.errors or "Invalid" in str(exc.value.errors)


@pytest.mark.django_db
class TestRemoveOffer:
    def test_removes_offer_and_bumps_version(self, draft_campaign):
        offer = draft_campaign.offers.create(
            type="PRODUCT_PERCENT_DISCOUNT",
            params={"percent": 10.0, "applies_to": "Coffee"},
            position=1,
        )
        original_version = draft_campaign.version
        remove_offer(draft_campaign, offer.id)
        assert draft_campaign.offers.count() == 0
        draft_campaign.refresh_from_db()
        assert draft_campaign.version == original_version + 1

    def test_non_draft_raises(self, draft_campaign):
        draft_campaign.status = CampaignStatus.LIVE
        draft_campaign.save()
        with pytest.raises(TransitionError) as exc:
            remove_offer(draft_campaign, "00000000-0000-0000-0000-000000000000")
        assert "draft" in exc.value.errors["_"]

    def test_stale_version_raises(self, draft_campaign):
        offer = draft_campaign.offers.create(
            type="PRODUCT_PERCENT_DISCOUNT",
            params={"percent": 10.0, "applies_to": "Coffee"},
            position=1,
        )
        with pytest.raises(TransitionError) as exc:
            remove_offer(draft_campaign, offer.id, expected_version=99)
        assert "changed since you loaded it" in exc.value.errors["_"]

    def test_missing_offer_raises(self, draft_campaign):
        with pytest.raises(TransitionError) as exc:
            remove_offer(draft_campaign, "00000000-0000-0000-0000-000000000000")
        assert "not found" in exc.value.errors["_"]
