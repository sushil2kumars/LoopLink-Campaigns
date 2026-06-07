from django.urls import path

from looplink.ui.campaigns.views.builder_views import (
    BuilderCampaignCreateView,
    BuilderCampaignDetailView,
    BuilderCampaignDistributionView,
    BuilderCampaignListView,
)
from looplink.ui.campaigns.views.shopper_views import ShopperCampaignView

urlpatterns = [
    # Builder Views
    path("builder/", BuilderCampaignListView.as_view(), name="builder-campaign-list"),
    path("builder/new/", BuilderCampaignCreateView.as_view(), name="builder-campaign-create"),
    path("builder/<uuid:pk>/", BuilderCampaignDetailView.as_view(), name="builder-campaign-detail"),
    path("builder/<uuid:pk>/distribute/", BuilderCampaignDistributionView.as_view(), name="builder-campaign-distribute"),

    # Shopper Views
    path("c/<uuid:public_token>/", ShopperCampaignView.as_view(), name="shopper-campaign-view"),
]
