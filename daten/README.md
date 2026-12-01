# Sorten-Stammdaten für Seed2Harvest

Stand: 01.12.2026 · Breeder: Ethos Genetics, Humboldt Seed Company, Anesia Seeds

## Dateien
| Datei | Inhalt |
|---|---|
| `sorten_stammdaten.json` / `.csv` | Aktuell erhältliche Sorten mit allen Detailfeldern (Seed-Daten für die API) |
| `sorten_katalog_komplett.json` / `.csv` | Alle Sorten der drei Breeder (aktuell 399) mit Basisdaten (Name, Auto, Fem/Reg, Herkunft, Blütedauer) |

Die CSV-Dateien sind UTF-8 mit `;` als Trennzeichen, damit Excel sie direkt öffnet. Listen (Geschmack, Terpene, Quellen) sind mit `|` getrennt.
Die `id` ist ein stabiler Slug (`breeder-sortenname`) und in beiden Dateien gleich, damit sich Details und Katalog verknüpfen lassen.

## Felder (Detaildatei)
- `auto` (bool): Autoflower ja/nein. `feminisiert` / `regulaer` (bool): welche Samenarten es gibt
- `genetik`: Kreuzung, `dominanz`, `indica_prozent` / `sativa_prozent`
- `dauer_tage_min` / `dauer_tage_max` mit `dauer_bezug`: bei Photoperioden = Blüte, bei Autos = Samen bis Ernte
- `max_hoehe_indoor_cm` / `max_hoehe_outdoor_cm` plus `hoehe_hinweis` als Text, wenn der Breeder nur „mittel“ o. ä. angibt
- `hoehe_kategorie`: klein / mittel / mittel-hoch / hoch. Wird aus der cm-Angabe abgeleitet (indoor ≤100 cm klein, ≤150 cm mittel, sonst hoch), sonst aus dem Hinweistext. Leer, wenn nichts bekannt ist
- `ertrag_indoor_g_m2`, `ertrag_outdoor_g_pflanze`, `thc_min_prozent`, `thc_max_prozent`
- `geschmack`, `terpene` (Listen)
- `rosin_tauglichkeit` (1–10), `rosin_ist_einschaetzung` (immer true), `rosin_begruendung`
- `bild_url`, `bild_lizenz`: bewusst leer, nur Bilder mit Erlaubnis eintragen
- `quellen`: URLs

## Rosin-Skala (eigene Einschätzung)
Die Breeder geben selten eine Rosin-Bewertung an. Die Werte sind aus Breeder- und Shop-Angaben abgeleitet:
- **9–10**: ausdrücklich als starker Washer/Solventless-Sorte beschrieben oder mit Rosin-Ausbeute angegeben (z. B. Purpz ~5 %, Jelly Donutz „huge washer“, MAC „Bubble Hash“)
- **7–8**: sehr starke Harz- oder Trichombildung bzw. „für Extraktion geeignet“
- **5–6**: harzig, aber keine Extraktionsangaben (Standardwert bei fehlenden Daten)
- **1–4**: Hinweise auf wenig Harz oder schwache Ausbeute (bisher keine Sorte)
Autoflower sind tendenziell etwas niedriger eingestuft.

## Hinweise
- Alle Werte stammen aus Breeder- oder Shop-Beschreibungen und sind nicht unabhängig geprüft. THC-Angaben sind oft Marketing-Höchstwerte.
- Für Humboldt stammen viele Werte aus dem offiziellen Katalog. Die Blütedauer bezieht sich dort auf den Outdoor-Anbau in Kalifornien.
- Ethos gibt den Ertrag in g/sq ft an. Ich habe den Höchstwert in g/m² umgerechnet (×10,76).
- Höhenangaben in cm gibt es fast nur bei Anesia (62 von 68 Sorten). Ethos und Humboldt veröffentlichen keine cm-Werte, nur Beschreibungen wie „mittel“ oder „hoch“.
- Stand Detaildatei: 245 Sorten (Humboldt 100, Anesia 68, Ethos 77), davon 52 Autos. Die übrigen Katalogsorten sind meist reguläre Samen, ältere Sorten oder Sorten ohne veröffentlichte Daten.

## Annahme bei Höhen
SeedFinder nennt oft zwei Höhenbereiche ohne Zuordnung, z. B. 120–150 cm und 150–200 cm. Den kleineren Bereich habe ich als Indoor-, den größeren als Outdoor-Höhe übernommen, jeweils mit dem Höchstwert.
- Humboldt-Werte stammen jetzt größtenteils direkt von humboldtseedcompany.com. „Wash bis 3 %“ ist dort ein Standard-Hinweis des Breeders.

## Quellen
- SeedFinder Breeder-Listen: https://seedfinder.eu/en/database/breeder/ethos-genetics · https://seedfinder.eu/de/database/breeder/humboldt-seed-company · https://seedfinder.eu/en/database/breeder/anesia-seeds
- Humboldt Seed Company Katalog: https://humboldtseedcompany.com/wp-content/uploads/2019/12/CATALOGUE-single-sheet_26-PROOF-2.pdf
- Humboldt Seed Company Produktseiten: https://humboldtseedcompany.com/
- Zamnesia (Anesia Seeds): https://www.zamnesia.com/35-cannabissamen/511-anesia-seeds
- Einzelquellen pro Sorte im Feld `quellen`

---

# Hardware- und Dünger-Stammdaten

Stand: 01.12.2026 · Hersteller: AC Infinity, VIVOSUN, SANlight (Hardware) · Hesi, BioBizz (Dünger)

## Dateien
| Datei | Inhalt |
|---|---|
| `hardware_zelte.json` / `.csv` | 21 Zelte: AC Infinity CLOUDLAB (14), VIVOSUN Standard (7) |
| `hardware_lampen.json` / `.csv` | 34 LED-Lampen: AC Infinity IONFRAME/IONBOARD/IONPRIME, SANlight EVO 1.5 und Q-Serie Gen2, VIVOSUN VS, VSFL-Bars und AeroLight |
| `duenger_produkte.json` / `.csv` | 27 Dünger und Zusätze: Hesi (14), BioBizz (13) |
| `duenger_schemata.json` | 7 Hersteller-Düngeschemata mit Wochen und Gaben (verschachtelt, für die API) |
| `duenger_schemata_wochen.csv` | Dieselben Schemata flach: eine Zeile pro Woche und Produkt |

Gleiches Format wie bei den Sorten: CSV in UTF-8 mit `;`, Listen mit `|`, Flächenmaße als `Breite×Tiefe` in cm. `id` ist ein stabiler Slug (`hersteller-modell`).
`bild_url` und `bild_lizenz` sind überall leer.

## Lesart „Visosun“
Ich habe **VIVOSUN** genommen. Der Name ist am nächsten an „Visosun“, und VIVOSUN baut sowohl Zelte als auch Lampen. Viparspectra und Mars Hydro sind nicht enthalten.
SANlight baut keine Zelte, deshalb gibt es von SANlight nur Lampen.

## Felder Zelte
- `breite_cm`, `tiefe_cm`, `hoehe_cm`, `grundflaeche_m2` sowie die Zoll-Werte (`*_in`). AC Infinity gibt Zoll an, die cm-Werte sind umgerechnet (außer CLOUDLAB 422 mit offiziell 60×60×120 cm)
- `material_aussen` (z. B. Oxford 2000D), `material_innen` (Mylar), `gestaenge`, `max_last_kg`, `zweikammer`

## Felder Lampen
- `leistung_w`: tatsächliche Leistungsaufnahme
- `ppf_umol_s`: nur wenn der Hersteller es angibt (nur SANlight). `ppf_berechnet_umol_s` = Leistung × Effizienz, wenn die Effizienz für die ganze Leuchte gilt (VIVOSUN)
- `effizienz_umol_j` mit `effizienz_bezug`: `Leuchte`, `Diode` (AC Infinity 3,14 gilt nur für die einzelne Diode) oder `Leuchte (berechnet PPF/W)` bei SANlight
- `ppfd_max_umol_m2_s` mit `ppfd_hinweis` (Messabstand)
- `abdeckung_bluete_cm` / `_m2`, `abdeckung_wachstum_cm` / `_m2`, `abdeckung_hinweis`. ft-Angaben sind in cm umgerechnet. Bei SANlight ist die Fläche **pro Leuchte** aus der Zeltempfehlung abgeleitet (z. B. 2× EVO 4-120 für 120×120 cm → 120×60 je Leuchte)
- `dimmbar`, `dimm_bereich`, `dimm_hinweis`, Maße, `gewicht_kg`, `dioden`, `lebensdauer_h`, `ip_schutz`

## Felder Dünger
- `produktart`: Basisdünger, Booster, Blütestimulator, Wurzelstimulator, Enzympräparat, Mikroorganismen, pH-Regulator …
- `phasen` (Steckling/Wachstum/Blüte), `substrate` (Erde/Coco/Hydro)
- `npk_n`, `npk_p`, `npk_k` als Zahlen plus `npk_text` im Originalformat. null = nicht gefunden
- `dosierung_min` / `dosierung_max` mit `dosierung_einheit` (meist ml/l, Microbes g/l, SuperVit Tropfen/4,5 l)
- `organisch`: BioBizz ja, Hesi-Bio-Linie ja, klassische Hesi-Linie nein (mineralisch). null = nicht geklärt

## Düngeschemata
Pro Schema: `wochen[]` mit `woche_nr` (fortlaufend ab 0), `phase` (Steckling/Wachstum/Blüte/Spülen/Ernte), `label` wie im Original, `licht_h`, `ec_ms_cm` und `gaben[]` mit `duenger_id`, `menge`, `einheit`.
`alternative_zu` markiert Produkte, die man statt eines anderen gibt (BioBizz Fish·Mix statt Bio·Grow).
- **Hesi Erde / Coco / Hydro**: 2 Wochen Wachstum (wiederholbar) + 7 Wochen Blüte + 1 Woche Spülen. Booster (Wurzel-Complex, PowerZyme, Boost, SuperVit) sind eingetragen. EC nur als Händlerhinweis im Schema-Text
- **BioBizz Light·Mix/Coco·Mix, All·Mix** (Schema 2020) und **Light·Mix/All·Mix Peat Free** (Schema 2025): Anzucht, Wachstum (Dauer frei), Blüte 1–8, Woche 9 Wasser, Woche 10 Ernte
- Die Lichtstunden (18 h / 12 h) sind Standardwerte, keine Herstellerangabe pro Woche
- Für Autoflower gibt es von beiden Herstellern kein eigenes Schema

## Hinweise und Lücken
- AC Infinity veröffentlicht kein PPF in µmol/s, nur PPFD-Spitzenwerte und die Dioden-Effizienz. Bei IONBOARD fehlen Effizienz und Dimmung
- SANlight gibt Leistung und PPF pro Baureihe (EVO 3/4/5/6) an. Länge und Gewicht habe ich in Datenblatt-Reihenfolge den Modellen zugeordnet (passt bei EVO 4-120 zur Produktseite). Bei der Q-Serie ist auch die PPF-Zuordnung abgeleitet
- VIVOSUN: 7 Lampen mit belastbaren Daten (VS1000, VS2000, VSFL4300, VSFL6450, AeroLight 320/350/850 W). Die übrigen Leistungsstufen (z. B. AeroLight 120/180/240/550 W) stehen auf den Shopseiten ohne eigene Daten. Bei den VSFL-Bars fehlen Gewicht, Lebensdauer und IP-Schutz, beim VSFL4300 auch die Maße
- Hesi: Das offizielle PDF war nicht lesbar. Die Wochenwerte stammen von zwei Händlerseiten, die übereinstimmend das Hesi-Schema 2022 wiedergeben. NPK fehlt für Hesi Coco, Hydro Wuchs/Blüte, Wurzel-Complex, PowerZyme und SuperVit
- BioBizz: Wochenwerte direkt aus den Hersteller-PDFs. Fish·Mix-NPK (4-0-3) stammt von einem US-Händler. Das EU-Etikett kann abweichen

## Annahme bei Höhen
SeedFinder nennt oft zwei Höhenbereiche ohne Zuordnung, z. B. 120–150 cm und 150–200 cm. Den kleineren Bereich habe ich als Indoor-, den größeren als Outdoor-Höhe übernommen, jeweils mit dem Höchstwert.
- Humboldt-Werte stammen jetzt größtenteils direkt von humboldtseedcompany.com. „Wash bis 3 %“ ist dort ein Standard-Hinweis des Breeders.

## Quellen Hardware und Dünger
- AC Infinity: https://acinfinity.com/blog/best-led-grow-lights-how-to-choose-the-right-ac-infinity-grow-light/ · https://acinfinity.com/cloudlab-422-advance-grow-tent-2x2-thickest-poles-and-canvas-24-x-24-x-48/ · https://www.sylvane.com/products/ac-infinity-ionframe-evo-commercial-led-grow-light · https://trimleaf.com/collections/ac-infinity-cloudlab
- SANlight: https://cdn.shopify.com/s/files/1/0504/4713/files/Datasheet_EVO-Series_1.5_-_US_1.pdf · https://www.sanlight.com/en/product/evo-4-120-1-5/ · https://bloomtech.de/mediafiles/PDF/Sanlight_Evo-Serie.pdf · https://www.growmart.de/mediafiles/Sonstiges/SANlight/sanlight-q-serie-gen-2-datenblatt-de-en.pdf
- VIVOSUN: https://vivosun.com/en-DE/list/21 und die Produktseiten im Feld `quellen`
- Hesi: https://www.growamrhein.de/blogs/news/hesi-duengeschema-erde-coco-hydro · https://seedsupplier.de/blogs/seed-supplier-academy/hesi-duengeschema · https://cdn.shopify.com/s/files/1/1394/1353/files/HESI_Soil_Grow_Schedule.pdf
- BioBizz: https://www.biobizz.com/wp-content/uploads/2020/01/Nutrient-Schedule-EN-2020.pdf · https://biobizz.com/wp-content/uploads/2025/05/Nutrient-Schedule-EN-PF-2025.pdf · https://www.growell.co.uk/blogs/hints-tips/biobizz-grow-as-nature-intended
