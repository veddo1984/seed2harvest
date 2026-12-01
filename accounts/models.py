from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Eigenes User-Modell, damit später Profilfelder (Forum, App) ergänzt werden können."""

    anzeigename = models.CharField("Anzeigename", max_length=50, blank=True,
                                   help_text="Name im Forum. Leer = Benutzername.")
    bio = models.TextField("Über mich", blank=True)

    class Meta(AbstractUser.Meta):
        verbose_name = "Benutzer"
        verbose_name_plural = "Benutzer"

    def __str__(self):
        return self.anzeigename or self.username
