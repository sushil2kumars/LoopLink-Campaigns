import json

from django.db import models
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from looplink.campaigns.utils.enums import CampaignStatus, OfferType
from looplink.campaigns.lifecycle import allowed_actions
from looplink.campaigns.models import Campaign, Offer
from looplink.campaigns.selectors import get_campaign_list
from looplink.campaigns.services import (
    TransitionError,
    add_offer as add_offer_service,
    remove_offer as remove_offer_service,
    transition_campaign,
    update_campaign_fields,
)
from looplink.campaigns.utils.qr import generate_qr_svg
from looplink.campaigns.utils.validators import (
    build_client_schemas,
    coerce_offer_params,
    validate_offer,
    validate_window,
)
from looplink.django_ext.htmx import DjangoHtmxActionMixin, dj_hx_action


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


class BuilderCampaignDetailView(DjangoHtmxActionMixin, TemplateView):
    template_name = "campaigns/builder/campaign_detail.html"
    offers_panel_template = "campaigns/builder/partials/offers_panel.html"

    # The client offer schemas are injected into the template as JSON so
    # the JS never hardcodes field names or input types — it reads them
    # from the same OFFER_SCHEMAS dict the server uses for validation.
    _client_schemas_json: str = json.dumps(build_client_schemas())

    def _campaign(self, pk):
        return get_object_or_404(Campaign, pk=pk)

    def _base_ctx(self, campaign, **extra):
        ctx = {
            "campaign": campaign,
            "offers": list(campaign.offers.all()),
            "allowed_actions": allowed_actions(campaign.status),
            "offer_types": OfferType.choices,
            "is_draft": campaign.status == CampaignStatus.DRAFT,
            # Pre-serialised JSON injected into the template; no per-request
            # cost because build_client_schemas() result is stable.
            "offer_schemas_json": self._client_schemas_json,
        }
        ctx.update(extra)
        return ctx

    def get_context_data(self, **kwargs):
        campaign = self._campaign(kwargs["pk"])
        return self._base_ctx(campaign)

    def post(self, request, *args, **kwargs):
        """Full-page POST actions — edit + lifecycle transitions.
        add_offer / remove_offer are handled via dj-hx-action instead."""
        campaign = self._campaign(kwargs["pk"])
        action = request.POST.get("action")

        if action == "edit" and campaign.status == CampaignStatus.DRAFT:
            return self._handle_edit(request, campaign)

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
            return self.render_to_response(ctx)

        if starts_at or ends_at:
            win_errs = validate_window(starts_at, ends_at, at_launch=False)
            if win_errs:
                ctx = self._base_ctx(campaign)
                ctx["error"] = next(iter(win_errs.values()))
                return self.render_to_response(ctx)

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
            return self.render_to_response(ctx)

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
            return self.render_to_response(ctx)

        return redirect("builder-campaign-detail", pk=campaign.pk)

    # ------------------------------------------------------------------ #
    # HTMX offer actions                                                   #
    # ------------------------------------------------------------------ #

    @dj_hx_action("post")
    def add_offer(self, request, *args, **kwargs):
        campaign = self._campaign(kwargs["pk"])
        offer_type = request.POST.get("offer_type")
        raw_params = {
            key[6:]: request.POST[key]
            for key in request.POST
            if key.startswith("param_")
        }
        try:
            add_offer_service(campaign, offer_type, raw_params)
            ctx = self._base_ctx(self._campaign(kwargs["pk"]))
        except TransitionError as e:
            ctx = self._base_ctx(
                campaign,
                offer_error="; ".join(f"{k}: {v}" for k, v in e.errors.items()),
            )
        return self.render_htmx_partial_response(request, self.offers_panel_template, ctx)

    @dj_hx_action("post")
    def remove_offer(self, request, *args, **kwargs):
        campaign = self._campaign(kwargs["pk"])
        offer_id = request.POST.get("offer_id")
        try:
            remove_offer_service(campaign, offer_id)
            ctx = self._base_ctx(self._campaign(kwargs["pk"]))
        except TransitionError as e:
            ctx = self._base_ctx(
                campaign,
                offer_error=e.errors.get("_", "Could not remove offer."),
            )
        return self.render_htmx_partial_response(request, self.offers_panel_template, ctx)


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
