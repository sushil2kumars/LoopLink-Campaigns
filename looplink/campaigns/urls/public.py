from django.urls import path

from ..views.public import public_campaign_view, public_enroll

urlpatterns = [
    path("api/public/c/<uuid:public_token>/", public_campaign_view, name="public-campaign-view"),
    path("api/public/c/<uuid:public_token>/enroll/", public_enroll, name="public-campaign-enroll"),
]
