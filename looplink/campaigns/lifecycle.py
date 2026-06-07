from .utils.enums import CampaignStatus as S

LEGAL_TRANSITIONS = {
    "schedule": {S.DRAFT: S.SCHEDULED},
    "launch": {S.DRAFT: S.LIVE, S.SCHEDULED: S.LIVE},
    "end": {S.DRAFT: S.ENDED, S.SCHEDULED: S.ENDED, S.LIVE: S.ENDED},
}

REQUIRES_VALID_WINDOW_AND_OFFER = {"schedule", "launch"}


def allowed_actions(status: str) -> list[str]:
    return [a for a, m in LEGAL_TRANSITIONS.items() if status in m]


def next_status(action: str, status: str) -> str | None:
    mapping = LEGAL_TRANSITIONS.get(action, {})
    return mapping.get(status)
