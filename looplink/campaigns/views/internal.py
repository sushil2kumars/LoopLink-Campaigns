from django.shortcuts import get_object_or_404
from django.urls import reverse
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from ..utils.enums import CampaignStatus, OfferType
from ..utils.qr import generate_qr_svg
from ..models import Campaign, Offer
from ..selectors import get_campaign_list
from ..serializers.internal import (
    CampaignCreateSerializer,
    CampaignDetailSerializer,
    CampaignListSerializer,
    OfferSerializer,
)
from ..services import TransitionError, transition_campaign, update_campaign_fields


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def campaign_list(request):
    if request.method == "GET":
        qs = get_campaign_list()
        serializer = CampaignListSerializer(qs, many=True)
        return Response(serializer.data)

    serializer = CampaignCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    campaign = serializer.save()
    detail = CampaignDetailSerializer(campaign)
    return Response(detail.data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH"])
@permission_classes([AllowAny])
def campaign_detail(request, pk):
    campaign = get_object_or_404(Campaign, pk=pk)

    if request.method == "GET":
        serializer = CampaignDetailSerializer(campaign)
        return Response(serializer.data)

    # Validate the payload shape first (before acquiring the DB lock).
    expected_version = request.data.get("expected_version")
    if campaign.status != CampaignStatus.DRAFT:
        return Response(
            {"_": "Can only edit campaigns in draft status."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    serializer = CampaignCreateSerializer(campaign, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)

    # Delegate to the service so the stale-version check happens inside
    # select_for_update — no TOCTOU gap between the check and the save.
    try:
        updated = update_campaign_fields(
            campaign,
            serializer.validated_data,
            expected_version=expected_version,
        )
    except TransitionError as e:
        return Response(e.errors, status=status.HTTP_409_CONFLICT)

    detail = CampaignDetailSerializer(updated)
    return Response(detail.data)


@api_view(["POST"])
@permission_classes([AllowAny])
def campaign_add_offer(request, pk):
    campaign = get_object_or_404(Campaign, pk=pk)
    if campaign.status != CampaignStatus.DRAFT:
        return Response(
            {"_": "Can only add offers to draft campaigns."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    serializer = OfferSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    offer = serializer.save(campaign=campaign)
    return Response(OfferSerializer(offer).data, status=status.HTTP_201_CREATED)


@api_view(["DELETE"])
@permission_classes([AllowAny])
def campaign_remove_offer(request, pk, oid):
    campaign = get_object_or_404(Campaign, pk=pk)
    if campaign.status != CampaignStatus.DRAFT:
        return Response(
            {"_": "Can only remove offers from draft campaigns."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    offer = get_object_or_404(Offer, pk=oid, campaign=campaign)
    offer.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
@permission_classes([AllowAny])
def campaign_transition(request, pk, action):
    campaign = get_object_or_404(Campaign, pk=pk)
    expected_version = request.data.get("expected_version")
    try:
        updated = transition_campaign(campaign, action, expected_version=expected_version)
    except TransitionError as e:
        return Response(e.errors, status=status.HTTP_400_BAD_REQUEST)
    detail = CampaignDetailSerializer(updated)
    return Response(detail.data)


@api_view(["GET"])
@permission_classes([AllowAny])
def campaign_distribution(request, pk):
    campaign = get_object_or_404(Campaign, pk=pk)
    if campaign.status != CampaignStatus.LIVE:
        return Response(
            {"_": "Distribution is only available for live campaigns."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    shopper_path = reverse("shopper-campaign-view", args=[campaign.public_token])
    url = request.build_absolute_uri(shopper_path)
    qr_svg = generate_qr_svg(url)
    return Response({"url": url, "qr_svg": qr_svg})


@api_view(["GET"])
@permission_classes([AllowAny])
def offer_schemas(request):
    from ..utils.validators import build_client_schemas  # noqa: PLC0415

    # Returns {offer_type: {field_name: input_type}} so the client can
    # render the correct <input type="…"> without any hardcoding.
    return Response(build_client_schemas())
