from django.contrib import admin

from .models import DuengerGabe, EintragFoto, Ernte, Grow, GrowHinweis, Pflanze, RosinPressung, TagebuchEintrag


class PflanzeInline(admin.TabularInline):
    model = Pflanze
    extra = 0
    fields = ("nummer", "bezeichnung", "topf_liter", "topf_hoehe_cm", "sorte", "sorte_freitext",
              "wachstum_wochen_geplant", "phase")
    autocomplete_fields = ("sorte",)


class HinweisInline(admin.TabularInline):
    model = GrowHinweis
    extra = 0
    fields = ("schwere", "titel", "bestaetigt_am")
    readonly_fields = ("schwere", "titel")
    can_delete = False


@admin.register(Grow)
class GrowAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "status", "zelt_bezeichnung", "gestartet_am", "erstellt_am")
    list_filter = ("status",)
    search_fields = ("name", "user__username")
    autocomplete_fields = ("zelt", "lampe", "abluft", "user")
    inlines = [PflanzeInline, HinweisInline]


class FotoInline(admin.TabularInline):
    model = EintragFoto
    extra = 0


class GabeInline(admin.TabularInline):
    model = DuengerGabe
    extra = 0
    autocomplete_fields = ("duenger",)


@admin.register(TagebuchEintrag)
class TagebuchEintragAdmin(admin.ModelAdmin):
    list_display = ("__str__", "grow", "pflanze", "hoehe_cm", "temperatur_c", "luftfeuchte_prozent")
    list_filter = ("grow__status",)
    search_fields = ("grow__name", "notiz")
    date_hierarchy = "zeitpunkt"
    inlines = [GabeInline, FotoInline]


@admin.register(Ernte)
class ErnteAdmin(admin.ModelAdmin):
    list_display = ("pflanze", "geerntet_am", "nassgewicht_g", "trockengewicht_g", "trocknungsverlust_prozent")


@admin.register(RosinPressung)
class RosinAdmin(admin.ModelAdmin):
    list_display = ("pflanze", "datum", "material", "einsatz_g", "ausbeute_g", "ausbeute_prozent", "bewertung")
