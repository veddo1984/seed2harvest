"""CSV-Import/-Export (django-import-export).

Spaltennamen und Formate entsprechen den Dateien unter /stammdaten:
`;` als Trenner, Listen mit `|`, Maße als `61×122`, Wahrheitswerte als true/false.
Dezimalzahlen dürfen mit Punkt oder Komma geschrieben werden (Excel).
"""
from import_export import fields, resources, widgets

from .models import (Abluft, Duenger, Duengeschema, Hersteller, Lampe, SchemaGabe,
                     SchemaWoche, Sorte, Zelt)


# ---------------------------------------------------------------- Widgets

class ZahlWidget(widgets.FloatWidget):
    def clean(self, value, row=None, **kwargs):
        if isinstance(value, str):
            value = value.strip().replace(",", ".")
        return super().clean(value, row, **kwargs)

    def render(self, value, obj=None, **kwargs):
        if value is None:
            return ""
        return str(int(value)) if float(value).is_integer() else str(value)


class GanzzahlWidget(widgets.IntegerWidget):
    def clean(self, value, row=None, **kwargs):
        if isinstance(value, str):
            value = value.strip().replace(",", ".")
        return super().clean(value, row, **kwargs)

    def render(self, value, obj=None, **kwargs):
        return "" if value is None else str(value)


class JaNeinWidget(widgets.BooleanWidget):
    """true/false wie in den Stammdaten-Dateien; akzeptiert auch ja/nein, 1/0, x."""

    TRUE_VALUES = ["1", 1, True, "true", "TRUE", "True", "ja", "Ja", "JA", "wahr", "WAHR", "x", "X"]
    FALSE_VALUES = ["0", 0, False, "false", "FALSE", "False", "nein", "Nein", "NEIN", "falsch", "FALSCH"]

    def __init__(self, nullbar=False, **kwargs):
        self.nullbar = nullbar
        super().__init__(**kwargs)

    def clean(self, value, row=None, **kwargs):
        if value in ("", None):
            return None if self.nullbar else False
        return super().clean(value, row, **kwargs)

    def render(self, value, obj=None, **kwargs):
        if value is None:
            return ""
        return "true" if value else "false"


class TextWidget(widgets.CharWidget):
    """Leere Zellen werden zu "" statt None (Textfelder sind nicht nullbar)."""

    def clean(self, value, row=None, **kwargs):
        return "" if value is None else str(value).strip()


class ListenWidget(widgets.Widget):
    def __init__(self, trenner="|", typ=str, **kwargs):
        self.trenner = trenner
        self.typ = typ
        super().__init__(**kwargs)

    def clean(self, value, row=None, **kwargs):
        if value in (None, ""):
            return []
        text = str(value)
        if self.typ is not str:
            text = text.replace("x", "×").replace("X", "×").replace("*", "×")
            return [self.typ(float(t.strip().replace(",", "."))) for t in text.split(self.trenner) if t.strip()]
        return [t.strip() for t in text.split(self.trenner) if t.strip()]

    def render(self, value, obj=None, **kwargs):
        return self.trenner.join(str(v) for v in (value or []))


class HerstellerWidget(widgets.ForeignKeyWidget):
    """Hersteller per Name; unbekannte Hersteller werden beim Import angelegt."""

    def __init__(self, breeder=False, **kwargs):
        self.breeder = breeder
        super().__init__(Hersteller, field="name", **kwargs)

    def clean(self, value, row=None, **kwargs):
        if not value:
            return None
        hersteller, _ = Hersteller.objects.get_or_create(
            name=str(value).strip(), defaults={"ist_breeder": self.breeder})
        if self.breeder and not hersteller.ist_breeder:
            hersteller.ist_breeder = True
            hersteller.save(update_fields=["ist_breeder"])
        return hersteller


# ---------------------------------------------------------------- Basis

class StammdatenResource(resources.ModelResource):
    """Gemeinsame Basis: Spalte `id` = slug, Hersteller per Name, passende Widgets je Feldtyp."""

    slug = fields.Field(attribute="slug", column_name="id", widget=TextWidget())
    hersteller = fields.Field(attribute="hersteller", column_name="hersteller", widget=HerstellerWidget())

    class Meta:
        import_id_fields = ("slug",)
        skip_unchanged = True
        report_skipped = True
        exclude = ("id", "erstellt_am", "geaendert_am")

    @classmethod
    def widget_from_django_field(cls, f, default=widgets.Widget):
        from django.db import models as m
        from .fields import ListenFeld
        if isinstance(f, ListenFeld):
            return lambda **kw: ListenWidget(trenner="|" if f.typ is str else "×", typ=f.typ)
        if isinstance(f, m.BooleanField):
            return lambda **kw: JaNeinWidget(nullbar=f.null)
        if isinstance(f, m.FloatField):
            return ZahlWidget
        if isinstance(f, (m.IntegerField,)):
            return GanzzahlWidget
        if isinstance(f, (m.CharField, m.TextField)):
            return TextWidget
        return super().widget_from_django_field(f, default)


def spalten(model, kopf=""):
    """Spalten in der Reihenfolge der Stammdaten-Datei (`kopf`), danach übrige Modellfelder.

    Die Spalte `id` der Datei ist das Feld `slug`.
    """
    intern = {"id", "erstellt_am", "geaendert_am"}
    reihe = ["slug" if k == "id" else k for k in kopf.split(";") if k]
    rest = [f.name for f in model._meta.fields if f.name not in intern and f.name not in reihe]
    return reihe + rest


class HerstellerResource(StammdatenResource):
    """Hersteller und Breeder, Schlüssel ist der Name."""

    slug = None
    hersteller = None

    class Meta(StammdatenResource.Meta):
        model = Hersteller
        name = "Hersteller / Breeder"
        import_id_fields = ("name",)
        fields = ("name", "ist_breeder", "website", "hinweis")
        export_order = fields


# ---------------------------------------------------------------- Sorten

DETAIL_SPALTEN = ["slug", "name", "hersteller", "auto", "feminisiert", "regulaer", "genetik", "dominanz",
                  "indica_prozent", "sativa_prozent", "dauer_tage_min", "dauer_tage_max", "dauer_bezug",
                  "max_hoehe_indoor_cm", "max_hoehe_outdoor_cm", "hoehe_hinweis", "hoehe_kategorie", "ertrag_indoor_g_m2",
                  "ertrag_outdoor_g_pflanze", "thc_min_prozent", "thc_max_prozent", "geschmack", "terpene",
                  "rosin_tauglichkeit", "rosin_ist_einschaetzung", "rosin_begruendung", "bild_url",
                  "bild_lizenz", "quellen", "hinweis", "aktiv"]


class SorteResource(StammdatenResource):
    """Sorten mit allen Details (Format von sorten_stammdaten.csv)."""

    hersteller = fields.Field(attribute="hersteller", column_name="breeder", widget=HerstellerWidget(breeder=True))

    class Meta(StammdatenResource.Meta):
        model = Sorte
        name = "Sorten mit Details (sorten_stammdaten.csv)"
        fields = DETAIL_SPALTEN
        export_order = DETAIL_SPALTEN

    def before_save_instance(self, instance, row, **kwargs):
        instance.hat_details = True


KATALOG_SPALTEN = ["slug", "name", "hersteller", "auto", "feminisiert", "regulaer", "nur_klon", "herkunft",
                   "bluetedauer_tage", "hat_details", "quelle"]


class SorteKatalogResource(StammdatenResource):
    """Sortenkatalog mit Basisdaten (Format von sorten_katalog_komplett.csv).

    Bestehende Detaildaten bleiben erhalten; die Katalog-Quelle wird zu den Quellen ergänzt.
    """

    hersteller = fields.Field(attribute="hersteller", column_name="breeder", widget=HerstellerWidget(breeder=True))
    quelle = fields.Field(column_name="quelle", readonly=True)

    class Meta(StammdatenResource.Meta):
        model = Sorte
        name = "Sortenkatalog, nur Basisdaten (sorten_katalog_komplett.csv)"
        fields = KATALOG_SPALTEN
        export_order = KATALOG_SPALTEN

    def dehydrate_quelle(self, sorte):
        return sorte.quellen[0] if sorte.quellen else ""

    def before_save_instance(self, instance, row, **kwargs):
        quelle = (row.get("quelle") or "").strip()
        if quelle and quelle not in instance.quellen:
            instance.quellen = [*instance.quellen, quelle]
        # hat_details nur setzen, nie zurücksetzen (Details kommen aus der Detaildatei)
        if instance.pk:
            alt = Sorte.objects.filter(pk=instance.pk).values_list("hat_details", flat=True).first()
            instance.hat_details = instance.hat_details or bool(alt)


# ---------------------------------------------------------------- Hardware

class ZeltResource(StammdatenResource):
    class Meta(StammdatenResource.Meta):
        model = Zelt
        name = "Zelte (hardware_zelte.csv)"
        fields = spalten(Zelt, "id;name;hersteller;serie;modell;breite_cm;tiefe_cm;hoehe_cm;grundflaeche_m2;breite_in;tiefe_in;hoehe_in;material_aussen;material_innen;gestaenge;max_last_kg;zweikammer;hinweis;bild_url;bild_lizenz;quellen")
        export_order = fields


class LampeResource(StammdatenResource):
    class Meta(StammdatenResource.Meta):
        model = Lampe
        name = "Lampen (hardware_lampen.csv)"
        fields = spalten(Lampe, "id;name;hersteller;serie;bauform;leistung_w;ppf_umol_s;ppf_berechnet_umol_s;effizienz_umol_j;effizienz_bezug;ppfd_max_umol_m2_s;ppfd_hinweis;abdeckung_bluete_cm;abdeckung_bluete_m2;abdeckung_wachstum_cm;abdeckung_wachstum_m2;abdeckung_hinweis;dimmbar;dimm_bereich;dimm_hinweis;laenge_cm;breite_cm;hoehe_cm;gewicht_kg;dioden;lebensdauer_h;ip_schutz;hinweis;bild_url;bild_lizenz;quellen")
        export_order = fields


class AbluftResource(StammdatenResource):
    class Meta(StammdatenResource.Meta):
        model = Abluft
        name = "Abluft"
        fields = spalten(Abluft, "id;name;hersteller;serie;bauart;durchmesser_mm;luftleistung_m3_h;leistung_w;geraeusch_db;ec_motor;regelbar;steuerung;gewicht_kg;hinweis;bild_url;bild_lizenz;quellen")
        export_order = fields


class DuengerResource(StammdatenResource):
    class Meta(StammdatenResource.Meta):
        model = Duenger
        name = "Dünger (duenger_produkte.csv)"
        fields = spalten(Duenger, "id;name;hersteller;produktlinie;produktart;phasen;substrate;npk_n;npk_p;npk_k;npk_text;dosierung_min;dosierung_max;dosierung_einheit;dosierung_hinweis;organisch;hinweis;bild_url;bild_lizenz;quellen")
        export_order = fields


class DuengeschemaResource(StammdatenResource):
    """Kopfdaten der Schemata (Name, Hersteller, Substrat …). Wochen über „Schema-Gaben“."""

    class Meta(StammdatenResource.Meta):
        model = Duengeschema
        name = "Düngeschemata (Kopfdaten)"
        fields = spalten(Duengeschema, "id;name;hersteller;substrat;stand;einheit_basis;hinweis;autoflower_hinweis;quellen")
        export_order = fields


# ---------------------------------------------------------------- Düngeschema flach

GABEN_SPALTEN = ["schema_id", "woche_nr", "phase", "label", "licht_h", "duenger_id", "menge", "einheit",
                 "alternative_zu", "hinweis"]


class SchemaGabeResource(resources.ModelResource):
    """Eine Zeile pro Woche und Dünger (Format von duenger_schemata_wochen.csv).

    Fehlende Schemata werden mit der ID als Name angelegt und können danach im Admin ergänzt werden.
    Woche und Phase/Label/Licht/Hinweis der Woche werden aus der Zeile übernommen.
    """

    schema_id = fields.Field(column_name="schema_id", readonly=True)
    woche_nr = fields.Field(column_name="woche_nr", readonly=True)
    phase = fields.Field(column_name="phase", readonly=True)
    label = fields.Field(column_name="label", readonly=True)
    licht_h = fields.Field(column_name="licht_h", readonly=True)
    hinweis = fields.Field(column_name="hinweis", readonly=True)
    woche = fields.Field(attribute="woche", column_name="_woche",
                         widget=widgets.ForeignKeyWidget(SchemaWoche))
    duenger = fields.Field(attribute="duenger", column_name="duenger_id",
                           widget=widgets.ForeignKeyWidget(Duenger, field="slug"))
    menge = fields.Field(attribute="menge", column_name="menge", widget=ZahlWidget())
    einheit = fields.Field(attribute="einheit", column_name="einheit", widget=TextWidget())
    alternative_zu = fields.Field(attribute="alternative_zu", column_name="alternative_zu",
                                  widget=widgets.ForeignKeyWidget(Duenger, field="slug"))

    class Meta:
        model = SchemaGabe
        name = "Schema-Gaben, eine Zeile pro Woche und Dünger (duenger_schemata_wochen.csv)"
        import_id_fields = ("woche", "duenger")
        fields = (*GABEN_SPALTEN, "woche", "duenger")
        skip_unchanged = True
        report_skipped = True

    def get_export_fields(self, selected_fields=None):
        return [f for f in super().get_export_fields(selected_fields) if f.column_name != "_woche"]

    def get_export_order(self):
        return tuple("duenger" if c == "duenger_id" else c for c in GABEN_SPALTEN)

    def skip_row(self, instance, original, row, import_validation_errors=None):
        # Zeilen ohne Dünger beschreiben nur die Woche (z. B. „nur Wasser“) – die ist schon angelegt.
        if not (row.get("duenger_id") or "").strip():
            return True
        return super().skip_row(instance, original, row, import_validation_errors)

    def before_import(self, dataset, **kwargs):
        # Hilfsspalte für die Woche (wird pro Zeile in before_import_row gefüllt)
        if "_woche" not in dataset.headers:
            dataset.append_col([""] * len(dataset), header="_woche")

    def before_import_row(self, row, **kwargs):
        slug = (row.get("schema_id") or "").strip()
        if not slug:
            raise ValueError("Spalte „schema_id“ fehlt oder ist leer.")
        schema = Duengeschema.objects.filter(slug=slug).first()
        if schema is None:
            hersteller, _ = Hersteller.objects.get_or_create(name=slug.split("-")[0].capitalize())
            schema = Duengeschema.objects.create(slug=slug, name=slug, hersteller=hersteller)
        nr = GanzzahlWidget().clean(row.get("woche_nr"))
        if nr is None:
            raise ValueError("Spalte „woche_nr“ fehlt oder ist leer.")
        phase = (row.get("phase") or "").strip()
        woche, _ = SchemaWoche.objects.update_or_create(
            schema=schema, woche_nr=nr,
            defaults={
                "phase": phase,
                "label": (row.get("label") or "").strip(),
                "licht_h": GanzzahlWidget().clean(row.get("licht_h")),
                "hinweis": (row.get("hinweis") or "").strip(),
            })
        row["_woche"] = woche.pk

    # Export: Wochen-Daten aus der verknüpften Woche
    def dehydrate_schema_id(self, gabe):
        return gabe.woche.schema.slug

    def dehydrate_woche_nr(self, gabe):
        return gabe.woche.woche_nr

    def dehydrate_phase(self, gabe):
        return gabe.woche.phase

    def dehydrate_label(self, gabe):
        return gabe.woche.label

    def dehydrate_licht_h(self, gabe):
        return "" if gabe.woche.licht_h is None else gabe.woche.licht_h

    def dehydrate_hinweis(self, gabe):
        return gabe.woche.hinweis

    def get_queryset(self):
        return SchemaGabe.objects.select_related("woche__schema", "duenger", "alternative_zu").order_by(
            "woche__schema__slug", "woche__woche_nr", "id")
