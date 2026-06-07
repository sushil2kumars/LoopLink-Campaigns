import json

from django.db import models
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from looplink.campaigns.utils.enums import CampaignStatus, OfferType
from looplink.campaigns.lifecycle import allowed_actions
from looplink.campaigns.models import Campaign, Offer
from looplink.campaigns.selectors import get_campaign_list
from looplink.campaigns.services import TransitionError, transition_campaign, update_campaign_fields
from django.urls import reverse

from looplink.campaigns.utils.qr import generate_qr_svg
from looplink.campaigns.utils.validators import (
    build_client_schemas,
    coerce_offer_params,
    validate_offer,
    validate_window,
)


class BuilderCampaignListView(View):
    template_name = "campaigns/builder/campaign_list.html"

    def get(self, request):
        campaigns = get_campaign_list()
        return render(request, self.template_name, {"campaigns": campaigns})


class BuilderCampaignCreateView(View):
    template_name = "campaigns/builder/campaign_form.html"

    def get(self, request):
        return render(
            request,
            self.template_name,
            {
                "campaign": None,
                "offer_types": OfferType.choices,
                "is_create": True,
            },
        )

    def post(self, request):
        name = request.POST.get("name", "").strip()
        description = request.POST.get("description", "").strip()
        starts_at = request.POST.get("starts_at") or None
        ends_at = request.POST.get("ends_at") or None

        if not name:
            return render(
                request,
                self.template_name,
                {
                    "campaign": None,
                    "offer_types": OfferType.choices,
                    "is_create": True,
                    "error": "Name is required.",
                },
            )

        campaign = Campaign.objects.create(
            name=name,
            description=description,
            starts_at=starts_at,
            ends_at=ends_at,
        )
        return redirect("builder-campaign-detail", pk=campaign.pk)


class BuilderCampaignDetailView(View):
    template_name = "campaigns/builder/campaign_detail.html"

    # The client offer schemas are injected into the template as JSON so
    # the JS never hardcodes field names or input types — it reads them
    # from the same OFFER_SCHEMAS dict the server uses for validation.
    _client_schemas_json: str = json.dumps(build_client_schemas())

    def _base_ctx(self, campaign):
        """Return the common template context for this campaign."""
        return {
            "campaign": campaign,
            "offers": list(campaign.offers.all()),
            "allowed_actions": allowed_actions(campaign.status),
            "offer_types": OfferType.choices,
            "is_draft": campaign.status == CampaignStatus.DRAFT,
            # Pre-serialised JSON injected into the template; no per-request
            # cost because build_client_schemas() result is stable.
            "offer_schemas_json": self._client_schemas_json,
        }

    def get(self, request, pk):
        campaign = get_object_or_404(Campaign, pk=pk)
        return render(request, self.template_name, self._base_ctx(campaign))

    def post(self, request, pk):
        campaign = get_object_or_404(Campaign, pk=pk)
        action = request.POST.get("action")

        if action == "edit" and campaign.status == CampaignStatus.DRAFT:
            return self._handle_edit(request, campaign)

        if action == "add_offer" and campaign.status == CampaignStatus.DRAFT:
            return self._handle_add_offer(request, campaign)

        if action == "remove_offer" and campaign.status == CampaignStatus.DRAFT:
            oid = request.POST.get("offer_id")
            Offer.objects.filter(pk=oid, campaign=campaign).delete()
            return redirect("builder-campaign-detail", pk=campaign.pk)

        if action in ("schedule", "launch", "end"):
            return self._handle_transition(request, campaign, action)

        return redirect("builder-campaign-detail", pk=campaign.pk)

    # ------------------------------------------------------------------ #
    # Action handlers                                                      #
    # ------------------------------------------------------------------ #

    def _handle_edit(self, request, campaign):
        try:
            expected_version = int(request.POST.get("expected_version", -1))
            expected_version = expected_version if expected_version >= 0 else None
        except (ValueError, TypeError):
            expected_version = None

        name = request.POST.get("name", "").strip()
        description = request.POST.get("description", "").strip()
        starts_at = request.POST.get("starts_at") or None
        ends_at = request.POST.get("ends_at") or None

        if not name:
            ctx = self._base_ctx(campaign)
            ctx["error"] = "Name is required."
            return render(request, self.template_name, ctx)

        if starts_at or ends_at:
            win_errs = validate_window(starts_at, ends_at, at_launch=False)
            if win_errs:
                ctx = self._base_ctx(campaign)
                ctx["error"] = next(iter(win_errs.values()))
                return render(request, self.template_name, ctx)

        try:
            update_campaign_fields(
                campaign,
                {
                    "name": name,
                    "description": description,
                    "starts_at": starts_at,
                    "ends_at": ends_at,
                },
                expected_version=expected_version,
            )
        except TransitionError as e:
            ctx = self._base_ctx(campaign)
            ctx["error"] = e.errors.get("_", next(iter(e.errors.values())))
            return render(request, self.template_name, ctx)

        return redirect("builder-campaign-detail", pk=campaign.pk)

    def _handle_add_offer(self, request, campaign):
        offer_type = request.POST.get("offer_type")

        # Collect raw POST params (strings), then coerce to proper Python
        # types using the OFFER_SCHEMAS coerce functions so stored params
        # are typed correctly (e.g. {"percent": 10.0} not {"percent": "10"}).
        raw_params = {
            key[6:]: request.POST[key]
            for key in request.POST
            if key.startswith("param_")
        }
        params = coerce_offer_params(offer_type, raw_params)

        errs = validate_offer(offer_type, params)
        if errs:
            ctx = self._base_ctx(campaign)
            ctx["offer_error"] = "; ".join(f"{k}: {v}" for k, v in errs.items())
            return render(request, self.template_name, ctx)

        max_pos = (
            Offer.objects.filter(campaign=campaign).aggregate(m=models.Max("position"))["m"]
            or 0
        )
        Offer.objects.create(
            campaign=campaign,
            type=offer_type,
            params=params,
            position=max_pos + 1,
        )
        return redirect("builder-campaign-detail", pk=campaign.pk)

    def _handle_transition(self, request, campaign, action):
        try:
            expected_version = int(request.POST.get("expected_version", -1))
            expected_version = expected_version if expected_version >= 0 else None
        except (ValueError, TypeError):
            expected_version = None

        try:
            transition_campaign(campaign, action, expected_version=expected_version)
        except TransitionError as e:
            ctx = self._base_ctx(campaign)
            ctx["error"] = str(e.errors.get("_", list(e.errors.values())[0]))
            return render(request, self.template_name, ctx)

        return redirect("builder-campaign-detail", pk=campaign.pk)


class BuilderCampaignDistributionView(View):
    template_name = "campaigns/builder/campaign_distribute.html"

    def get(self, request, pk):
        campaign = get_object_or_404(Campaign, pk=pk)
        qr_svg = None
        qr_error = None
        url = None

        if campaign.status == CampaignStatus.LIVE:
            shopper_path = reverse("shopper-campaign-view", args=[campaign.public_token])
            url = request.build_absolute_uri(shopper_path)
            try:
                qr_svg = generate_qr_svg(url)
            except RuntimeError as exc:
                qr_error = str(exc)

        return render(
            request,
            self.template_name,
            {
                "campaign": campaign,
                "url": url,
                "qr_svg": qr_svg,
                "qr_error": qr_error,
                "is_live": campaign.status == CampaignStatus.LIVE,
            },
        )
