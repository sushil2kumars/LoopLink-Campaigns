from django.http import Http404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from ..models import Campaign
from ..serializers.public import (
    PublicCampaignSerializer,
    PublicEnrollInputSerializer,
)
from ..services import TransitionError, enroll


@api_view(["GET"])
@permission_classes([AllowAny])
def public_campaign_view(request, public_token):
    campaign = Campaign.objects.filter(public_token=public_token).first()
    if campaign is None:
        raise Http404("This campaign link is not valid.")

    serializer = PublicCampaignSerializer(campaign)
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([AllowAny])
def public_enroll(request, public_token):
    campaign = Campaign.objects.filter(public_token=public_token).first()
    if campaign is None:
        raise Http404("This campaign link is not valid.")

    input_ser = PublicEnrollInputSerializer(data=request.data)
    input_ser.is_valid(raise_exception=True)

    try:
        enrollment, created = enroll(campaign, input_ser.validated_data["identity"])
    except TransitionError as e:
        return Response(e.errors, status=status.HTTP_400_BAD_REQUEST)

    preview = (
        enrollment.identity_raw[:3] + "..." + enrollment.identity_raw[-4:]
        if len(enrollment.identity_raw) > 7
        else enrollment.identity_raw
    )
    return Response(
        {
            "created": created,
            "identity_type": enrollment.identity_type,
            "identity_preview": preview,
            "message": "You're in!" if created else "Welcome back - you're already enrolled",
        }
    )
