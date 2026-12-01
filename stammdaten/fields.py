"""Listenfeld für Geschmack, Terpene, Quellen, Phasen usw.

Gespeichert wird eine JSON-Liste (gut für die API). Im Admin bearbeitet man
die Werte als Text: ein Eintrag pro Zeile (oder z. B. "61×122" bei Maßen).
"""
import re

from django import forms
from django.db import models


class ListenFormField(forms.CharField):
    def __init__(self, *args, trenner="\n", typ=str, **kwargs):
        self.trenner = trenner
        self.typ = typ
        kwargs.pop("encoder", None)
        kwargs.pop("decoder", None)
        kwargs.pop("max_length", None)
        if trenner == "\n":
            kwargs.setdefault("widget", forms.Textarea(attrs={"rows": 3, "cols": 80}))
            kwargs.setdefault("help_text", "Ein Eintrag pro Zeile.")
        else:
            kwargs.setdefault("help_text", f"Werte mit „{trenner}“ trennen.")
        super().__init__(*args, **kwargs)

    def prepare_value(self, value):
        if isinstance(value, (list, tuple)):
            return self.trenner.join(str(v) for v in value)
        return value or ""

    def to_python(self, value):
        if isinstance(value, list):
            return value
        text = super().to_python(value) or ""
        teile = [t.strip() for t in re.split(r"[\n|×xX*]" if self.typ is not str else r"[\n|]", text)]
        teile = [t for t in teile if t]
        try:
            return [self.typ(t.replace(",", ".")) if self.typ is not str else t for t in teile]
        except ValueError:
            raise forms.ValidationError("Bitte nur Zahlen eingeben, z. B. 61×122.")


class ListenFeld(models.JSONField):
    """JSON-Liste mit einfachem Text-Formular im Admin."""

    def __init__(self, *args, trenner="\n", typ=str, **kwargs):
        self.trenner = trenner
        self.typ = typ
        kwargs.setdefault("default", list)
        kwargs.setdefault("blank", True)
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        path = "stammdaten.fields.ListenFeld"
        if self.trenner != "\n":
            kwargs["trenner"] = self.trenner
        if self.typ is not str:
            kwargs["typ"] = self.typ
        return name, path, args, kwargs

    def formfield(self, **kwargs):
        defaults = {"form_class": ListenFormField, "trenner": self.trenner, "typ": self.typ}
        defaults.update(kwargs)
        return models.Field.formfield(self, **defaults)
