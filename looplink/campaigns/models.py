import uuid

from django.db import models

from .utils.enums import CampaignStatus, OfferType


class Campaign(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=CampaignStatus.choices,
        default=CampaignStatus.DRAFT,
        db_index=True,
    )
    public_token = models.UUIDField(
        default=uuid.uuid4, editable=False, unique=True, db_index=True
    )
    version = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.status})"


class Offer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(
        Campaign, related_name="offers", on_delete=models.CASCADE
    )
    type = models.CharField(max_length=32, choices=OfferType.choices)
    position = models.PositiveIntegerField(default=0)
    params = models.JSONField(default=dict)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.type} @ {self.campaign.name}"


class Enrollment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(
        Campaign, related_name="enrollments", on_delete=models.CASCADE
    )
    identity_type = models.CharField(
        max_length=8, choices=[("email", "email"), ("phone", "phone")]
    )
    identity_raw = models.CharField(max_length=255)
    identity_norm = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "identity_norm"],
                name="uniq_enrollment_per_campaign_identity",
            )
        ]
        indexes = [
            models.Index(fields=["campaign", "identity_norm"])
        ]

    def __str__(self):
        return f"{self.identity_type}:{self.identity_norm} @ {self.campaign.name}"
