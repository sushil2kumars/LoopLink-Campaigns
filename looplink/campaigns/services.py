from django.db import IntegrityError, transaction
from django.db.models import Max

from .utils.enums import CampaignStatus, OfferType
from .utils.identity import classify_identity, normalize_identity
from .lifecycle import REQUIRES_VALID_WINDOW_AND_OFFER, next_status
from .models import Campaign, Enrollment, Offer
from .utils.validators import coerce_offer_params, validate_offer, validate_window


class TransitionError(Exception):
    def __init__(self, errors):
        self.errors = errors
        super().__init__(str(errors))


@transaction.atomic
def transition_campaign(campaign, action: str, *, expected_version: int | None = None):
    locked = Campaign.objects.select_for_update().get(pk=campaign.pk)
    if expected_version is not None and locked.version != expected_version:
        raise TransitionError({"_": "Campaign changed since you loaded it. Reload."})

    target = next_status(action, locked.status)
    if target is None:
        raise TransitionError({"_": f"Cannot {action} from {locked.status}."})

    if action in REQUIRES_VALID_WINDOW_AND_OFFER:
        errs = validate_window(locked.starts_at, locked.ends_at, at_launch=(action == "launch"))
        if not locked.offers.exists():
            errs["offers"] = "At least one offer required."
        if errs:
            raise TransitionError(errs)

    locked.status = target
    locked.version += 1
    locked.save(update_fields=["status", "version", "updated_at"])
    return locked


# ---------------------------------------------------------------------------
# Field updates (draft campaigns only)
# ---------------------------------------------------------------------------

_EDITABLE_FIELDS = {"name", "description", "starts_at", "ends_at"}


@transaction.atomic
def update_campaign_fields(
    campaign,
    fields: dict,
    *,
    expected_version: int | None = None,
) -> Campaign:
    """Update editable fields on a *draft* campaign.

    Uses ``select_for_update`` so the stale-version check and the write
    happen atomically — no TOCTOU gap between the two.

    Parameters
    ----------
    campaign:
        The Campaign instance to update (only its PK is used).
    fields:
        Mapping of field name → new value.  Only keys present in
        ``_EDITABLE_FIELDS`` are applied; extras are silently ignored so
        callers can pass ``serializer.validated_data`` directly.
    expected_version:
        If supplied, the save is rejected with ``TransitionError`` when the
        campaign's current ``version`` differs — indicating a concurrent edit.

    Raises
    ------
    TransitionError
        If the campaign is not in draft status, or if ``expected_version``
        does not match the current version.
    """
    locked = Campaign.objects.select_for_update().get(pk=campaign.pk)

    if locked.status != CampaignStatus.DRAFT:
        raise TransitionError({"_": "Can only edit campaigns in draft status."})

    if expected_version is not None and locked.version != expected_version:
        raise TransitionError({"_": "Campaign changed since you loaded it. Reload."})

    for field, value in fields.items():
        if field in _EDITABLE_FIELDS:
            setattr(locked, field, value)

    locked.version += 1
    locked.save(update_fields=[*_EDITABLE_FIELDS, "version", "updated_at"])
    return locked


# ---------------------------------------------------------------------------
# Offer mutations (draft campaigns only)
# ---------------------------------------------------------------------------


@transaction.atomic
def add_offer(
    campaign,
    offer_type: str,
    raw_params: dict,
    *,
    expected_version: int | None = None,
) -> Offer:
    """Add an offer to a draft campaign.

    Uses ``select_for_update`` so the stale-version check and the write
    happen atomically — no TOCTOU gap between the two.
    """
    locked = Campaign.objects.select_for_update().get(pk=campaign.pk)

    if locked.status != CampaignStatus.DRAFT:
        raise TransitionError({"_": "Can only add offers to draft campaigns."})

    if expected_version is not None and locked.version != expected_version:
        raise TransitionError({"_": "Campaign changed since you loaded it. Reload."})

    params = coerce_offer_params(offer_type, raw_params)
    errors = validate_offer(offer_type, params)
    if errors:
        raise TransitionError(errors)

    max_pos = locked.offers.aggregate(m=Max("position"))["m"] or 0
    offer = Offer.objects.create(
        campaign=locked,
        type=offer_type,
        params=params,
        position=max_pos + 1,
    )

    locked.version += 1
    locked.save(update_fields=["version", "updated_at"])
    return offer


@transaction.atomic
def remove_offer(
    campaign,
    offer_id,
    *,
    expected_version: int | None = None,
) -> None:
    """Remove an offer from a draft campaign.

    Uses ``select_for_update`` so the stale-version check and the write
    happen atomically — no TOCTOU gap between the two.
    """
    locked = Campaign.objects.select_for_update().get(pk=campaign.pk)

    if locked.status != CampaignStatus.DRAFT:
        raise TransitionError({"_": "Can only remove offers from draft campaigns."})

    if expected_version is not None and locked.version != expected_version:
        raise TransitionError({"_": "Campaign changed since you loaded it. Reload."})

    deleted, _ = Offer.objects.filter(pk=offer_id, campaign=locked).delete()
    if not deleted:
        raise TransitionError({"_": "Offer not found."})

    locked.version += 1
    locked.save(update_fields=["version", "updated_at"])


def enroll(campaign, raw_identity: str):
    if campaign.status != CampaignStatus.LIVE:
        raise TransitionError({"_": "Campaign is not live."})
    itype = classify_identity(raw_identity)
    norm = normalize_identity(itype, raw_identity)
    try:
        with transaction.atomic():
            e = Enrollment.objects.create(
                campaign=campaign,
                identity_type=itype,
                identity_raw=raw_identity,
                identity_norm=norm,
            )
            return e, True
    except IntegrityError:
        existing = Enrollment.objects.get(campaign=campaign, identity_norm=norm)
        return existing, False
