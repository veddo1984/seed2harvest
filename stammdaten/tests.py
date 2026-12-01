from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from . import resources as r
from .formate import SemikolonCSV
from .models import Abluft, Duenger, Hersteller, Lampe, SchemaGabe, SchemaWoche, Sorte, Zelt


def importieren(resource_cls, csv_text):
    ergebnis = resource_cls().import_data(SemikolonCSV().create_dataset(csv_text))
    assert not ergebnis.has_errors(), [e.error for _, es in ergebnis.row_errors() for e in es] + \
        [e.error for e in ergebnis.base_errors]
    assert not ergebnis.has_validation_errors(), [z.error_dict for z in ergebnis.invalid_rows]
    return ergebnis


class CsvImportTests(TestCase):
    def test_sorte_katalog_und_details(self):
        importieren(r.SorteKatalogResource,
                    "﻿id;name;breeder;auto;feminisiert;regulaer;nur_klon;herkunft;bluetedauer_tage;hat_details;quelle\n"
                    "x-test;Test Kush;Testbreeder;false;true;false;false;Indica;56;false;https://example.org/a\n")
        importieren(r.SorteResource,
                    "id;name;breeder;auto;feminisiert;regulaer;geschmack;thc_max_prozent;rosin_tauglichkeit\n"
                    "x-test;Test Kush;Testbreeder;false;true;false;Zitrone|Kiefer;22,5;8\n")
        sorte = Sorte.objects.get(slug="x-test")
        self.assertEqual(sorte.herkunft, "Indica")          # aus dem Katalog erhalten
        self.assertEqual(sorte.geschmack, ["Zitrone", "Kiefer"])
        self.assertEqual(sorte.thc_max_prozent, 22.5)       # Komma als Dezimaltrenner
        self.assertTrue(sorte.hat_details)
        self.assertTrue(sorte.hersteller.ist_breeder)

    def test_lampe_abdeckung_und_komma_csv(self):
        importieren(r.LampeResource,
                    "id,name,hersteller,leistung_w,abdeckung_bluete_cm,dimmbar\n"
                    "x-lampe,L1,Testlicht,300,61x122,ja\n")
        lampe = Lampe.objects.get(slug="x-lampe")
        self.assertEqual(lampe.abdeckung_bluete_cm, [61, 122])
        self.assertTrue(lampe.dimmbar)
        self.assertIn("61×122", SemikolonCSV().export_data(r.LampeResource().export()))

    def test_zelt_grundflaeche_berechnet(self):
        importieren(r.ZeltResource, "id;name;hersteller;breite_cm;tiefe_cm;hoehe_cm\nx-zelt;Z;T;120;120;200\n")
        self.assertEqual(Zelt.objects.get(slug="x-zelt").grundflaeche_m2, 1.44)

    def test_abluft(self):
        importieren(r.AbluftResource,
                    "id;name;hersteller;durchmesser_mm;luftleistung_m3_h;ec_motor\nx-luft;L;T;125;380;true\n")
        self.assertEqual(Abluft.objects.get(slug="x-luft").luftleistung_m3_h, 380)

    def test_schema_gaben_flach(self):
        importieren(r.DuengerResource, "id;name;hersteller;produktart\nx-grow;Grow;D;Basisdünger\n")
        importieren(r.SchemaGabeResource,
                    "schema_id;woche_nr;phase;label;licht_h;duenger_id;menge;einheit;alternative_zu;hinweis\n"
                    "x-schema;0;Wachstum;W1;18;x-grow;2;ml/l;;\n"
                    "x-schema;1;Spülen;Ende;12;;;;;nur Wasser\n")
        self.assertEqual(SchemaWoche.objects.filter(schema__slug="x-schema").count(), 2)
        self.assertEqual(SchemaGabe.objects.get().menge, 2)


class AdminUndApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser("admin", "admin@example.org", "pw")
        h = Hersteller.objects.create(name="Testbreeder", ist_breeder=True)
        Sorte.objects.create(slug="x-sorte", name="Sorte", hersteller=h)
        Duenger.objects.create(slug="x-duenger", name="D", hersteller=h, produktart="Booster")

    def test_admin_seiten(self):
        self.client.force_login(self.admin)
        for modell in ("sorte", "zelt", "lampe", "abluft", "duenger", "duengeschema", "schemagabe", "hersteller"):
            for seite in ("changelist", "add", "import", "export"):
                url = reverse(f"admin:stammdaten_{modell}_{seite}")
                self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get(reverse("admin:accounts_user_changelist")).status_code, 200)
        sorte = Sorte.objects.get()
        self.assertEqual(self.client.get(reverse("admin:stammdaten_sorte_change", args=[sorte.pk])).status_code, 200)

    def test_csv_import_ueber_admin(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.force_login(self.admin)
        url = reverse("admin:stammdaten_zelt_import")
        datei = SimpleUploadedFile("zelte.csv", "\ufeffid;name;hersteller;breite_cm;tiefe_cm;hoehe_cm\n"
                                   "x-admin-zelt;Admin-Zelt;AdminTest;80;80;180\n".encode("utf-8"))
        antwort = self.client.post(url, {"resource": 0, "format": 0, "import_file": datei})
        self.assertEqual(antwort.status_code, 200)
        self.assertContains(antwort, "Admin-Zelt")  # Vorschau
        bestaetigen = {k: antwort.context["confirm_form"][k].value() for k in antwort.context["confirm_form"].fields}
        antwort = self.client.post(reverse("admin:stammdaten_zelt_process_import"), bestaetigen)
        self.assertEqual(antwort.status_code, 302)
        self.assertTrue(Zelt.objects.filter(slug="x-admin-zelt", grundflaeche_m2=0.64).exists())

    def test_api(self):
        antwort = self.client.get("/api/v1/sorten/")
        self.assertEqual(antwort.status_code, 200)
        self.assertEqual(antwort.json()["results"][0]["id"], "x-sorte")
        self.assertEqual(self.client.get("/api/v1/sorten/x-sorte/").status_code, 200)
        self.assertEqual(self.client.post("/api/v1/sorten/", {}).status_code, 403)


class StammdatenLadenTests(TestCase):
    def test_echte_dateien(self):
        if not (settings.STAMMDATEN_DIR / "sorten_stammdaten.csv").exists():
            self.skipTest("Stammdaten-Ordner nicht gefunden")
        call_command("stammdaten_laden", verbosity=0)
        zeilen = (settings.STAMMDATEN_DIR / "sorten_stammdaten.csv").read_text(encoding="utf-8-sig").strip().splitlines()
        self.assertEqual(Sorte.objects.filter(hat_details=True).count(), len(zeilen) - 1)
        self.assertGreater(SchemaGabe.objects.count(), 400)


class MusterCsvTests(TestCase):
    """Jede Kategorie: Muster-CSV herunterladen und genau diese Datei wieder über den Admin importieren."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser("admin2", "a2@example.org", "pw")
        if (settings.STAMMDATEN_DIR / "sorten_stammdaten.csv").exists():
            call_command("stammdaten_laden", verbosity=0)

    def test_muster_download_und_reimport(self):
        from django.contrib import admin
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .muster import MusterCsvMixin

        self.client.force_login(self.admin)
        startseite = self.client.get(reverse("admin:index"))
        self.assertContains(startseite, "CSV-Import (Datei-Import)")
        geprueft = []
        for model, model_admin in admin.site._registry.items():
            if not isinstance(model_admin, MusterCsvMixin):
                continue
            opts = model._meta
            liste = self.client.get(reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist"))
            self.assertContains(liste, "Muster-CSV")
            for nr, (name, url) in enumerate(model_admin.muster_links()):
                antwort = self.client.get(url)
                self.assertEqual(antwort.status_code, 200, url)
                self.assertIn("attachment", antwort["Content-Disposition"])
                inhalt = antwort.content
                self.assertTrue(inhalt.startswith("﻿".encode()), url)
                self.assertGreaterEqual(len(inhalt.decode("utf-8-sig").strip().splitlines()), 2, f"{name}: keine Beispielzeile")
                import_url = reverse(f"admin:{opts.app_label}_{opts.model_name}_import")
                self.assertContains(self.client.get(import_url), "Muster-CSV herunterladen")
                vorschau = self.client.post(import_url, {
                    "resource": nr, "format": 0,
                    "import_file": SimpleUploadedFile("muster.csv", inhalt)})
                self.assertEqual(vorschau.status_code, 200)
                ergebnis = vorschau.context["result"]
                self.assertFalse(ergebnis.has_errors() or ergebnis.has_validation_errors(),
                                 f"{name}: {[e.error for _, es in ergebnis.row_errors() for e in es]}"
                                 f"{[z.error_dict for z in ergebnis.invalid_rows]}")
                formular = vorschau.context["confirm_form"]
                bestaetigt = self.client.post(
                    reverse(f"admin:{opts.app_label}_{opts.model_name}_process_import"),
                    {k: formular[k].value() for k in formular.fields})
                self.assertEqual(bestaetigt.status_code, 302, name)
                geprueft.append(name)
        self.assertGreaterEqual(len(geprueft), 9, geprueft)
        self.assertTrue(Abluft.objects.filter(slug="beispiel-rohrluefter-125").exists())
