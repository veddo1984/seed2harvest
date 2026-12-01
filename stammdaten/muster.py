"""Muster-CSV-Dateien zum Herunterladen im Admin.

Jede Import-Variante (Resource) bekommt eine Muster-Datei: Kopfzeile mit allen Spalten
plus bis zu zwei Beispielzeilen. Die Beispiele kommen aus vorhandenen Daten, sonst aus BEISPIELE.
"""
import tablib
from django.http import HttpResponse
from django.urls import path, reverse
from django.utils.text import slugify

from .formate import SemikolonCSV

# Beispielzeilen für Kategorien ohne vorhandene Daten (Spaltenname -> Wert)
BEISPIELE = {
    "Abluft": [
        {"id": "beispiel-rohrluefter-125", "name": "Rohrlüfter 125 EC", "hersteller": "Beispielhersteller",
         "serie": "EC-Serie", "bauart": "Rohrventilator", "durchmesser_mm": "125", "luftleistung_m3_h": "380",
         "leistung_w": "31,5", "geraeusch_db": "32", "ec_motor": "true", "regelbar": "true",
         "steuerung": "Drehregler 0–100 %", "gewicht_kg": "2,1", "hinweis": "Beispielzeile – vor dem Import löschen",
         "quellen": "https://example.org/datenblatt", "aktiv": "true"},
    ],
}


def muster_dateiname(resource):
    return f"muster_{slugify(resource._meta.model._meta.verbose_name_plural)}_{slugify(resource.get_display_name())[:40]}.csv"


def muster_dataset(resource, anzahl=2):
    """Kopfzeile + Beispielzeilen als tablib.Dataset."""
    qs = resource.get_queryset()[:anzahl] if hasattr(resource, "get_queryset") else None
    dataset = resource.export(queryset=qs) if qs is not None else resource.export()
    if len(dataset):
        return dataset
    kopf = list(dataset.headers)
    leer = tablib.Dataset(headers=kopf)
    for beispiel in BEISPIELE.get(str(resource._meta.model._meta.verbose_name_plural), []):
        leer.append([beispiel.get(spalte, "") for spalte in kopf])
    return leer


class MusterCsvMixin:
    """Fügt einem ImportExportModelAdmin Muster-CSV-Downloads hinzu (Liste, Import-Seite, Startseite)."""

    import_export_change_list_template = "admin/stammdaten/change_list_import_export.html"
    import_template_name = "admin/stammdaten/import.html"

    def _url_name(self):
        return f"{self.opts.app_label}_{self.opts.model_name}_muster"

    def get_urls(self):
        eigene = [path("muster/<int:nr>/", self.admin_site.admin_view(self.muster_view), name=self._url_name())]
        return eigene + super().get_urls()

    def muster_links(self):
        """[(Bezeichnung, URL), …] – eine Muster-Datei pro Import-Variante."""
        return [(rc().get_display_name(), reverse(f"admin:{self._url_name()}", args=[nr]))
                for nr, rc in enumerate(self.get_import_resource_classes(None))]

    def muster_view(self, request, nr):
        klassen = self.get_import_resource_classes(request)
        resource = klassen[min(nr, len(klassen) - 1)]()
        inhalt = SemikolonCSV().export_data(muster_dataset(resource))
        antwort = HttpResponse(inhalt.encode("utf-8"), content_type="text/csv; charset=utf-8")
        antwort["Content-Disposition"] = f'attachment; filename="{muster_dateiname(resource)}"'
        return antwort

    def changelist_view(self, request, extra_context=None):
        extra_context = {**(extra_context or {}), "muster_links": self.muster_links()}
        return super().changelist_view(request, extra_context)

    def get_import_form_initial(self, request):
        return {**super().get_import_form_initial(request), "format": "0"}  # CSV vorauswählen

    def get_import_context_data(self, **kwargs):
        context = super().get_import_context_data(**kwargs)
        context["muster_links"] = self.muster_links()
        return context
