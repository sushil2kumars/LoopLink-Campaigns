from django.db import models


class CampaignStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SCHEDULED = "scheduled", "Scheduled"
    LIVE = "live", "Live"
    ENDED = "ended", "Ended"


class OfferType(models.TextChoices):
    PRODUCT_PERCENT_DISCOUNT = "PRODUCT_PERCENT_DISCOUNT", "Product % Discount"
    CART_FIXED_DISCOUNT = "CART_FIXED_DISCOUNT", "Cart Fixed Discount"
    STICKER_EARN = "STICKER_EARN", "Sticker Earn"
