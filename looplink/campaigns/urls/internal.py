from django.urls import path

from ..views.internal import (
    campaign_add_offer,
    campaign_detail,
    campaign_distribution,
    campaign_list,
    campaign_remove_offer,
    campaign_transition,
    offer_schemas,
)

urlpatterns = [
    path("api/internal/campaigns/", campaign_list, name="internal-campaign-list"),
    path("api/internal/campaigns/<uuid:pk>/", campaign_detail, name="internal-campaign-detail"),
    path("api/internal/campaigns/<uuid:pk>/offers/", campaign_add_offer, name="internal-campaign-add-offer"),
    path("api/internal/campaigns/<uuid:pk>/offers/<uuid:oid>/", campaign_remove_offer, name="internal-campaign-remove-offer"),
    path("api/internal/campaigns/<uuid:pk>/distribution/", campaign_distribution, name="internal-campaign-distribution"),
    path("api/internal/campaigns/<uuid:pk>/<slug:action>/", campaign_transition, name="internal-campaign-transition"),
    path("api/internal/offer-schemas/", offer_schemas, name="internal-offer-schemas"),
]
