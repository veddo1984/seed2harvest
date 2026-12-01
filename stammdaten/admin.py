from django import forms
from django.contrib import admin
from django.db import models
from django.db.models import Count
from import_export.admin import ImportExportModelAdmin

from . import resources as r
from .formate import FORMATE
from .muster import MusterCsvMixin
from .models import (Abluft, Duenger, Duengeschema, Hersteller, Lampe, SchemaGabe,
                     SchemaWoche, Sorte, Zelt)

admin.site.site_header = "Seed2Harvest Verwaltung"
admin.site.site_title = "Seed2Harvest"
admin.site.index_title = "Stammdaten und Benutzer"

KOMPAKTER_TEXT = {models.TextField: {"widget": forms.Textarea(attrs={"rows": 3, "cols": 80})}}


class StammdatenAdmin(MusterCsvMixin, ImportExportModelAdmin):
    """Basis: CSV/Excel-Import und -Export, Aktiv-Schalter, Zeitstempel."""

    formats = FORMATE
    list_per_page = 50
    readonly_fields = ("erstellt_am", "geaendert_am")
    prepopulated_fields = {"slug": ("name",)}
    actions = ["aktivieren", "deaktivieren"]
    list_select_related = ("hersteller",)
    autocomplete_fields = ("hersteller",)
    formfield_overrides = KOMPAKTER_TEXT

    @admin.action(description="Ausgewählte aktivieren")
    def aktivieren(self, request, queryset):
        self.message_user(request, f"{queryset.update(aktiv=True)} Einträge aktiviert.")

    @admin.action(description="Ausgewählte deaktivieren")
    def deaktivieren(self, request, queryset):
        self.message_user(request, f"{queryset.update(aktiv=False)} Einträge deaktiviert.")


META_FIELDSET = ("Bild, Quellen und Verwaltung", {
    "classes": ("collapse",),
    "fields": ("bild_url", "bild_lizenz", "quellen", "erstellt_am", "geaendert_am"),
})


@admin.register(Hersteller)
class HerstellerAdmin(MusterCsvMixin, ImportExportModelAdmin):
    formats = FORMATE
    resource_classes = [r.HerstellerResource]
    list_display = ("name", "ist_breeder", "anzahl_sorten", "anzahl_hardware", "anzahl_duenger", "website")
    list_filter = ("ist_breeder",)
    search_fields = ("name",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _sorten=Count("sorten", distinct=True), _zelte=Count("zelte", distinct=True),
            _lampen=Count("lampen", distinct=True), _abluft=Count("abluft", distinct=True),
            _duenger=Count("duenger", distinct=True))

    @admin.display(description="Sorten", ordering="_sorten")
    def anzahl_sorten(self, obj):
        return obj._sorten

    @admin.display(description="Zelte/Lampen/Abluft")
    def anzahl_hardware(self, obj):
        return f"{obj._zelte} / {obj._lampen} / {obj._abluft}"

    @admin.display(description="Dünger", ordering="_duenger")
    def anzahl_duenger(self, obj):
        return obj._duenger


class HoeheFilter(admin.SimpleListFilter):
    title = "Höhe"
    parameter_name = "hoehe"

    def lookups(self, request, model_admin):
        return [("cm", "in cm angegeben"), ("text", "nur Text oder Höhenklasse"), ("keine", "keine Angabe")]

    def queryset(self, request, queryset):
        from django.db.models import Q
        cm = Q(max_hoehe_indoor_cm__isnull=False) | Q(max_hoehe_outdoor_cm__isnull=False)
        if self.value() == "cm":
            return queryset.filter(cm)
        if self.value() == "text":
            return queryset.exclude(cm).exclude(hoehe_hinweis="", hoehe_kategorie="")
        if self.value() == "keine":
            return queryset.exclude(cm).filter(hoehe_hinweis="", hoehe_kategorie="")
        return queryset


@admin.register(Sorte)
class SorteAdmin(StammdatenAdmin):
    resource_classes = [r.SorteResource, r.SorteKatalogResource]
    list_display = ("name", "hersteller", "auto", "feminisiert", "herkunft", "dauer_anzeige", "hoehe_anzeige",
                    "thc_max_prozent", "rosin_tauglichkeit", "hat_details", "aktiv")
    list_filter = ("hersteller", "auto", "feminisiert", "regulaer", "herkunft", HoeheFilter, "hoehe_kategorie", "hat_details", "aktiv")
    search_fields = ("name", "slug", "genetik", "hersteller__name")
    list_editable = ("aktiv",)
    fieldsets = (
        (None, {"fields": ("name", "slug", "hersteller", "aktiv", "hat_details")}),
        ("Samen", {"fields": (("auto", "feminisiert", "regulaer", "nur_klon"),)}),
        ("Genetik", {"fields": ("genetik", "herkunft", "dominanz", ("indica_prozent", "sativa_prozent"))}),
        ("Dauer und Wuchs", {"fields": (
            "bluetedauer_tage", ("dauer_tage_min", "dauer_tage_max", "dauer_bezug"),
            ("max_hoehe_indoor_cm", "max_hoehe_outdoor_cm"), ("hoehe_hinweis", "hoehe_kategorie"),
            ("ertrag_indoor_g_m2", "ertrag_outdoor_g_pflanze"))}),
        ("Wirkung und Aroma", {"fields": (("thc_min_prozent", "thc_max_prozent"), "geschmack", "terpene")}),
        ("Rosin", {"fields": ("rosin_tauglichkeit", "rosin_ist_einschaetzung", "rosin_begruendung")}),
        ("Hinweis", {"fields": ("hinweis",)}),
        META_FIELDSET,
    )

    @admin.display(description="Höhe indoor / outdoor")
    def hoehe_anzeige(self, obj):
        werte = [f"{v} cm" if v else "–" for v in (obj.max_hoehe_indoor_cm, obj.max_hoehe_outdoor_cm)]
        if obj.max_hoehe_indoor_cm or obj.max_hoehe_outdoor_cm:
            return " / ".join(werte)
        return obj.hoehe_hinweis or (obj.hoehe_kategorie and f"Klasse: {obj.hoehe_kategorie}") or "–"

    @admin.display(description="Dauer (Tage)")
    def dauer_anzeige(self, obj):
        if obj.dauer_tage_min:
            spanne = (f"{obj.dauer_tage_min}" if obj.dauer_tage_min == obj.dauer_tage_max
                      else f"{obj.dauer_tage_min}–{obj.dauer_tage_max}")
            return f"{spanne} ({obj.dauer_bezug})" if obj.dauer_bezug else spanne
        return obj.bluetedauer_tage or "–"


@admin.register(Zelt)
class ZeltAdmin(StammdatenAdmin):
    resource_classes = [r.ZeltResource]
    list_display = ("name", "hersteller", "serie", "masse", "grundflaeche_m2", "zweikammer", "aktiv")
    list_filter = ("hersteller", "serie", "zweikammer", "aktiv")
    search_fields = ("name", "slug", "modell", "hersteller__name")
    list_editable = ("aktiv",)
    fieldsets = (
        (None, {"fields": ("name", "slug", "hersteller", "serie", "modell", "aktiv")}),
        ("Maße", {"fields": (("breite_cm", "tiefe_cm", "hoehe_cm"), "grundflaeche_m2",
                             ("breite_in", "tiefe_in", "hoehe_in"))}),
        ("Ausstattung", {"fields": ("material_aussen", "material_innen", "gestaenge", "max_last_kg",
                                    "zweikammer", "hinweis")}),
        META_FIELDSET,
    )

    @admin.display(description="B × T × H (cm)")
    def masse(self, obj):
        return f"{obj.breite_cm} × {obj.tiefe_cm} × {obj.hoehe_cm}"


@admin.register(Lampe)
class LampeAdmin(StammdatenAdmin):
    resource_classes = [r.LampeResource]
    list_display = ("name", "hersteller", "serie", "leistung_w", "ppf_anzeige", "effizienz_umol_j",
                    "abdeckung_bluete", "dimmbar", "aktiv")
    list_filter = ("hersteller", "serie", "bauform", "dimmbar", "aktiv")
    search_fields = ("name", "slug", "serie", "hersteller__name")
    list_editable = ("aktiv",)
    fieldsets = (
        (None, {"fields": ("name", "slug", "hersteller", "serie", "bauform", "aktiv")}),
        ("Licht", {"fields": ("leistung_w", ("ppf_umol_s", "ppf_berechnet_umol_s"),
                              ("effizienz_umol_j", "effizienz_bezug"), ("ppfd_max_umol_m2_s", "ppfd_hinweis"),
                              "dioden")}),
        ("Abdeckung", {"fields": (("abdeckung_bluete_cm", "abdeckung_bluete_m2"),
                                  ("abdeckung_wachstum_cm", "abdeckung_wachstum_m2"), "abdeckung_hinweis")}),
        ("Dimmung", {"fields": ("dimmbar", "dimm_bereich", "dimm_hinweis")}),
        ("Gehäuse", {"fields": (("laenge_cm", "breite_cm", "hoehe_cm"), "gewicht_kg", "lebensdauer_h",
                                "ip_schutz", "hinweis")}),
        META_FIELDSET,
    )

    @admin.display(description="PPF (µmol/s)")
    def ppf_anzeige(self, obj):
        if obj.ppf_umol_s:
            return f"{obj.ppf_umol_s:g}"
        if obj.ppf_berechnet_umol_s:
            return f"≈ {obj.ppf_berechnet_umol_s:g}"
        return "–"

    @admin.display(description="Abdeckung Blüte")
    def abdeckung_bluete(self, obj):
        return "×".join(map(str, obj.abdeckung_bluete_cm)) + " cm" if obj.abdeckung_bluete_cm else "–"


@admin.register(Abluft)
class AbluftAdmin(StammdatenAdmin):
    resource_classes = [r.AbluftResource]
    list_display = ("name", "hersteller", "bauart", "durchmesser_mm", "luftleistung_m3_h", "leistung_w",
                    "geraeusch_db", "ec_motor", "aktiv")
    list_filter = ("hersteller", "bauart", "durchmesser_mm", "ec_motor", "regelbar", "aktiv")
    search_fields = ("name", "slug", "serie", "hersteller__name")
    list_editable = ("aktiv",)
    fieldsets = (
        (None, {"fields": ("name", "slug", "hersteller", "serie", "bauart", "aktiv")}),
        ("Leistung", {"fields": ("durchmesser_mm", "luftleistung_m3_h", "leistung_w", "geraeusch_db")}),
        ("Steuerung", {"fields": ("ec_motor", "regelbar", "steuerung", "gewicht_kg", "hinweis")}),
        META_FIELDSET,
    )


@admin.register(Duenger)
class DuengerAdmin(StammdatenAdmin):
    resource_classes = [r.DuengerResource]
    list_display = ("name", "hersteller", "produktlinie", "produktart", "npk_text", "dosierung", "organisch", "aktiv")
    list_filter = ("hersteller", "produktlinie", "produktart", "organisch", "aktiv")
    search_fields = ("name", "slug", "produktart", "hersteller__name")
    list_editable = ("aktiv",)
    fieldsets = (
        (None, {"fields": ("name", "slug", "hersteller", "produktlinie", "produktart", "aktiv")}),
        ("Einsatz", {"fields": ("phasen", "substrate", "organisch")}),
        ("Nährstoffe", {"fields": (("npk_n", "npk_p", "npk_k"), "npk_text")}),
        ("Dosierung", {"fields": (("dosierung_min", "dosierung_max", "dosierung_einheit"), "dosierung_hinweis",
                                  "hinweis")}),
        META_FIELDSET,
    )

    @admin.display(description="Dosierung")
    def dosierung(self, obj):
        if obj.dosierung_min is None:
            return "–"
        if obj.dosierung_max in (None, obj.dosierung_min):
            return f"{obj.dosierung_min:g} {obj.dosierung_einheit}"
        return f"{obj.dosierung_min:g}–{obj.dosierung_max:g} {obj.dosierung_einheit}"


# ---------------------------------------------------------------- Düngeschemata

class SchemaWocheInline(admin.TabularInline):
    model = SchemaWoche
    extra = 0
    fields = ("woche_nr", "phase", "label", "licht_h", "ec_ms_cm", "hinweis", "gaben_kurz")
    formfield_overrides = {models.TextField: {"widget": forms.Textarea(attrs={"rows": 1, "cols": 30})}}
    readonly_fields = ("gaben_kurz",)
    show_change_link = True

    @admin.display(description="Gaben")
    def gaben_kurz(self, obj):
        if not obj.pk:
            return "–"
        return ", ".join(f"{g.duenger.name} {g.menge:g} {g.einheit}" if g.menge is not None else g.duenger.name
                         for g in obj.gaben.select_related("duenger")) or "–"


@admin.register(Duengeschema)
class DuengeschemaAdmin(MusterCsvMixin, ImportExportModelAdmin):
    formats = FORMATE
    resource_classes = [r.DuengeschemaResource]
    list_display = ("name", "hersteller", "substrat", "anzahl_wochen", "stand", "aktiv")
    list_filter = ("hersteller", "aktiv")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("hersteller",)
    readonly_fields = ("erstellt_am", "geaendert_am")
    inlines = [SchemaWocheInline]
    formfield_overrides = KOMPAKTER_TEXT

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_wochen=Count("wochen"))

    @admin.display(description="Wochen", ordering="_wochen")
    def anzahl_wochen(self, obj):
        return obj._wochen


class SchemaGabeInline(admin.TabularInline):
    model = SchemaGabe
    fk_name = "woche"
    extra = 1
    autocomplete_fields = ("duenger", "alternative_zu")


@admin.register(SchemaWoche)
class SchemaWocheAdmin(admin.ModelAdmin):
    list_display = ("schema", "woche_nr", "phase", "label", "licht_h", "ec_ms_cm")
    list_filter = ("schema", "phase")
    search_fields = ("schema__name", "label")
    inlines = [SchemaGabeInline]

    def has_module_permission(self, request):
        return False  # Bearbeitung über das Düngeschema, nicht als eigener Menüpunkt


@admin.register(SchemaGabe)
class SchemaGabeAdmin(MusterCsvMixin, ImportExportModelAdmin):
    """Flache Liste aller Gaben – vor allem für CSV-Import/-Export der Schemata."""

    formats = FORMATE
    resource_classes = [r.SchemaGabeResource]
    list_display = ("schema", "woche_nr", "phase", "duenger", "menge", "einheit", "alternative_zu")
    list_filter = ("woche__schema", "woche__phase", "duenger__hersteller")
    search_fields = ("duenger__name", "woche__schema__name")
    list_select_related = ("woche__schema", "duenger", "alternative_zu")
    autocomplete_fields = ("woche", "duenger", "alternative_zu")
    ordering = ("woche__schema__name", "woche__woche_nr", "id")

    @admin.display(description="Schema", ordering="woche__schema__name")
    def schema(self, obj):
        return obj.woche.schema

    @admin.display(description="Woche", ordering="woche__woche_nr")
    def woche_nr(self, obj):
        return f"{obj.woche.woche_nr} ({obj.woche.label})" if obj.woche.label else obj.woche.woche_nr

    @admin.display(description="Phase")
    def phase(self, obj):
        return obj.woche.phase
