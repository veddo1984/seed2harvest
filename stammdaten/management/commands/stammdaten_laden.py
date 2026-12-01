"""Lädt die Stammdaten-Dateien (Sorten, Zelte, Lampen, Dünger, Düngeschemata) in die Datenbank.

    python manage.py stammdaten_laden                 # Ordner aus settings.STAMMDATEN_DIR
    python manage.py stammdaten_laden --ordner ../stammdaten

Kann beliebig oft ausgeführt werden: vorhandene Einträge (gleiche id) werden aktualisiert.
Die CSV-Dateien laufen über dieselben Import-Klassen wie der CSV-Import im Admin.
"""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from stammdaten import resources as r
from stammdaten.formate import SemikolonCSV
from stammdaten.models import Duenger, Duengeschema, Hersteller, SchemaGabe, SchemaWoche

CSV_DATEIEN = [
    ("sorten_katalog_komplett.csv", r.SorteKatalogResource),
    ("sorten_stammdaten.csv", r.SorteResource),
    ("hardware_zelte.csv", r.ZeltResource),
    ("hardware_lampen.csv", r.LampeResource),
    ("duenger_produkte.csv", r.DuengerResource),
]


class Command(BaseCommand):
    help = "Importiert die Stammdaten-Dateien (CSV/JSON) aus dem Stammdaten-Ordner."

    def add_arguments(self, parser):
        parser.add_argument("--ordner", default=str(settings.STAMMDATEN_DIR),
                            help="Ordner mit den Stammdaten-Dateien (Standard: %(default)s)")

    def handle(self, *args, ordner, **options):
        ordner = Path(ordner)
        if not ordner.is_dir():
            raise CommandError(f"Ordner nicht gefunden: {ordner}")

        for dateiname, resource_cls in CSV_DATEIEN:
            pfad = ordner / dateiname
            if not pfad.exists():
                self.stdout.write(self.style.WARNING(f"– {dateiname} fehlt, übersprungen"))
                continue
            dataset = SemikolonCSV(encoding="utf-8-sig").create_dataset(pfad.read_text(encoding="utf-8-sig"))
            ergebnis = resource_cls().import_data(dataset, raise_errors=False, use_transactions=True)
            if ergebnis.has_errors() or ergebnis.has_validation_errors():
                self._fehler_ausgeben(dateiname, ergebnis)
                raise CommandError(f"Import von {dateiname} abgebrochen.")
            t = ergebnis.totals
            self.stdout.write(self.style.SUCCESS(
                f"✓ {dateiname}: {t['new']} neu, {t['update']} aktualisiert, {t['skip']} unverändert"))

        schema_datei = ordner / "duenger_schemata.json"
        if schema_datei.exists():
            anzahl = self._schemata_laden(json.loads(schema_datei.read_text(encoding="utf-8"))["schemata"])
            self.stdout.write(self.style.SUCCESS(f"✓ duenger_schemata.json: {anzahl} Schemata"))

    def _fehler_ausgeben(self, dateiname, ergebnis):
        for fehler in ergebnis.base_errors:
            self.stderr.write(f"{dateiname}: {fehler.error}")
        for zeile, fehler_liste in ergebnis.row_errors()[:10]:
            for fehler in fehler_liste:
                self.stderr.write(f"{dateiname}, Zeile {zeile}: {fehler.error}")
        for ungueltig in ergebnis.invalid_rows[:10]:
            self.stderr.write(f"{dateiname}, Zeile {ungueltig.number}: {ungueltig.error_dict}")

    @transaction.atomic
    def _schemata_laden(self, schemata):
        duenger = {d.slug: d for d in Duenger.objects.all()}
        for s in schemata:
            hersteller, _ = Hersteller.objects.get_or_create(name=s["hersteller"])
            schema, _ = Duengeschema.objects.update_or_create(slug=s["id"], defaults={
                "name": s["name"], "hersteller": hersteller, "substrat": s.get("substrat") or "",
                "stand": s.get("stand") or "", "einheit_basis": s.get("einheit_basis") or "",
                "hinweis": s.get("hinweis") or "", "autoflower_hinweis": s.get("autoflower_hinweis") or "",
                "quellen": s.get("quellen") or [],
            })
            schema.wochen.all().delete()  # Wochen und Gaben komplett neu aufbauen
            for w in s["wochen"]:
                woche = SchemaWoche.objects.create(
                    schema=schema, woche_nr=w["woche_nr"], phase=w["phase"], label=w.get("label") or "",
                    licht_h=w.get("licht_h"), ec_ms_cm=w.get("ec_ms_cm"), hinweis=w.get("hinweis") or "")
                for g in w["gaben"]:
                    if g["duenger_id"] not in duenger:
                        raise CommandError(f"{s['id']}, Woche {w['woche_nr']}: Dünger „{g['duenger_id']}“ unbekannt")
                    SchemaGabe.objects.create(
                        woche=woche, duenger=duenger[g["duenger_id"]], menge=g.get("menge"),
                        einheit=g.get("einheit") or "ml/l",
                        alternative_zu=duenger.get(g.get("alternative_zu") or ""))
        return len(schemata)
