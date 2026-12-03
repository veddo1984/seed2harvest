# Seed2Harvest – Backend (Django)

Erster Baustein der Grow-App: **Admin-Oberfläche für Stammdaten** (Sorten/Samen, Zelte, Lampen, Abluft,
Dünger, Düngeschemata, Hersteller/Breeder) mit **CSV-/Excel-Import und -Export** sowie der **Benutzerverwaltung**.
Dazu eine erste **Lese-API** (`/api/v1/…`) als Grundlage für die spätere Android-App.

Technik: Django 5.2, Django REST Framework, django-import-export. Datenbank lokal: SQLite.

## Lokal starten

Voraussetzung: Python 3.11 oder neuer. Die Stammdaten-Dateien liegen im Ordner `daten/`
(andernfalls wird `../stammdaten` verwendet, oder beim Laden `--ordner <pfad>` angeben).

```bash
cd seed2harvest
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate           # Datenbank anlegen (db.sqlite3)
python manage.py stammdaten_laden  # alle Stammdaten aus daten/ importieren
python manage.py createsuperuser   # Admin-Zugang anlegen
python manage.py runserver
```

Neue Version holen: im Ordner `git pull`, dann `python manage.py migrate` und den Server neu starten.

Dann im Browser öffnen: <http://127.0.0.1:8000/> (Webseite) und <http://127.0.0.1:8000/admin/> (Verwaltung)

`stammdaten_laden` kann jederzeit erneut laufen. Einträge mit gleicher `id` werden aktualisiert, nichts wird doppelt angelegt.

## Admin

| Bereich | Inhalt |
|---|---|
| Sorten / Samen | 399 Sorten aus dem Katalog, davon 245 mit Details (Genetik, Dauer, Höhe in cm oder Höhenklasse, Ertrag, THC, Geschmack, Terpene, Rosin) |
| Zelte | 21 Zelte (AC Infinity, VIVOSUN), Grundfläche wird bei Bedarf aus Breite × Tiefe berechnet |
| Lampen | 34 LED-Lampen (AC Infinity, SANlight, VIVOSUN) |
| Abluft | Rohrventilatoren usw. (Durchmesser, m³/h, Watt, dB, EC-Motor, regelbar). Noch leer, per Formular oder CSV füllen |
| Dünger | 27 Produkte (Hesi, BioBizz) |
| Düngeschemata | 7 Schemata mit Wochen und Gaben. Wochen werden im Schema bearbeitet, Gaben pro Woche |
| Düngeschema-Gaben (CSV-Import) | flache Liste aller Gaben, für Import/Export im Format `duenger_schemata_wochen.csv` |
| Hersteller / Breeder | werden beim Import automatisch angelegt |
| Benutzerverwaltung → Benutzer | alle registrierten Benutzer mit Filtern (aktiv, Staff, Registrierungsdatum) |

In jeder Liste gibt es Suche, Filter, „aktiv“ direkt umschaltbar (inaktive Einträge liefert die API nicht aus)
und die Knöpfe **Importieren** und **Exportieren**.

## CSV-Import

Auf der **Startseite des Admins** steht oben die Tabelle **„CSV-Import (Datei-Import)“** mit allen Kategorien:
pro Kategorie **⬇ Muster laden** (Muster-CSV mit allen Spalten und Beispielzeilen) und **Datei importieren**.
Dieselben Knöpfe gibt es in jeder Liste (**Muster-CSV**, **Importieren**, **Exportieren**) und auf der Import-Seite.

Ablauf: Muster laden → in Excel ausfüllen (Kopfzeile nicht ändern, Beispielzeilen ersetzen) → Datei importieren
→ Vorschau prüfen → „Import bestätigen“.

Kategorien mit Import: Sorten/Samen (Details und Katalog), Zelte, Lampen, Abluft, Dünger, Düngeschemata,
Düngeschema-Gaben, Hersteller/Breeder.


- Format wie die Dateien in `stammdaten/`: UTF-8, Trennzeichen `;` (Komma wird auch erkannt), Listen mit `|`,
  Maße als `61×122` (auch `61x122`), Wahrheitswerte `true/false` (auch `ja/nein`, `1/0`).
  Dezimalzahlen dürfen ein Komma haben (`31,5`), Excel-Dateien (.xlsx) gehen auch.
- Die Spalte `id` ist der Schlüssel: vorhandene IDs werden aktualisiert, neue angelegt. Fehlende Spalten bleiben unverändert.
- Vor dem Speichern zeigt der Admin eine Vorschau mit Neu/Geändert/Fehler je Zeile. Erst „Import bestätigen“ speichert.
- Bei Sorten gibt es zwei Import-Varianten (Auswahl „Ressource“): **Sorten mit Details** (`sorten_stammdaten.csv`)
  und **Sortenkatalog** (`sorten_katalog_komplett.csv`, nur Basisdaten, Details bleiben erhalten).
- Am einfachsten ist eine Vorlage: erst **Exportieren**, in Excel bearbeiten oder Zeilen ergänzen, dann **Importieren**.

Abluft-Vorlage (Kopfzeile):

```
id;name;hersteller;serie;bauart;durchmesser_mm;luftleistung_m3_h;leistung_w;geraeusch_db;ec_motor;regelbar;steuerung;gewicht_kg;hinweis;bild_url;bild_lizenz;quellen
```
`bauart`: Rohrventilator, Radialventilator, Boxventilator oder Sonstige.

## Webseite: Grow planen und Tagebuch

Die Startseite (`/`) zeigt Besuchern Anmelden und Registrieren, angemeldete User landen bei **Meine Grows**.

1. **Zelt**: aus den Stammdaten wählen oder eigene Maße (Pflicht ist nur die Höhe), optional Lampe, Abluft, Düngeschema.
2. **Töpfe**: Anzahl und Liter (alle gleich) oder einzeln, optional mit Topfhöhe.
3. **Sorten**: pro Topf erst Samenbank, dann Sorte, oder eine eigene Sorte als Freitext.
4. **Analyse**: Hinweise mit „Zur Kenntnis genommen“. Erst wenn alle Warnungen bestätigt sind, lässt sich der Grow starten.

Danach: Tagebuch-Einträge (Höhe, Maßnahmen, Klima, VPD, Wasser, pH, EC, Dünger mit Vorschlag aus dem Schema, Fotos),
Ernte (Nass- und Trockengewicht, berechneter Trocknungsverlust, g/L, g/W) und Rosin-Pressungen mit Bewertung 1–10.

### Analyse-Regeln (`grows/analyse.py`)

Nutzbare Höhe = Zelthöhe − Topfhöhe (Angabe oder aus Litern geschätzt) − Lampe (aus den Stammdaten, sonst 10 cm)
− 30 cm Abstand − 5 cm Aufhängung. Die Höhe der Sorte kommt aus `max_hoehe_indoor_cm`, sonst aus einer Zahl in
`hoehe_hinweis` („120–140 cm“), sonst aus Stichworten wie „streckt stark“.

| Regel | Art | Wann |
|---|---|---|
| HOEHE_ZU_HOCH / HOEHE_KNAPP | Warnung | Sortenhöhe über bzw. ab 90 % der nutzbaren Höhe |
| HOEHE_TEXT | Warnung | nur Text, der auf große Pflanzen hinweist |
| HOEHE_UNBEKANNT | Info | keine Höhenangabe |
| TROCKENZELT | Warnung | Erntetermine mehr als 7 Tage auseinander |
| ERNTE_GESTAFFELT | Info | 3 bis 7 Tage auseinander |
| AUTO_PHOTO_MIX | Warnung | Autoflower und photoperiodische Sorten im selben Zelt |
| DAUER_UNBEKANNT | Info | keine Dauer bekannt |
| PLATZ_ZU_KLEIN | Warnung | Töpfe brauchen mehr Fläche als das Zelt hat |
| TB_STRETCH / TB_LAMPE_NAH | Warnung | im Tagebuch: zu Blütebeginn über 50 % der nutzbaren Höhe bzw. an der Lampe |

Die Schwellwerte stehen in `config/settings.py` unter `GROW_ANALYSE`.
Ändert sich der Text eines bestätigten Hinweises (z. B. anderes Zelt), muss er neu bestätigt werden.

Fotos werden unter `media/` gespeichert (max. 10 MB, automatisch auf 2000 px verkleinert).
„Passwort vergessen“ schreibt die E-Mail lokal nur in die Konsole.

## API

### Grows (nur angemeldet, jeder sieht nur seine eigenen)

Anmeldung für die App: `POST /api/v1/token/` mit `username` und `password`, danach Header
`Authorization: Token <token>`. Neues Konto: `POST /api/v1/registrieren/` (liefert direkt den Token).

| Methode | Pfad | Zweck |
|---|---|---|
| GET, POST | `/api/v1/grows/` | Grows auflisten, anlegen (`zelt` als Stammdaten-ID oder `zelt_hoehe_cm`) |
| GET, PATCH, DELETE | `/api/v1/grows/<id>/` | Grow ansehen, ändern |
| GET, POST | `/api/v1/grows/<id>/pflanzen/` | Töpfe; POST mit `anzahl` legt mehrere gleiche an |
| PATCH, DELETE | `/api/v1/pflanzen/<id>/` | Pflanze ändern |
| POST | `/api/v1/grows/<id>/analyse/` | Analyse rechnen, liefert alle Hinweise |
| GET | `/api/v1/grows/<id>/hinweise/` | Hinweise |
| POST | `/api/v1/hinweise/<id>/bestaetigen/` | „Zur Kenntnis genommen“ |
| POST | `/api/v1/grows/<id>/starten/` | Start, 409 solange Warnungen offen sind |
| GET, POST | `/api/v1/grows/<id>/eintraege/` | Tagebuch (`?pflanze=`, `?von=`, `?bis=`), mit `duengergaben` |
| GET, PATCH, DELETE | `/api/v1/eintraege/<id>/` | Eintrag |
| POST | `/api/v1/eintraege/<id>/fotos/` | Foto hochladen (multipart: `bild`, `beschreibung`) |
| GET, PATCH, DELETE | `/api/v1/fotos/<id>/` | Foto |
| GET, PUT, PATCH | `/api/v1/pflanzen/<id>/ernte/` | Ernte |
| GET, POST | `/api/v1/pflanzen/<id>/rosin/` | Rosin-Pressungen; `/api/v1/rosin/<id>/` zum Ändern |
| GET | `/api/v1/samenbanken/` | Breeder mit Sorten (für die Sortenwahl) |

### Stammdaten (nur lesen)

`/api/v1/sorten/`, `/zelte/`, `/lampen/`, `/abluft/`, `/duenger/`, `/duengeschemata/` – jeweils auch `/<id>/`.
Filter: `?hersteller=Hesi`, `?suche=cookies`, bei Sorten `?auto=true`, `?feminisiert=true`, `?hat_details=true`.
Schreiben ist nur angemeldet möglich und aktuell nicht freigeschaltet. Die API ist mit DRF im Browser durchklickbar.

## Tests

```bash
python manage.py test
```

## Projektaufbau

```
config/        Einstellungen und URLs
accounts/      eigenes Benutzermodell (Anzeigename, Bio – für Forum/App erweiterbar)
stammdaten/    Modelle, Admin, CSV-Import (resources.py), API (api.py), Befehl stammdaten_laden
grows/         Grow-Planung, Analyse (analyse.py), Tagebuch, Ernte, Rosin: Modelle, API (api.py), Webseiten (views.py)
templates/     Startseite, Login/Registrierung, Admin-Branding
static/        Logo, Favicon, Farben; vendor/ mit Bootstrap 5.3, Bootstrap Icons und Chart.js (lokal, kein CDN nötig)
```

Für den Produktivbetrieb später: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0` und `DJANGO_ALLOWED_HOSTS` setzen
und PostgreSQL statt SQLite verwenden.
