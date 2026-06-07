from ..utils.enums import CampaignStatus as S
from ..lifecycle import LEGAL_TRANSITIONS, allowed_actions, next_status, REQUIRES_VALID_WINDOW_AND_OFFER


class TestLegalTransitions:
    def test_draft_to_scheduled(self):
        assert next_status("schedule", S.DRAFT) == S.SCHEDULED

    def test_draft_to_live(self):
        assert next_status("launch", S.DRAFT) == S.LIVE

    def test_draft_to_ended(self):
        assert next_status("end", S.DRAFT) == S.ENDED

    def test_scheduled_to_live(self):
        assert next_status("launch", S.SCHEDULED) == S.LIVE

    def test_scheduled_to_ended(self):
        assert next_status("end", S.SCHEDULED) == S.ENDED

    def test_live_to_ended(self):
        assert next_status("end", S.LIVE) == S.ENDED


class TestIllegalTransitions:
    def test_no_reverse_from_scheduled_to_draft(self):
        assert next_status("schedule", S.SCHEDULED) is None

    def test_no_launch_from_ended(self):
        assert next_status("launch", S.ENDED) is None

    def test_no_schedule_from_live(self):
        assert next_status("schedule", S.LIVE) is None

    def test_no_schedule_from_ended(self):
        assert next_status("schedule", S.ENDED) is None

    def test_no_unknown_action(self):
        assert next_status("unknown", S.DRAFT) is None


class TestAllowedActions:
    def test_draft_can_schedule_launch_end(self):
        actions = allowed_actions(S.DRAFT)
        assert set(actions) == {"schedule", "launch", "end"}

    def test_scheduled_can_launch_end(self):
        actions = allowed_actions(S.SCHEDULED)
        assert set(actions) == {"launch", "end"}

    def test_live_can_only_end(self):
        actions = allowed_actions(S.LIVE)
        assert actions == ["end"]

    def test_ended_has_no_actions(self):
        actions = allowed_actions(S.ENDED)
        assert actions == []


class TestRequiresValidation:
    def test_schedule_requires_window_and_offer(self):
        assert "schedule" in REQUIRES_VALID_WINDOW_AND_OFFER

    def test_launch_requires_window_and_offer(self):
        assert "launch" in REQUIRES_VALID_WINDOW_AND_OFFER

    def test_end_does_not_require_validation(self):
        assert "end" not in REQUIRES_VALID_WINDOW_AND_OFFER
