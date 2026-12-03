from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from stammdaten.models import Abluft, Duenger, Duengeschema, Lampe, Sorte, Zelt

from .models import DuengerGabe, Ernte, Grow, Pflanze, RosinPressung, TagebuchEintrag, foto_pruefen


class BootstrapMixin:
    """Setzt die Bootstrap-Klassen an alle Felder."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            w = f.widget
            if isinstance(w, (forms.CheckboxInput,)):
                w.attrs.setdefault("class", "form-check-input")
            elif isinstance(w, forms.CheckboxSelectMultiple):
                pass
            elif isinstance(w, forms.Select):
                w.attrs.setdefault("class", "form-select")
            else:
                w.attrs.setdefault("class", "form-control")


class RegistrierenForm(BootstrapMixin, UserCreationForm):
    email = forms.EmailField(label="E-Mail", help_text="Für „Passwort vergessen“.")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email")


def aktive(model):
    return model.objects.filter(aktiv=True).select_related("hersteller").order_by("hersteller__name", "name")


class ZeltForm(BootstrapMixin, forms.ModelForm):
    """Schritt 1: Zelt aus den Stammdaten oder eigene Maße, dazu optional Lampe, Abluft, Düngeschema."""

    QUELLE = (("stammdaten", "Zelt aus der Liste wählen"), ("eigen", "Eigene Maße eingeben"))
    quelle = forms.ChoiceField(choices=QUELLE, widget=forms.RadioSelect, initial="stammdaten", label="Zelt")

    class Meta:
        model = Grow
        fields = ("name", "quelle", "zelt", "zelt_hersteller", "zelt_breite_cm", "zelt_tiefe_cm", "zelt_hoehe_cm",
                  "lampe", "abluft", "duengeschema", "substrat", "geplanter_start")
        widgets = {"geplanter_start": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        labels = {"zelt": "Zelt", "zelt_hersteller": "Hersteller (optional)", "lampe": "Lampe (optional)",
                  "abluft": "Abluft (optional)", "duengeschema": "Düngeschema (optional)",
                  "substrat": "Substrat (optional)", "geplanter_start": "Geplanter Start (optional)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["quelle"].widget.attrs = {"class": "form-check-input"}
        self.fields["zelt"].queryset = aktive(Zelt)
        self.fields["lampe"].queryset = aktive(Lampe)
        self.fields["abluft"].queryset = aktive(Abluft)
        self.fields["duengeschema"].queryset = Duengeschema.objects.filter(aktiv=True).order_by("name")
        self.fields["zelt"].label_from_instance = lambda z: f"{z} ({z.breite_cm}×{z.tiefe_cm}×{z.hoehe_cm} cm)"
        self.fields["lampe"].label_from_instance = lambda l: f"{l} ({l.leistung_w} W)"
        self.fields["zelt_hoehe_cm"].label = "Höhe (cm)"
        self.fields["name"].initial = self.fields["name"].initial or f"Grow {timezone.localdate():%m/%Y}"
        if self.instance.pk and not self.instance.zelt_id and self.instance.zelt_hoehe_cm:
            self.initial["quelle"] = "eigen"

    def clean(self):
        daten = super().clean()
        if daten.get("quelle") == "stammdaten":
            if not daten.get("zelt"):
                self.add_error("zelt", "Bitte ein Zelt wählen oder „Eigene Maße eingeben“ anklicken.")
            for f in ("zelt_hersteller", "zelt_breite_cm", "zelt_tiefe_cm", "zelt_hoehe_cm"):
                daten[f] = "" if f == "zelt_hersteller" else None
        else:
            daten["zelt"] = None
            if not daten.get("zelt_hoehe_cm"):
                self.add_error("zelt_hoehe_cm", "Die Höhe des Zelts brauchen wir für die Höhenprüfung.")
        return daten


class ToepfeForm(BootstrapMixin, forms.Form):
    anzahl = forms.IntegerField(label="Anzahl", min_value=1, max_value=50, initial=1)
    topf_liter = forms.FloatField(label="Liter pro Topf", min_value=0.1, max_value=500)
    topf_hoehe_cm = forms.IntegerField(label="Topfhöhe in cm (optional)", min_value=1, max_value=200,
                                       required=False, help_text="Leer = wir schätzen sie aus den Litern.")


class PflanzeForm(BootstrapMixin, forms.ModelForm):
    """Schritt 3: Sorte je Topf (Samenbank wird im Browser gefiltert)."""

    class Meta:
        model = Pflanze
        fields = ("bezeichnung", "topf_liter", "topf_hoehe_cm", "sorte", "sorte_freitext", "autoflower",
                  "wachstum_wochen_geplant")
        widgets = {"autoflower": forms.NullBooleanSelect()}
        labels = {"sorte_freitext": "oder eigene Sorte / Klon", "autoflower": "Autoflower?",
                  "wachstum_wochen_geplant": "Wachstum (Wochen)", "topf_liter": "Liter",
                  "topf_hoehe_cm": "Topfhöhe (cm)", "bezeichnung": "Bezeichnung"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sorte"].queryset = Sorte.objects.filter(aktiv=True).select_related("hersteller")
        self.fields["sorte"].label_from_instance = lambda s: s.name
        self.fields["autoflower"].widget.attrs["class"] = "form-select"

    def clean(self):
        daten = super().clean()
        if daten.get("sorte"):
            daten["sorte_freitext"] = ""
            daten["autoflower"] = None
        return daten


PflanzenFormSet = forms.modelformset_factory(Pflanze, form=PflanzeForm, extra=0, can_delete=True)


class EintragForm(BootstrapMixin, forms.ModelForm):
    massnahmen = forms.MultipleChoiceField(choices=TagebuchEintrag.Massnahme.choices, required=False,
                                           widget=forms.CheckboxSelectMultiple, label="Maßnahmen")

    class Meta:
        model = TagebuchEintrag
        fields = ("pflanze", "zeitpunkt", "phase", "hoehe_cm", "massnahmen", "temperatur_c", "luftfeuchte_prozent",
                  "licht_h", "lampe_dimmung_prozent", "lampe_abstand_cm", "wasser_l", "ph", "ec_ms_cm", "notiz")
        widgets = {"zeitpunkt": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
                   "notiz": forms.Textarea(attrs={"rows": 3})}
        labels = {"pflanze": "Für", "phase": "Phase (falls gewechselt)", "ph": "pH"}

    def __init__(self, *args, grow, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["pflanze"].queryset = grow.pflanzen.select_related("sorte")
        self.fields["pflanze"].empty_label = "Ganzes Zelt"
        self.fields["pflanze"].required = False
        if not self.instance.pk:
            self.initial.setdefault("zeitpunkt", timezone.localtime().strftime("%Y-%m-%dT%H:%M"))


class DuengerGabeForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = DuengerGabe
        fields = ("duenger", "duenger_freitext", "menge", "einheit")
        labels = {"duenger_freitext": "oder eigener Dünger"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["duenger"].queryset = aktive(Duenger)
        self.fields["duenger"].required = False
        self.fields["menge"].required = False

    def clean(self):
        daten = super().clean()
        if (daten.get("duenger") or daten.get("duenger_freitext")) and daten.get("menge") is None:
            self.add_error("menge", "Bitte die Menge angeben.")
        return daten


DuengerFormSet = forms.inlineformset_factory(TagebuchEintrag, DuengerGabe, form=DuengerGabeForm, extra=3,
                                             can_delete=True)


class MehrereDateien(forms.ClearableFileInput):
    allow_multiple_selected = True


class FotosFeld(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MehrereDateien(attrs={"accept": "image/*", "multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, daten, initial=None):
        einzeln = super().clean
        if isinstance(daten, (list, tuple)):
            return [einzeln(d, initial) for d in daten if d]
        return [einzeln(daten, initial)] if daten else []


class FotosForm(forms.Form):
    fotos = FotosFeld(required=False, label="Fotos hinzufügen")

    def clean_fotos(self):
        dateien = self.cleaned_data["fotos"]
        for d in dateien:
            foto_pruefen(d)
            forms.ImageField().clean(d)  # ist es wirklich ein Bild?
        return dateien


class ErnteForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Ernte
        fields = ("geerntet_am", "nassgewicht_g", "trockengewicht_g", "trocken_am", "notiz")
        widgets = {"geerntet_am": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "trocken_am": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "notiz": forms.Textarea(attrs={"rows": 2})}


class RosinForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = RosinPressung
        fields = ("datum", "material", "einsatz_g", "ausbeute_g", "temperatur_c", "dauer_s", "bewertung", "notiz")
        widgets = {"datum": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "bewertung": forms.NumberInput(attrs={"type": "range", "min": 1, "max": 10, "class": "form-range"}),
                   "notiz": forms.Textarea(attrs={"rows": 2})}
