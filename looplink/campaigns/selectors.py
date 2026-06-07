from django.db import models

from .models import Campaign, Enrollment, Offer


def get_campaign_list():
    return Campaign.objects.annotate(
        offer_count=models.Count("offers", distinct=True),
        enrollment_count=models.Count("enrollments", distinct=True),
    )


def get_campaign_detail(pk):
    return Campaign.objects.annotate(
        offer_count=models.Count("offers", distinct=True),
        enrollment_count=models.Count("enrollments", distinct=True),
    ).get(pk=pk)


def get_campaign_by_token(token: str):
    return Campaign.objects.filter(public_token=token).first()


def get_offers(campaign):
    return list(Offer.objects.filter(campaign=campaign))


def get_enrollment(campaign, identity_norm: str):
    return Enrollment.objects.filter(
        campaign=campaign, identity_norm=identity_norm
    ).first()
