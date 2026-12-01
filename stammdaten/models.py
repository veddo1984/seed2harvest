"""Stammdaten für Seed2Harvest: Sorten, Zelte, Lampen, Abluft, Dünger, Düngeschemata.

Die Feldnamen entsprechen den Dateien unter /stammdaten (siehe README.md dort),
damit JSON- und CSV-Dateien direkt importiert werden können. `slug` entspricht
der Spalte `id` in den Dateien.
"""
from django.db import models

from .fields import ListenFeld


class Zeitstempel(models.Model):
    erstellt_am = models.DateTimeField("erstellt am", auto_now_add=True)
    geaendert_am = models.DateTimeField("geändert am", auto_now=True)

    class Meta:
        abstract = True


class Hersteller(Zeitstempel):
    """Hersteller von Hardware und Dünger sowie Breeder (Samenbanken)."""

    name = models.CharField(max_length=100, unique=True)
    ist_breeder = models.BooleanField("Breeder (Samen)", default=False)
    website = models.URLField(blank=True)
    hinweis = models.TextField(blank=True)

    class Meta:
        verbose_name = "Hersteller / Breeder"
        verbose_name_plural = "Hersteller / Breeder"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Produkt(Zeitstempel):
    """Gemeinsame Felder aller Stammdaten-Einträge."""

    slug = models.SlugField("ID", max_length=80, unique=True,
                            help_text="Stabiler Schlüssel, z. B. „hersteller-modell“ (Spalte „id“ im CSV).")
    name = models.CharField(max_length=120)
    hersteller = models.ForeignKey(Hersteller, on_delete=models.PROTECT, related_name="+")
    aktiv = models.BooleanField(default=True, help_text="Inaktive Einträge sind in der App nicht auswählbar.")
    hinweis = models.TextField(blank=True)
    bild_url = models.URLField("Bild-URL", blank=True, max_length=500)
    bild_lizenz = models.CharField("Bild-Lizenz", max_length=200, blank=True)
    quellen = ListenFeld(help_text="URLs, eine pro Zeile.")

    class Meta:
        abstract = True
        ordering = ["hersteller__name", "name"]

    def __str__(self):
        return f"{self.hersteller} {self.name}"


# ---------------------------------------------------------------- Sorten

class Sorte(Produkt):
    hersteller = models.ForeignKey(Hersteller, on_delete=models.PROTECT, related_name="sorten",
                                   verbose_name="Breeder", limit_choices_to={"ist_breeder": True})
    auto = models.BooleanField("Autoflower", default=False)
    feminisiert = models.BooleanField(default=False)
    regulaer = models.BooleanField("regulär", default=False)
    nur_klon = models.BooleanField("nur als Klon", default=False)
    herkunft = models.CharField(max_length=40, blank=True, help_text="z. B. Indica, Sativa, Hybrid")
    bluetedauer_tage = models.PositiveSmallIntegerField("Blütedauer (Tage, Katalog)", null=True, blank=True)
    hat_details = models.BooleanField("Details gepflegt", default=False)

    genetik = models.CharField(max_length=200, blank=True, help_text="Kreuzung")
    dominanz = models.CharField(max_length=40, blank=True)
    indica_prozent = models.PositiveSmallIntegerField("Indica %", null=True, blank=True)
    sativa_prozent = models.PositiveSmallIntegerField("Sativa %", null=True, blank=True)
    dauer_tage_min = models.PositiveSmallIntegerField("Dauer min. (Tage)", null=True, blank=True)
    dauer_tage_max = models.PositiveSmallIntegerField("Dauer max. (Tage)", null=True, blank=True)
    dauer_bezug = models.CharField("Dauer bezieht sich auf", max_length=30, blank=True,
                                   help_text="„Blüte“ (Photoperiode) oder „Samen bis Ernte“ (Auto)")
    max_hoehe_indoor_cm = models.PositiveSmallIntegerField("max. Höhe indoor (cm)", null=True, blank=True)
    max_hoehe_outdoor_cm = models.PositiveSmallIntegerField("max. Höhe outdoor (cm)", null=True, blank=True)
    hoehe_hinweis = models.CharField("Höhe (Hinweis)", max_length=100, blank=True)
    hoehe_kategorie = models.CharField(
        "Höhenklasse", max_length=20, blank=True, choices=[
            ("klein", "klein"), ("mittel", "mittel"), ("mittel-hoch", "mittel-hoch"), ("hoch", "hoch")],
        help_text="Grobe Einordnung, wenn keine cm-Angabe vorliegt (Fallback für die Höhenwarnung).")
    ertrag_indoor_g_m2 = models.PositiveIntegerField("Ertrag indoor (g/m²)", null=True, blank=True)
    ertrag_outdoor_g_pflanze = models.PositiveIntegerField("Ertrag outdoor (g/Pflanze)", null=True, blank=True)
    thc_min_prozent = models.FloatField("THC min. %", null=True, blank=True)
    thc_max_prozent = models.FloatField("THC max. %", null=True, blank=True)
    geschmack = ListenFeld()
    terpene = ListenFeld()
    rosin_tauglichkeit = models.PositiveSmallIntegerField("Rosin-Tauglichkeit (1–10)", null=True, blank=True)
    rosin_ist_einschaetzung = models.BooleanField("Rosin-Wert ist Einschätzung", default=True)
    rosin_begruendung = models.TextField("Rosin-Begründung", blank=True)

    class Meta(Produkt.Meta):
        verbose_name = "Sorte"
        verbose_name_plural = "Sorten / Samen"


# ---------------------------------------------------------------- Hardware

class Zelt(Produkt):
    hersteller = models.ForeignKey(Hersteller, on_delete=models.PROTECT, related_name="zelte")
    serie = models.CharField(max_length=60, blank=True)
    modell = models.CharField(max_length=40, blank=True)
    breite_cm = models.PositiveSmallIntegerField("Breite (cm)")
    tiefe_cm = models.PositiveSmallIntegerField("Tiefe (cm)")
    hoehe_cm = models.PositiveSmallIntegerField("Höhe (cm)")
    grundflaeche_m2 = models.FloatField("Grundfläche (m²)", null=True, blank=True,
                                        help_text="Leer lassen, dann aus Breite × Tiefe berechnet.")
    breite_in = models.FloatField("Breite (Zoll)", null=True, blank=True)
    tiefe_in = models.FloatField("Tiefe (Zoll)", null=True, blank=True)
    hoehe_in = models.FloatField("Höhe (Zoll)", null=True, blank=True)
    material_aussen = models.CharField("Material außen", max_length=60, blank=True)
    material_innen = models.CharField("Material innen", max_length=60, blank=True)
    gestaenge = models.CharField("Gestänge", max_length=60, blank=True)
    max_last_kg = models.PositiveSmallIntegerField("max. Last (kg)", null=True, blank=True)
    zweikammer = models.BooleanField(default=False)

    class Meta(Produkt.Meta):
        verbose_name = "Zelt"
        verbose_name_plural = "Zelte"

    def save(self, *args, **kwargs):
        if self.grundflaeche_m2 is None and self.breite_cm and self.tiefe_cm:
            self.grundflaeche_m2 = round(self.breite_cm * self.tiefe_cm / 10000, 2)
        super().save(*args, **kwargs)


class Lampe(Produkt):
    hersteller = models.ForeignKey(Hersteller, on_delete=models.PROTECT, related_name="lampen")
    serie = models.CharField(max_length=60, blank=True)
    bauform = models.CharField(max_length=40, blank=True)
    leistung_w = models.PositiveIntegerField("Leistung (W)")
    ppf_umol_s = models.FloatField("PPF (µmol/s)", null=True, blank=True, help_text="Herstellerangabe")
    ppf_berechnet_umol_s = models.FloatField("PPF berechnet (µmol/s)", null=True, blank=True)
    effizienz_umol_j = models.FloatField("Effizienz (µmol/J)", null=True, blank=True)
    effizienz_bezug = models.CharField("Effizienz bezieht sich auf", max_length=40, blank=True)
    ppfd_max_umol_m2_s = models.PositiveIntegerField("PPFD max. (µmol/m²/s)", null=True, blank=True)
    ppfd_hinweis = models.CharField("PPFD-Hinweis", max_length=200, blank=True)
    abdeckung_bluete_cm = ListenFeld("Abdeckung Blüte (cm)", trenner="×", typ=int)
    abdeckung_bluete_m2 = models.FloatField("Abdeckung Blüte (m²)", null=True, blank=True)
    abdeckung_wachstum_cm = ListenFeld("Abdeckung Wachstum (cm)", trenner="×", typ=int)
    abdeckung_wachstum_m2 = models.FloatField("Abdeckung Wachstum (m²)", null=True, blank=True)
    abdeckung_hinweis = models.TextField("Abdeckung (Hinweis)", blank=True)
    dimmbar = models.BooleanField(null=True, blank=True)
    dimm_bereich = models.CharField("Dimmbereich", max_length=60, blank=True)
    dimm_hinweis = models.TextField("Dimm-Hinweis", blank=True)
    laenge_cm = models.FloatField("Länge (cm)", null=True, blank=True)
    breite_cm = models.FloatField("Breite (cm)", null=True, blank=True)
    hoehe_cm = models.FloatField("Höhe (cm)", null=True, blank=True)
    gewicht_kg = models.FloatField("Gewicht (kg)", null=True, blank=True)
    dioden = models.CharField(max_length=200, blank=True)
    lebensdauer_h = models.PositiveIntegerField("Lebensdauer (h)", null=True, blank=True)
    ip_schutz = models.CharField("IP-Schutz", max_length=10, blank=True)

    class Meta(Produkt.Meta):
        verbose_name = "Lampe"
        verbose_name_plural = "Lampen"


class Abluft(Produkt):
    """Abluft-Ventilatoren (Rohrlüfter). Für Abluft gibt es noch keine Stammdaten-Datei."""

    class Bauart(models.TextChoices):
        ROHR = "Rohrventilator", "Rohrventilator (Inline)"
        RADIAL = "Radialventilator", "Radialventilator"
        BOX = "Boxventilator", "Boxventilator (schallgedämmt)"
        SONSTIGE = "Sonstige", "Sonstige"

    hersteller = models.ForeignKey(Hersteller, on_delete=models.PROTECT, related_name="abluft")
    serie = models.CharField(max_length=60, blank=True)
    bauart = models.CharField(max_length=30, choices=Bauart.choices, default=Bauart.ROHR)
    durchmesser_mm = models.PositiveSmallIntegerField("Durchmesser (mm)", help_text="Rohranschluss, z. B. 100, 125, 150")
    luftleistung_m3_h = models.PositiveIntegerField("Luftleistung (m³/h)", help_text="max. Fördermenge frei blasend")
    leistung_w = models.FloatField("Leistung (W)", null=True, blank=True)
    geraeusch_db = models.FloatField("Lautstärke (dB(A))", null=True, blank=True)
    ec_motor = models.BooleanField("EC-Motor", null=True, blank=True)
    regelbar = models.BooleanField(null=True, blank=True)
    steuerung = models.CharField(max_length=120, blank=True, help_text="z. B. Controller mit Temperatur-/Feuchtesteuerung")
    gewicht_kg = models.FloatField("Gewicht (kg)", null=True, blank=True)

    class Meta(Produkt.Meta):
        verbose_name = "Abluft"
        verbose_name_plural = "Abluft"


# ---------------------------------------------------------------- Dünger

class Duenger(Produkt):
    hersteller = models.ForeignKey(Hersteller, on_delete=models.PROTECT, related_name="duenger")
    produktlinie = models.CharField(max_length=60, blank=True)
    produktart = models.CharField(max_length=60, help_text="z. B. Basisdünger, Booster, Wurzelstimulator")
    phasen = ListenFeld(help_text="z. B. Steckling, Wachstum, Blüte – einer pro Zeile.")
    substrate = ListenFeld(help_text="z. B. Erde, Coco, Hydro – eines pro Zeile.")
    npk_n = models.FloatField("N", null=True, blank=True)
    npk_p = models.FloatField("P", null=True, blank=True)
    npk_k = models.FloatField("K", null=True, blank=True)
    npk_text = models.CharField("NPK (Original)", max_length=40, blank=True)
    dosierung_min = models.FloatField("Dosierung min.", null=True, blank=True)
    dosierung_max = models.FloatField("Dosierung max.", null=True, blank=True)
    dosierung_einheit = models.CharField("Einheit", max_length=20, default="ml/l")
    dosierung_hinweis = models.CharField("Dosierung (Hinweis)", max_length=200, blank=True)
    organisch = models.BooleanField(null=True, blank=True)

    class Meta(Produkt.Meta):
        verbose_name = "Dünger"
        verbose_name_plural = "Dünger"


class Phase(models.TextChoices):
    STECKLING = "Steckling"
    WACHSTUM = "Wachstum"
    BLUETE = "Blüte"
    SPUELEN = "Spülen"
    ERNTE = "Ernte"


class Duengeschema(Zeitstempel):
    slug = models.SlugField("ID", max_length=80, unique=True)
    name = models.CharField(max_length=120)
    hersteller = models.ForeignKey(Hersteller, on_delete=models.PROTECT, related_name="duengeschemata")
    substrat = models.CharField(max_length=80, blank=True)
    stand = models.CharField(max_length=120, blank=True)
    einheit_basis = models.CharField("Einheit-Basis", max_length=120, blank=True)
    hinweis = models.TextField(blank=True)
    autoflower_hinweis = models.TextField("Autoflower-Hinweis", blank=True)
    quellen = ListenFeld()
    aktiv = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Düngeschema"
        verbose_name_plural = "Düngeschemata"
        ordering = ["hersteller__name", "name"]

    def __str__(self):
        return self.name


class SchemaWoche(models.Model):
    schema = models.ForeignKey(Duengeschema, on_delete=models.CASCADE, related_name="wochen")
    woche_nr = models.PositiveSmallIntegerField("Woche", help_text="Fortlaufend ab 0")
    phase = models.CharField(max_length=20, choices=Phase.choices)
    label = models.CharField(max_length=60, blank=True, help_text="Bezeichnung wie im Original, z. B. „Blüte 3“")
    licht_h = models.PositiveSmallIntegerField("Licht (h)", null=True, blank=True)
    ec_ms_cm = models.FloatField("EC (mS/cm)", null=True, blank=True)
    hinweis = models.TextField(blank=True)

    class Meta:
        verbose_name = "Schema-Woche"
        verbose_name_plural = "Schema-Wochen"
        ordering = ["schema", "woche_nr"]
        constraints = [models.UniqueConstraint(fields=["schema", "woche_nr"], name="schema_woche_eindeutig")]

    def __str__(self):
        return f"{self.schema} – Woche {self.woche_nr} ({self.label or self.phase})"


class SchemaGabe(models.Model):
    woche = models.ForeignKey(SchemaWoche, on_delete=models.CASCADE, related_name="gaben")
    duenger = models.ForeignKey(Duenger, on_delete=models.PROTECT, related_name="schema_gaben", verbose_name="Dünger")
    menge = models.FloatField(null=True, blank=True)
    einheit = models.CharField(max_length=20, default="ml/l")
    alternative_zu = models.ForeignKey(Duenger, on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name="+", verbose_name="Alternative zu",
                                       help_text="Wird statt dieses Düngers gegeben (nicht zusätzlich).")

    class Meta:
        verbose_name = "Gabe"
        verbose_name_plural = "Düngeschema-Gaben (CSV-Import)"
        constraints = [models.UniqueConstraint(fields=["woche", "duenger"], name="gabe_eindeutig")]

    def __str__(self):
        return f"{self.duenger.name}: {self.menge} {self.einheit}"
