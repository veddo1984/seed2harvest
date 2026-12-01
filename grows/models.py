"""Grow-Planung und Grow-Tagebuch.

Ein Grow ist ein Durchgang in einem Zelt. Jeder Topf ist eine Pflanze mit einer Sorte.
Die Analyse (siehe analyse.py) erzeugt Hinweise, die der User bestätigt, bevor der Grow startet.
"""
import math
from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from stammdaten.models import Abluft, Duenger, Duengeschema, Lampe, Sorte, Zelt


class Zeitstempel(models.Model):
    erstellt_am = models.DateTimeField("erstellt am", auto_now_add=True)
    geaendert_am = models.DateTimeField("geändert am", auto_now=True)

    class Meta:
        abstract = True


class Grow(Zeitstempel):
    class Status(models.TextChoices):
        PLANUNG = "planung", "Planung"
        AKTIV = "aktiv", "Aktiv"
        TROCKNUNG = "trocknung", "Trocknung"
        ABGESCHLOSSEN = "abgeschlossen", "Abgeschlossen"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="grows")
    name = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANUNG)

    zelt = models.ForeignKey(Zelt, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                             help_text="Zelt aus den Stammdaten. Leer = eigene Maße.")
    zelt_hersteller = models.CharField("Zelt-Hersteller (eigene Angabe)", max_length=100, blank=True)
    zelt_breite_cm = models.PositiveSmallIntegerField("Breite (cm)", null=True, blank=True)
    zelt_tiefe_cm = models.PositiveSmallIntegerField("Tiefe (cm)", null=True, blank=True)
    zelt_hoehe_cm = models.PositiveSmallIntegerField("Höhe (cm)", null=True, blank=True,
                                                     validators=[MinValueValidator(40), MaxValueValidator(400)])
    lampe = models.ForeignKey(Lampe, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    abluft = models.ForeignKey(Abluft, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    duengeschema = models.ForeignKey(Duengeschema, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="+", verbose_name="Düngeschema")
    substrat = models.CharField(max_length=40, blank=True, help_text="z. B. Erde, Coco, Hydro")

    geplanter_start = models.DateField("geplanter Start", null=True, blank=True)
    gestartet_am = models.DateField("gestartet am", null=True, blank=True)
    abgeschlossen_am = models.DateField("abgeschlossen am", null=True, blank=True)
    analysiert_am = models.DateTimeField("zuletzt analysiert", null=True, blank=True)
    notiz = models.TextField(blank=True)

    class Meta:
        verbose_name = "Grow"
        verbose_name_plural = "Grows"
        ordering = ["-erstellt_am"]

    def __str__(self):
        return self.name

    # --- Zeltmaße: Stammdaten-Zelt hat Vorrang, sonst eigene Angaben
    @property
    def breite_cm(self):
        return self.zelt.breite_cm if self.zelt else self.zelt_breite_cm

    @property
    def tiefe_cm(self):
        return self.zelt.tiefe_cm if self.zelt else self.zelt_tiefe_cm

    @property
    def hoehe_cm(self):
        return self.zelt.hoehe_cm if self.zelt else self.zelt_hoehe_cm

    @property
    def zelt_bezeichnung(self):
        if self.zelt:
            return str(self.zelt)
        masse = "×".join(str(m) for m in (self.zelt_breite_cm, self.zelt_tiefe_cm, self.zelt_hoehe_cm) if m)
        return " ".join(t for t in (self.zelt_hersteller or "Eigenes Zelt", masse and f"{masse} cm") if t)

    @property
    def startdatum(self):
        return self.gestartet_am or self.geplanter_start or timezone.localdate()

    @property
    def tag(self):
        """Tag des Grows (Starttag = Tag 1), nur bei gestarteten Grows."""
        if not self.gestartet_am:
            return None
        return (timezone.localdate() - self.gestartet_am).days + 1

    @property
    def woche(self):
        return (self.tag - 1) // 7 + 1 if self.tag else None

    @property
    def offene_warnungen(self):
        return self.hinweise.filter(schwere=GrowHinweis.Schwere.WARNUNG, bestaetigt_am__isnull=True)

    @property
    def kann_starten(self):
        return (self.status == self.Status.PLANUNG and self.hoehe_cm and self.pflanzen.exists()
                and self.analysiert_am is not None and not self.offene_warnungen.exists())

    def status_aktualisieren(self):
        """Wechselt nach der letzten Ernte auf Trocknung, nach dem letzten Trockengewicht auf Abgeschlossen."""
        if self.status not in (self.Status.AKTIV, self.Status.TROCKNUNG):
            return
        pflanzen = list(self.pflanzen.select_related("ernte"))
        if not pflanzen:
            return
        ernten = [getattr(p, "ernte", None) for p in pflanzen]
        if all(e and e.trockengewicht_g is not None for e in ernten):
            self.status = self.Status.ABGESCHLOSSEN
            self.abgeschlossen_am = self.abgeschlossen_am or timezone.localdate()
        elif all(ernten):
            self.status = self.Status.TROCKNUNG
        else:
            self.status = self.Status.AKTIV
        self.save(update_fields=["status", "abgeschlossen_am", "geaendert_am"])


class Pflanze(Zeitstempel):
    class Phase(models.TextChoices):
        KEIMUNG = "keimung", "Keimung"
        SAEMLING = "saemling", "Sämling"
        WACHSTUM = "wachstum", "Wachstum"
        BLUETE = "bluete", "Blüte"
        SPUELEN = "spuelen", "Spülen"
        GEERNTET = "geerntet", "Geerntet"

    grow = models.ForeignKey(Grow, on_delete=models.CASCADE, related_name="pflanzen")
    nummer = models.PositiveSmallIntegerField(default=1)
    bezeichnung = models.CharField(max_length=60, blank=True, help_text="z. B. „links hinten“")
    topf_liter = models.FloatField("Topf (Liter)", validators=[MinValueValidator(0.1), MaxValueValidator(500)])
    topf_hoehe_cm = models.PositiveSmallIntegerField("Topfhöhe (cm)", null=True, blank=True,
                                                     help_text="Optional. Leer = aus den Litern geschätzt.")
    sorte = models.ForeignKey(Sorte, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    sorte_freitext = models.CharField("eigene Sorte", max_length=100, blank=True,
                                      help_text="Für Sorten oder Klone, die nicht in den Stammdaten sind.")
    autoflower = models.BooleanField(null=True, blank=True,
                                     help_text="Nur für eigene Sorten. Bei Stammdaten-Sorten kommt es aus der Sorte.")
    wachstum_wochen_geplant = models.PositiveSmallIntegerField(
        "geplante Wachstumsphase (Wochen)", default=4, validators=[MaxValueValidator(52)],
        help_text="Nur für photoperiodische Sorten.")
    phase = models.CharField(max_length=20, choices=Phase.choices, default=Phase.KEIMUNG)
    keimung_am = models.DateField("Keimung am", null=True, blank=True)
    bluete_ab = models.DateField("Blüte ab", null=True, blank=True)
    geerntet_am = models.DateField("geerntet am", null=True, blank=True)

    class Meta:
        verbose_name = "Pflanze"
        verbose_name_plural = "Pflanzen"
        ordering = ["grow", "nummer"]

    def __str__(self):
        return f"#{self.nummer} {self.sorte_name}"

    @property
    def sorte_name(self):
        if self.sorte:
            return self.sorte.name
        return self.sorte_freitext or "ohne Sorte"

    @property
    def ist_auto(self):
        return self.sorte.auto if self.sorte else bool(self.autoflower)

    @property
    def topf_hoehe_geschaetzt(self):
        return self.topf_hoehe_cm is None

    @property
    def topf_hoehe(self):
        """Topfhöhe in cm: Angabe des Users, sonst grob aus dem Volumen geschätzt."""
        if self.topf_hoehe_cm:
            return self.topf_hoehe_cm
        return topfhoehe_schaetzen(self.topf_liter)

    @property
    def letzte_hoehe(self):
        e = self.eintraege.filter(hoehe_cm__isnull=False).order_by("-zeitpunkt").first()
        return e.hoehe_cm if e else None

    @property
    def letztes_foto(self):
        return EintragFoto.objects.filter(eintrag__pflanze=self).order_by("-eintrag__zeitpunkt", "-id").first()


def topfhoehe_schaetzen(liter):
    """Grobe Schätzung der Topfhöhe aus dem Volumen (gängige Rund- und Stofftöpfe)."""
    for grenze, cm in ((7, 20), (11, 25), (18, 30)):
        if liter <= grenze:
            return cm
    return 35


def topfflaeche_m2(liter):
    """Grundfläche eines Topfs, grob als Zylinder mit geschätzter Höhe."""
    h = topfhoehe_schaetzen(liter) / 100
    r = math.sqrt((liter / 1000) / (math.pi * h))
    return (2 * r) ** 2  # quadratischer Platzbedarf


class GrowHinweis(models.Model):
    class Schwere(models.TextChoices):
        INFO = "info", "Info"
        WARNUNG = "warnung", "Warnung"

    grow = models.ForeignKey(Grow, on_delete=models.CASCADE, related_name="hinweise")
    regel = models.CharField(max_length=40)
    schluessel = models.CharField(max_length=200, help_text="Regel + betroffene Pflanzen; gleich bleibende "
                                  "Hinweise behalten so ihre Bestätigung.")
    schwere = models.CharField(max_length=10, choices=Schwere.choices)
    titel = models.CharField(max_length=200)
    text = models.TextField()
    pflanzen = models.ManyToManyField(Pflanze, blank=True, related_name="hinweise")
    werte = models.JSONField(default=dict, blank=True)
    erstellt_am = models.DateTimeField(auto_now_add=True)
    bestaetigt_am = models.DateTimeField("zur Kenntnis genommen am", null=True, blank=True)

    class Meta:
        verbose_name = "Hinweis"
        verbose_name_plural = "Hinweise"
        ordering = ["grow", "-schwere", "id"]  # Warnungen vor Infos
        constraints = [models.UniqueConstraint(fields=["grow", "schluessel"], name="hinweis_eindeutig")]

    def __str__(self):
        return self.titel

    @property
    def bestaetigt(self):
        return self.bestaetigt_am is not None


class TagebuchEintrag(Zeitstempel):
    class Massnahme(models.TextChoices):
        TOPPEN = "toppen", "Toppen"
        FIMMEN = "fimmen", "FIMmen"
        LST = "lst", "LST (Herunterbinden)"
        ENTLAUBEN = "entlauben", "Entlauben"
        UMTOPFEN = "umtopfen", "Umtopfen"
        SCROG = "scrog", "ScrOG-Netz"
        BLUETE_EINLEITEN = "bluete", "Blüte eingeleitet (12/12)"
        SPUELEN = "spuelen", "Spülen"
        SONSTIGES = "sonstiges", "Sonstiges"

    grow = models.ForeignKey(Grow, on_delete=models.CASCADE, related_name="eintraege")
    pflanze = models.ForeignKey(Pflanze, on_delete=models.CASCADE, null=True, blank=True, related_name="eintraege",
                                help_text="Leer = Eintrag für das ganze Zelt.")
    zeitpunkt = models.DateTimeField(default=timezone.now)
    phase = models.CharField(max_length=20, choices=Pflanze.Phase.choices, blank=True)

    hoehe_cm = models.FloatField("Höhe (cm)", null=True, blank=True, validators=[MinValueValidator(0)])
    temperatur_c = models.FloatField("Temperatur (°C)", null=True, blank=True)
    luftfeuchte_prozent = models.FloatField("Luftfeuchte (%)", null=True, blank=True,
                                            validators=[MinValueValidator(0), MaxValueValidator(100)])
    ph = models.FloatField("pH", null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(14)])
    ec_ms_cm = models.FloatField("EC (mS/cm)", null=True, blank=True, validators=[MinValueValidator(0)])
    wasser_l = models.FloatField("Gießmenge (L)", null=True, blank=True, validators=[MinValueValidator(0)])
    licht_h = models.PositiveSmallIntegerField("Licht (h/Tag)", null=True, blank=True,
                                               validators=[MaxValueValidator(24)])
    lampe_dimmung_prozent = models.PositiveSmallIntegerField("Dimmung (%)", null=True, blank=True,
                                                             validators=[MaxValueValidator(100)])
    lampe_abstand_cm = models.PositiveSmallIntegerField("Lampenabstand (cm)", null=True, blank=True)
    massnahmen = models.JSONField("Maßnahmen", default=list, blank=True)
    notiz = models.TextField(blank=True)

    class Meta:
        verbose_name = "Tagebuch-Eintrag"
        verbose_name_plural = "Tagebuch-Einträge"
        ordering = ["-zeitpunkt", "-id"]

    def __str__(self):
        ziel = self.pflanze or "Zelt"
        return f"{timezone.localtime(self.zeitpunkt):%d.%m.%Y} – {ziel}"

    @property
    def vpd_kpa(self):
        """Dampfdruckdefizit aus Temperatur und Luftfeuchte (Blatttemperatur = Lufttemperatur)."""
        if self.temperatur_c is None or self.luftfeuchte_prozent is None:
            return None
        svp = 0.6108 * math.exp(17.27 * self.temperatur_c / (self.temperatur_c + 237.3))
        return round(svp * (1 - self.luftfeuchte_prozent / 100), 2)

    @property
    def tag(self):
        if not self.grow.gestartet_am:
            return None
        return (timezone.localtime(self.zeitpunkt).date() - self.grow.gestartet_am).days + 1

    @property
    def massnahmen_text(self):
        namen = dict(self.Massnahme.choices)
        return ", ".join(namen.get(m, m) for m in self.massnahmen)


def foto_pfad(instance, dateiname):
    endung = dateiname.rsplit(".", 1)[-1].lower() if "." in dateiname else "jpg"
    return f"grows/{instance.eintrag.grow_id}/{timezone.now():%Y%m%d%H%M%S%f}.{endung}"


def foto_pruefen(datei):
    from django.core.exceptions import ValidationError
    max_mb = getattr(settings, "FOTO_MAX_MB", 10)
    if datei.size > max_mb * 1024 * 1024:
        raise ValidationError(f"Das Foto ist größer als {max_mb} MB.")


def foto_verkleinern(datei):
    """Dreht das Foto nach EXIF richtig und verkleinert es auf FOTO_MAX_PIXEL (längere Seite)."""
    from io import BytesIO

    from django.core.files.uploadedfile import InMemoryUploadedFile
    from PIL import Image, ImageOps

    max_px = getattr(settings, "FOTO_MAX_PIXEL", 2000)
    datei.seek(0)
    bild = Image.open(datei)
    bild = ImageOps.exif_transpose(bild)
    if max(bild.size) <= max_px and getattr(datei, "content_type", "") == "image/jpeg":
        datei.seek(0)
        return datei
    bild.thumbnail((max_px, max_px))
    if bild.mode not in ("RGB", "L"):
        bild = bild.convert("RGB")
    puffer = BytesIO()
    bild.save(puffer, "JPEG", quality=85)
    name = datei.name.rsplit(".", 1)[0] + ".jpg"
    return InMemoryUploadedFile(puffer, "bild", name, "image/jpeg", puffer.tell(), None)


class EintragFoto(models.Model):
    eintrag = models.ForeignKey(TagebuchEintrag, on_delete=models.CASCADE, related_name="fotos")
    bild = models.ImageField(upload_to=foto_pfad, validators=[foto_pruefen])
    beschreibung = models.CharField(max_length=200, blank=True)
    hochgeladen_am = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Foto"
        verbose_name_plural = "Fotos"
        ordering = ["id"]

    def __str__(self):
        return self.beschreibung or self.bild.name

    def save(self, *args, **kwargs):
        if self.bild and not self.bild._committed:
            self.bild = foto_verkleinern(self.bild.file)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        bild = self.bild
        super().delete(*args, **kwargs)
        if bild:
            bild.storage.delete(bild.name)


class DuengerGabe(models.Model):
    eintrag = models.ForeignKey(TagebuchEintrag, on_delete=models.CASCADE, related_name="duengergaben")
    duenger = models.ForeignKey(Duenger, on_delete=models.PROTECT, null=True, blank=True, related_name="+",
                                verbose_name="Dünger")
    duenger_freitext = models.CharField("Dünger (eigene Angabe)", max_length=100, blank=True)
    menge = models.FloatField(validators=[MinValueValidator(0)])
    einheit = models.CharField(max_length=20, default="ml/l")

    class Meta:
        verbose_name = "Düngergabe"
        verbose_name_plural = "Düngergaben"
        ordering = ["id"]

    def __str__(self):
        return f"{self.duenger_name}: {self.menge:g} {self.einheit}"

    @property
    def duenger_name(self):
        return self.duenger.name if self.duenger else self.duenger_freitext


class Ernte(Zeitstempel):
    pflanze = models.OneToOneField(Pflanze, on_delete=models.CASCADE, related_name="ernte")
    geerntet_am = models.DateField("geerntet am", default=timezone.localdate)
    nassgewicht_g = models.FloatField("Nassgewicht (g)", null=True, blank=True, validators=[MinValueValidator(0)])
    trockengewicht_g = models.FloatField("Trockengewicht (g)", null=True, blank=True,
                                         validators=[MinValueValidator(0)])
    trocken_am = models.DateField("trocken am", null=True, blank=True)
    notiz = models.TextField(blank=True)

    class Meta:
        verbose_name = "Ernte"
        verbose_name_plural = "Ernten"

    def __str__(self):
        return f"Ernte {self.pflanze}"

    @property
    def trocknungsverlust_prozent(self):
        if self.nassgewicht_g and self.trockengewicht_g is not None:
            return round((1 - self.trockengewicht_g / self.nassgewicht_g) * 100, 1)
        return None

    @property
    def gramm_pro_liter(self):
        if self.trockengewicht_g is None:
            return None
        return round(self.trockengewicht_g / self.pflanze.topf_liter, 1)

    @property
    def gramm_pro_watt(self):
        """Ertrag des ganzen Grows pro Watt Lampenleistung; nur sinnvoll, wenn eine Lampe gewählt ist."""
        lampe = self.pflanze.grow.lampe
        if self.trockengewicht_g is None or not lampe or not lampe.leistung_w:
            return None
        return round(self.trockengewicht_g / lampe.leistung_w, 2)

    @property
    def trocknungsdauer_tage(self):
        if self.trocken_am:
            return (self.trocken_am - self.geerntet_am).days
        return None


class RosinPressung(Zeitstempel):
    class Material(models.TextChoices):
        BLUETE = "bluete", "Blüte"
        TRIM = "trim", "Trim / Blätter"
        HASH = "hash", "Hash / Dry Sift"

    pflanze = models.ForeignKey(Pflanze, on_delete=models.CASCADE, related_name="rosin_pressungen")
    datum = models.DateField(default=timezone.localdate)
    material = models.CharField(max_length=10, choices=Material.choices, default=Material.BLUETE)
    einsatz_g = models.FloatField("Einsatz (g)", validators=[MinValueValidator(0.01)])
    ausbeute_g = models.FloatField("Ausbeute (g)", validators=[MinValueValidator(0)])
    temperatur_c = models.PositiveSmallIntegerField("Temperatur (°C)", null=True, blank=True)
    dauer_s = models.PositiveSmallIntegerField("Pressdauer (s)", null=True, blank=True)
    bewertung = models.PositiveSmallIntegerField(
        "Rosin-Tauglichkeit (1–10)", validators=[MinValueValidator(1), MaxValueValidator(10)])
    notiz = models.TextField(blank=True)

    class Meta:
        verbose_name = "Rosin-Pressung"
        verbose_name_plural = "Rosin-Pressungen"
        ordering = ["-datum", "-id"]

    def __str__(self):
        return f"Rosin {self.pflanze} {self.datum}"

    @property
    def ausbeute_prozent(self):
        return round(self.ausbeute_g / self.einsatz_g * 100, 1) if self.einsatz_g else None


def erntetag_schaetzen(pflanze, start, keimung_tage=7):
    """Voraussichtlicher Erntetag oder None, wenn die Dauer unbekannt ist."""
    sorte = pflanze.sorte
    if not sorte:
        return None
    dauer = sorte.dauer_tage_max or sorte.dauer_tage_min or sorte.bluetedauer_tage
    if not dauer:
        return None
    if sorte.auto:
        return start + timedelta(days=dauer)
    return start + timedelta(days=keimung_tage + 7 * pflanze.wachstum_wochen_geplant + dauer)
