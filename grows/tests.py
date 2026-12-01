import io
import shutil
import tempfile
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from stammdaten.models import Duenger, Duengeschema, Hersteller, Lampe, SchemaGabe, SchemaWoche, Sorte, Zelt

from . import analyse, dienste
from .models import EintragFoto, Ernte, Grow, GrowHinweis, Pflanze, TagebuchEintrag, topfhoehe_schaetzen

MEDIA = tempfile.mkdtemp()


def bild_datei(name="foto.png", groesse=(2400, 1200)):
    puffer = io.BytesIO()
    Image.new("RGB", groesse, (76, 175, 80)).save(puffer, "PNG")
    return SimpleUploadedFile(name, puffer.getvalue(), content_type="image/png")


class Basis(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("vedad", password="geheim-12345")
        cls.fremder = get_user_model().objects.create_user("fremd", password="geheim-12345")
        b = Hersteller.objects.create(name="Testbreeder", ist_breeder=True)
        h = Hersteller.objects.create(name="Zeltbau")
        cls.hoch = Sorte.objects.create(slug="t-hoch", name="Hohe Sorte", hersteller=b, max_hoehe_indoor_cm=150,
                                        dauer_tage_min=56, dauer_tage_max=63)
        cls.knapp = Sorte.objects.create(slug="t-knapp", name="Knappe Sorte", hersteller=b,
                                         max_hoehe_indoor_cm=100, dauer_tage_max=63)
        cls.klein = Sorte.objects.create(slug="t-klein", name="Kleine Sorte", hersteller=b,
                                         max_hoehe_indoor_cm=60, dauer_tage_max=63)
        cls.text = Sorte.objects.create(slug="t-text", name="Text Sorte", hersteller=b,
                                        hoehe_hinweis="streckt stark, nicht für niedrige Decken", dauer_tage_max=63)
        cls.textzahl = Sorte.objects.create(slug="t-textzahl", name="Zahl im Text", hersteller=b,
                                            hoehe_hinweis="120–140 cm", dauer_tage_max=63)
        cls.ohne = Sorte.objects.create(slug="t-ohne", name="Ohne Angaben", hersteller=b)
        cls.mittel = Sorte.objects.create(slug="t-mittel", name="Mittelgroß", hersteller=b,
                                          hoehe_hinweis="mittelgroßer, runder Busch", bluetedauer_tage=63)
        cls.schnell = Sorte.objects.create(slug="t-schnell", name="Schnelle Sorte", hersteller=b,
                                           max_hoehe_indoor_cm=60, dauer_tage_max=45)
        cls.auto = Sorte.objects.create(slug="t-auto", name="Auto Sorte", hersteller=b, auto=True,
                                        max_hoehe_indoor_cm=80, dauer_tage_max=98)
        cls.zelt = Zelt.objects.create(slug="t-zelt", name="Zelt 80", hersteller=h, breite_cm=80, tiefe_cm=80,
                                       hoehe_cm=180)
        cls.lampe = Lampe.objects.create(slug="t-lampe", name="LED 240", hersteller=h, leistung_w=240, hoehe_cm=5)

    def grow(self, **kw):
        kw.setdefault("zelt_hoehe_cm", 180)
        return Grow.objects.create(user=self.user, name="Test", geplanter_start=date(2027, 1, 1), **kw)

    def regeln(self, grow):
        return sorted(b.regel for b in analyse.analysieren(grow))


class AnalyseTests(Basis):
    def test_nutzbare_hoehe(self):
        g = self.grow()
        p = dienste.pflanzen_anlegen(g, 1, topf_liter=11)[0]
        self.assertEqual(topfhoehe_schaetzen(11), 25)
        self.assertEqual(analyse.nutzbare_hoehe_cm(g, p), 180 - 25 - 45)  # 110 cm wie im Konzept
        g.lampe = self.lampe
        p.topf_hoehe_cm = 30
        self.assertEqual(analyse.nutzbare_hoehe_cm(g, p), 180 - 30 - (5 + 30 + 5))

    def test_zu_hoch_knapp_text_unbekannt(self):
        g = self.grow()
        for s in (self.hoch, self.knapp, self.klein, self.text, self.ohne, self.mittel):
            dienste.pflanzen_anlegen(g, 1, topf_liter=11, sorte=s)
        befunde = {b.regel: b for b in analyse.analysieren(g)}
        self.assertIn("150 cm", befunde["HOEHE_ZU_HOCH"].text)
        self.assertIn("110 cm", befunde["HOEHE_ZU_HOCH"].text)
        self.assertEqual(befunde["HOEHE_KNAPP"].werte["sorte"], "Knappe Sorte")  # 100 von 110 cm
        self.assertIn("streckt stark", befunde["HOEHE_TEXT"].text)
        unbekannt = [b for b in analyse.analysieren(g) if b.regel == "HOEHE_UNBEKANNT"]
        self.assertEqual(sorted(b.werte["sorte"] for b in unbekannt), ["Mittelgroß", "Ohne Angaben"])

    def test_zahl_im_hoehentext(self):
        self.assertEqual(analyse.sortenhoehe(self.textzahl), (140, "cm"))
        self.assertEqual(analyse.sortenhoehe(self.mittel), (None, None))

    def test_gleiche_sorte_ein_hinweis(self):
        g = self.grow()
        dienste.pflanzen_anlegen(g, 4, topf_liter=11, sorte=self.hoch)
        befunde = [b for b in analyse.analysieren(g) if b.regel == "HOEHE_ZU_HOCH"]
        self.assertEqual(len(befunde), 1)
        self.assertEqual(len(befunde[0].pflanzen), 4)

    def test_trockenzelt_und_gestaffelt(self):
        g = self.grow()
        dienste.pflanzen_anlegen(g, 2, topf_liter=11, sorte=self.klein)     # 63 Tage Blüte
        dienste.pflanzen_anlegen(g, 2, topf_liter=11, sorte=self.schnell)   # 45 Tage Blüte
        trocken = [b for b in analyse.analysieren(g) if b.regel == "TROCKENZELT"][0]
        self.assertEqual(trocken.werte["abstand_tage"], 18)
        self.assertIn("Schnelle Sorte ist voraussichtlich etwa 18 Tage vor Kleine Sorte", trocken.text)
        self.assertIn("14 Tagen", trocken.text)
        # 5 Tage Abstand: nur Info
        Pflanze.objects.filter(grow=g, sorte=self.schnell).update(wachstum_wochen_geplant=6)  # +14 Tage
        self.assertIn("ERNTE_GESTAFFELT", self.regeln(g))
        self.assertNotIn("TROCKENZELT", self.regeln(g))

    def test_auto_photo_mix_und_dauer_unbekannt(self):
        g = self.grow()
        dienste.pflanzen_anlegen(g, 1, topf_liter=11, sorte=self.auto)
        dienste.pflanzen_anlegen(g, 1, topf_liter=11, sorte=self.klein)
        dienste.pflanzen_anlegen(g, 1, topf_liter=11, sorte=self.ohne)
        dienste.pflanzen_anlegen(g, 1, topf_liter=11, sorte_freitext="Mein Klon")
        regeln = self.regeln(g)
        self.assertIn("AUTO_PHOTO_MIX", regeln)
        self.assertEqual(regeln.count("DAUER_UNBEKANNT"), 2)

    def test_platz(self):
        g = self.grow(zelt=self.zelt)  # 0,64 m²
        dienste.pflanzen_anlegen(g, 4, topf_liter=11, sorte=self.klein)
        self.assertNotIn("PLATZ_ZU_KLEIN", self.regeln(g))
        dienste.pflanzen_anlegen(g, 9, topf_liter=11, sorte=self.klein)
        platz = [b for b in analyse.analysieren(g) if b.regel == "PLATZ_ZU_KLEIN"][0]
        self.assertIn("0,64 m²", platz.text)

    def test_ohne_hoehe_fehler(self):
        g = Grow.objects.create(user=self.user, name="x")
        with self.assertRaises(analyse.AnalyseFehler):
            analyse.analysieren(g)

    def test_bestaetigung_bleibt_bis_text_sich_aendert(self):
        g = self.grow()
        dienste.pflanzen_anlegen(g, 1, topf_liter=11, sorte=self.hoch)
        h = analyse.analyse_speichern(g).get(regel="HOEHE_ZU_HOCH")
        dienste.hinweis_bestaetigen(h)
        analyse.analyse_speichern(g)
        self.assertTrue(GrowHinweis.objects.get(pk=h.pk).bestaetigt)
        g.zelt_hoehe_cm = 170  # andere nutzbare Höhe, anderer Text
        g.save()
        analyse.analyse_speichern(g)
        self.assertFalse(GrowHinweis.objects.get(pk=h.pk).bestaetigt)
        g.zelt_hoehe_cm = 400
        g.save()
        analyse.analyse_speichern(g)
        self.assertFalse(GrowHinweis.objects.filter(pk=h.pk).exists())

    def test_starten_nur_wenn_warnungen_bestaetigt(self):
        g = self.grow()
        dienste.pflanzen_anlegen(g, 1, topf_liter=11, sorte=self.hoch)
        with self.assertRaises(dienste.Abgelehnt):
            dienste.grow_starten(g)
        for h in g.offene_warnungen:
            dienste.hinweis_bestaetigen(h)
        dienste.grow_starten(g, date(2027, 1, 2))
        g.refresh_from_db()
        self.assertEqual(g.status, Grow.Status.AKTIV)
        self.assertEqual(g.pflanzen.get().keimung_am, date(2027, 1, 2))


@override_settings(MEDIA_ROOT=MEDIA)
class TagebuchTests(Basis):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def aktiver_grow(self, sorte=None):
        g = self.grow()
        dienste.pflanzen_anlegen(g, 2, topf_liter=11, sorte=sorte or self.klein)
        analyse.analyse_speichern(g)
        for h in g.offene_warnungen:
            dienste.hinweis_bestaetigen(h)
        dienste.grow_starten(g)
        return g

    def test_stretch_und_lampe_nah_auch_ohne_sortenhoehe(self):
        g = self.aktiver_grow(self.ohne)
        p = g.pflanzen.first()
        e = TagebuchEintrag.objects.create(grow=g, pflanze=p, hoehe_cm=60, phase=Pflanze.Phase.BLUETE)
        dienste.nach_eintrag(e)
        p.refresh_from_db()
        self.assertEqual(p.phase, Pflanze.Phase.BLUETE)
        self.assertIsNotNone(p.bluete_ab)
        self.assertTrue(g.hinweise.filter(regel="TB_STRETCH").exists())
        e2 = TagebuchEintrag.objects.create(grow=g, pflanze=p, hoehe_cm=115)
        dienste.nach_eintrag(e2)
        self.assertEqual(list(g.hinweise.filter(regel__startswith="TB_").values_list("regel", flat=True)),
                         ["TB_LAMPE_NAH"])

    def test_ernte_status(self):
        g = self.aktiver_grow()
        p1, p2 = g.pflanzen.all()
        dienste.ernte_gespeichert(Ernte.objects.create(pflanze=p1, nassgewicht_g=400))
        g.refresh_from_db()
        self.assertEqual(g.status, Grow.Status.AKTIV)
        e2 = Ernte.objects.create(pflanze=p2, nassgewicht_g=500, trockengewicht_g=120,
                                  trocken_am=date.today() + timedelta(days=14))
        dienste.ernte_gespeichert(e2)
        g.refresh_from_db()
        self.assertEqual(g.status, Grow.Status.TROCKNUNG)
        self.assertEqual(e2.trocknungsverlust_prozent, 76.0)
        self.assertEqual(e2.gramm_pro_liter, 10.9)
        self.assertEqual(e2.trocknungsdauer_tage, 14)
        e1 = p1.ernte
        e1.trockengewicht_g = 100
        e1.save()
        dienste.ernte_gespeichert(e1)
        g.refresh_from_db()
        self.assertEqual(g.status, Grow.Status.ABGESCHLOSSEN)

    def test_foto_wird_verkleinert(self):
        g = self.aktiver_grow()
        e = TagebuchEintrag.objects.create(grow=g)
        f = EintragFoto.objects.create(eintrag=e, bild=bild_datei())
        with Image.open(f.bild.path) as im:
            self.assertEqual(im.size, (2000, 1000))
            self.assertEqual(im.format, "JPEG")

    def test_vpd(self):
        e = TagebuchEintrag(temperatur_c=25, luftfeuchte_prozent=60)
        self.assertEqual(e.vpd_kpa, 1.27)


@override_settings(MEDIA_ROOT=MEDIA)
class ApiTests(Basis):
    def setUp(self):
        self.api = APIClient()
        token = self.api.post("/api/v1/token/", {"username": "vedad", "password": "geheim-12345"}).data["token"]
        self.api.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def test_ganzer_ablauf(self):
        r = self.api.post("/api/v1/grows/", {"name": "Winter", "zelt": "t-zelt", "lampe": "t-lampe"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        gid = r.data["id"]
        self.assertEqual(r.data["hoehe_cm"], 180)
        r = self.api.post(f"/api/v1/grows/{gid}/pflanzen/", {"anzahl": 2, "topf_liter": 11, "sorte": "t-hoch"},
                          format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual([p["nummer"] for p in r.data], [1, 2])
        self.api.post(f"/api/v1/grows/{gid}/pflanzen/", {"topf_liter": 18, "sorte": "t-schnell"}, format="json")

        r = self.api.post(f"/api/v1/grows/{gid}/starten/")
        self.assertEqual(r.status_code, 409)
        warnungen = [h for h in r.data["hinweise"] if h["schwere"] == "warnung"]
        self.assertEqual(sorted(h["regel"] for h in warnungen), ["HOEHE_ZU_HOCH", "TROCKENZELT"])
        for h in warnungen:
            self.assertTrue(self.api.post(f"/api/v1/hinweise/{h['id']}/bestaetigen/").data["bestaetigt"])
        r = self.api.post(f"/api/v1/grows/{gid}/starten/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "aktiv")

        pid = self.api.get(f"/api/v1/grows/{gid}/pflanzen/").data[0]["id"]
        Duenger.objects.create(slug="t-grow", name="Grow", hersteller=self.zelt.hersteller, produktart="Basis")
        r = self.api.post(f"/api/v1/grows/{gid}/eintraege/", {
            "pflanze": pid, "hoehe_cm": 20, "temperatur_c": 24, "luftfeuchte_prozent": 65, "massnahmen": ["toppen"],
            "duengergaben": [{"duenger": "t-grow", "menge": 2}, {"duenger_freitext": "Cal-Mag", "menge": 0.5}]},
            format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(len(r.data["duengergaben"]), 2)
        eid = r.data["id"]
        r = self.api.post(f"/api/v1/eintraege/{eid}/fotos/", {"bild": bild_datei(), "beschreibung": "Tag 1"},
                          format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(len(self.api.get(f"/api/v1/grows/{gid}/eintraege/").data["results"][0]["fotos"]), 1)

        r = self.api.put(f"/api/v1/pflanzen/{pid}/ernte/", {"geerntet_am": "2027-04-01", "nassgewicht_g": 300},
                         format="json")
        self.assertEqual(r.status_code, 200, r.data)
        r = self.api.post(f"/api/v1/pflanzen/{pid}/rosin/", {"einsatz_g": 10, "ausbeute_g": 2.2, "bewertung": 8},
                          format="json")
        self.assertEqual(r.data["ausbeute_prozent"], 22.0)

    def test_nur_eigene_grows(self):
        g = Grow.objects.create(user=self.fremder, name="fremd", zelt_hoehe_cm=200)
        self.assertEqual(self.api.get(f"/api/v1/grows/{g.pk}/").status_code, 404)
        self.assertEqual(self.api.get("/api/v1/grows/").data["count"], 0)

    def test_hoehe_pflicht(self):
        r = self.api.post("/api/v1/grows/", {"name": "x"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("zelt_hoehe_cm", r.data)

    def test_registrieren_und_samenbanken(self):
        r = APIClient().post("/api/v1/registrieren/", {"username": "neu", "email": "neu@example.org",
                                                         "password": "Gruen-Wachstum-77"})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["token"])
        banken = APIClient().get("/api/v1/samenbanken/").data
        self.assertEqual([b["name"] for b in banken], ["Testbreeder"])


@override_settings(MEDIA_ROOT=MEDIA)
class WebTests(Basis):
    def test_startseite_und_registrierung(self):
        r = self.client.get("/")
        self.assertContains(r, "Kostenlos registrieren")
        r = self.client.post(reverse("registrieren"), {"username": "neu", "email": "neu@example.org",
                                                       "password1": "Gruen-Wachstum-77",
                                                       "password2": "Gruen-Wachstum-77"})
        self.assertRedirects(r, reverse("grows:liste"))
        self.assertRedirects(self.client.get("/"), reverse("grows:liste"))

    def test_assistent(self):
        self.client.force_login(self.user)
        r = self.client.post(reverse("grows:neu"), {"name": "Web", "quelle": "eigen", "zelt_hoehe_cm": 160})
        g = Grow.objects.get(name="Web")
        self.assertRedirects(r, reverse("grows:toepfe", args=[g.pk]))
        self.client.post(reverse("grows:toepfe", args=[g.pk]), {"anzahl": 2, "topf_liter": 11})
        self.assertEqual(g.pflanzen.count(), 2)
        r = self.client.get(reverse("grows:sorten", args=[g.pk]))
        self.assertContains(r, "Testbreeder")
        ps = list(g.pflanzen.order_by("nummer"))
        daten = {"form-TOTAL_FORMS": 2, "form-INITIAL_FORMS": 2}
        for i, (p, s) in enumerate(zip(ps, (self.hoch, self.klein))):
            daten.update({f"form-{i}-id": p.pk, f"form-{i}-sorte": s.pk, f"form-{i}-topf_liter": 11,
                          f"form-{i}-wachstum_wochen_geplant": 4})
        r = self.client.post(reverse("grows:sorten", args=[g.pk]), daten)
        self.assertRedirects(r, reverse("grows:analyse", args=[g.pk]))
        r = self.client.get(reverse("grows:analyse", args=[g.pk]))
        self.assertContains(r, "kann zu hoch für dein Zelt werden")
        self.assertContains(r, "Zur Kenntnis genommen")
        r = self.client.post(reverse("grows:starten", args=[g.pk]))
        g.refresh_from_db()
        self.assertEqual(g.status, Grow.Status.PLANUNG)
        for h in g.offene_warnungen:
            self.client.post(reverse("grows:bestaetigen", args=[h.pk]))
        r = self.client.post(reverse("grows:starten", args=[g.pk]))
        self.assertRedirects(r, reverse("grows:detail", args=[g.pk]))
        r = self.client.post(reverse("grows:eintrag_neu", args=[g.pk]), {
            "pflanze": ps[0].pk, "zeitpunkt": "2027-01-05T10:00", "hoehe_cm": "12", "temperatur_c": "24",
            "gaben-TOTAL_FORMS": 1, "gaben-INITIAL_FORMS": 0, "gaben-0-duenger_freitext": "Bio Grow",
            "gaben-0-menge": "2", "gaben-0-einheit": "ml/l", "fotos": [bild_datei("a.png"), bild_datei("b.png")]})
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)
        e = g.eintraege.get()
        self.assertEqual(e.fotos.count(), 2)
        self.assertEqual(e.duengergaben.get().duenger_name, "Bio Grow")
        r = self.client.get(reverse("grows:detail", args=[g.pk]))
        self.assertContains(r, "Bio Grow 2 ml/l")
        r = self.client.post(reverse("grows:ernte", args=[ps[0].pk]), {"geerntet_am": "2027-04-01",
                                                                         "nassgewicht_g": "350"})
        self.assertRedirects(r, reverse("grows:detail", args=[g.pk]))
        self.assertEqual(ps[0].ernte.nassgewicht_g, 350)

    def test_schema_vorschlag(self):
        schema = Duengeschema.objects.create(slug="t-schema", name="Schema", hersteller=self.zelt.hersteller)
        d = Duenger.objects.create(slug="t-d", name="Grow A", hersteller=self.zelt.hersteller, produktart="Basis")
        w = SchemaWoche.objects.create(schema=schema, woche_nr=0, phase="Wachstum", label="Woche 1")
        SchemaGabe.objects.create(woche=w, duenger=d, menge=1.5)
        g = self.grow(duengeschema=schema)
        dienste.pflanzen_anlegen(g, 1, topf_liter=11, sorte=self.klein)
        dienste.grow_starten(g)
        self.client.force_login(self.user)
        r = self.client.get(reverse("grows:eintrag_neu", args=[g.pk]) + "?schema=1")
        self.assertContains(r, "Vorschlag aus")
        self.assertEqual(r.context["gaben"].forms[0].initial["duenger"], d.pk)

    def test_fremder_grow_404(self):
        g = Grow.objects.create(user=self.fremder, name="fremd", zelt_hoehe_cm=200)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("grows:analyse", args=[g.pk])).status_code, 404)

    def test_login_pflicht(self):
        r = self.client.get(reverse("grows:liste"))
        self.assertRedirects(r, f"{reverse('login')}?next={reverse('grows:liste')}")
