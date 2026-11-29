import secrets
import string

from django.conf import settings
from django.db import models

# Simboli, no kuriem veido uzaicinājuma kodu (lielie burti un cipari)
CODE_ALPHABET = string.ascii_uppercase + string.digits


def generate_invite_code(length: int = 8) -> str:
    """Ģenerē nejaušu uzaicinājuma kodu, izmantojot drošu nejaušo skaitļu ģeneratoru."""
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


class Group(models.Model):
    """Lietotāju grupa, kas kopā plāno aktivitātes."""

    name = models.CharField("nosaukums", max_length=100)
    invite_code = models.CharField(
        max_length=8, unique=True, default=generate_invite_code, editable=False
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_groups",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="Membership",
        related_name="member_groups",
    )

    def __str__(self) -> str:
        return self.name


class Membership(models.Model):
    """Lietotāja dalība grupā ar noteiktu lomu."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Administrators"
        MEMBER = "member", "Dalībnieks"

    group = models.ForeignKey(
        Group, on_delete=models.CASCADE, related_name="memberships"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Lietotājs grupā var būt tikai vienu reizi
        constraints = [
            models.UniqueConstraint(fields=["user", "group"], name="unique_membership")
        ]

    def __str__(self) -> str:
        return f"{self.user} - {self.group} ({self.role})"