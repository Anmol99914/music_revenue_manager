from django.db import models

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator

# Create your models here.


class Expense(models.Model):
    class Category(models.TextChoices):
        PRODUCTION = "production", "Production"
        MIXING = "mixing", "Mixing"
        MASTERING = "mastering", "Mastering"
        PROMOTION = "promotion", "Promotion"
        DISTRIBUTION = "distribution", "Distribution"
        OTHER = "other", "Other"

    workspace = models.ForeignKey(
        "workspaces.Workspace", on_delete=models.CASCADE, related_name="expenses"
    )
    # Optional link; PROTECT so a release with expenses can't be deleted by accident
    release = models.ForeignKey(
        "releases.Release", on_delete=models.PROTECT,
        null=True, blank=True, related_name="expenses",
    )
    category = models.CharField(max_length=20, choices=Category.choices)
    description = models.CharField(max_length=200)
    payee = models.CharField(max_length=150, blank=True)
    amount = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    expense_date = models.DateField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-expense_date", "-created_at"]

    def __str__(self):
        return f"{self.description} (NPR {self.amount})"