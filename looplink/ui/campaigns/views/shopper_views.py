from django.http import Http404
from django.shortcuts import render
from django.views import View

from looplink.campaigns.utils.enums import CampaignStatus
from looplink.campaigns.models import Campaign
from looplink.campaigns.services import TransitionError, enroll


class ShopperCampaignView(View):
    template_name = "campaigns/shopper/campaign_view.html"

    def get(self, request, public_token):
        campaign = Campaign.objects.filter(public_token=public_token).first()
        if campaign is None:
            raise Http404("This campaign link is not valid.")

        offers = campaign.offers.all() if campaign.status == CampaignStatus.LIVE else []

        return render(
            request,
            self.template_name,
            {
                "campaign": campaign,
                "offers": offers,
                "is_live": campaign.status == CampaignStatus.LIVE,
                "is_ended": campaign.status == CampaignStatus.ENDED,
                "is_not_started": campaign.status
                in (CampaignStatus.DRAFT, CampaignStatus.SCHEDULED),
            },
        )

    def post(self, request, public_token):
        campaign = Campaign.objects.filter(public_token=public_token).first()
        if campaign is None:
            raise Http404("This campaign link is not valid.")

        identity = request.POST.get("identity", "").strip()
        if not identity:
            offers = campaign.offers.all() if campaign.status == CampaignStatus.LIVE else []
            return render(
                request,
                self.template_name,
                {
                    "campaign": campaign,
                    "offers": offers,
                    "is_live": campaign.status == CampaignStatus.LIVE,
                    "is_ended": campaign.status == CampaignStatus.ENDED,
                    "is_not_started": campaign.status
                    in (CampaignStatus.DRAFT, CampaignStatus.SCHEDULED),
                    "error": "Please enter your email or phone number.",
                },
            )

        try:
            enrollment, created = enroll(campaign, identity)
        except TransitionError as e:
            offers = campaign.offers.all() if campaign.status == CampaignStatus.LIVE else []
            return render(
                request,
                self.template_name,
                {
                    "campaign": campaign,
                    "offers": offers,
                    "is_live": campaign.status == CampaignStatus.LIVE,
                    "is_ended": campaign.status == CampaignStatus.ENDED,
                    "is_not_started": campaign.status
                    in (CampaignStatus.DRAFT, CampaignStatus.SCHEDULED),
                    "error": str(e.errors.get("_", "Enrollment failed.")),
                },
            )

        return render(
            request,
            self.template_name,
            {
                "campaign": campaign,
                "offers": campaign.offers.all() if campaign.status == CampaignStatus.LIVE else [],
                "is_live": campaign.status == CampaignStatus.LIVE,
                "is_ended": campaign.status == CampaignStatus.ENDED,
                "is_not_started": campaign.status
                in (CampaignStatus.DRAFT, CampaignStatus.SCHEDULED),
                "enrolled": True,
                "created": created,
                "message": "You're in!"
                if created
                else "Welcome back - you're already enrolled",
            },
        )
