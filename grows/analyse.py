"""Analyse eines Grow-Plans: Höhe, Erntezeitpunkte, Lichtbedarf, Platz.

`analysieren(grow)` liefert eine Liste von Befunden (ohne Datenbankzugriff außer Lesen),
`analyse_speichern(grow)` gleicht sie mit den gespeicherten Hinweisen ab. Bestätigungen bleiben
erhalten, solange sich der Text eines Hinweises nicht ändert.

Die Schwellwerte stehen in settings.GROW_ANALYSE und lassen sich dort anpassen.
"""
import re
from dataclasses import dataclass, field

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import GrowHinweis, Pflanze, erntetag_schaetzen, topfflaeche_m2

STANDARD = {
    "LAMPE_HOEHE_CM": 10,          # wenn keine Lampe gewählt ist
    "LAMPE_ABSTAND_CM": 30,        # Mindestabstand Lampe – Pflanzenspitze
    "AUFHAENGUNG_CM": 5,
    "HOEHE_KNAPP_PROZENT": 90,
    "ERNTE_ABSTAND_WARNUNG_TAGE": 7,   # mehr als das: Trockenzelt nötig
    "ERNTE_ABSTAND_INFO_TAGE": 3,      # ab hier: Info „gestaffelte Ernte“
    "TROCKNUNG_TAGE": 14,
    "KEIMUNG_TAGE": 7,
    "STRETCH_ANTEIL_PROZENT": 50,      # Tagebuch: Höhe bei Blütebeginn über diesem Anteil der nutzbaren Höhe
}

WARNUNG = GrowHinweis.Schwere.WARNUNG
INFO = GrowHinweis.Schwere.INFO

# Stichworte im Höhentext des Breeders, die auf große Pflanzen hindeuten
HOCH_MUSTER = re.compile(r"hoch|wüchsig|streckt|hohe decke|\bgroße|\bgroß\b|größer|riesig|lange internodien|über \d",
                         re.IGNORECASE)
NICHT_HOCH_MUSTER = re.compile(r"mittelgroß|nicht hoch|kompakt", re.IGNORECASE)
ZAHL_MUSTER = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:[–-]\s*(\d+(?:[.,]\d+)?)\s*)?(cm|m)\b", re.IGNORECASE)


def einstellung(name):
    return getattr(settings, "GROW_ANALYSE", {}).get(name, STANDARD[name])


@dataclass
class Befund:
    regel: str
    schwere: str
    titel: str
    text: str
    schluessel: str = ""
    pflanzen: list = field(default_factory=list)
    werte: dict = field(default_factory=dict)

    def __post_init__(self):
        self.schluessel = self.schluessel or self.regel


# ---------------------------------------------------------------- Höhe

def lampenraum_cm(grow):
    lampe_h = grow.lampe.hoehe_cm if grow.lampe and grow.lampe.hoehe_cm else einstellung("LAMPE_HOEHE_CM")
    return round(lampe_h + einstellung("LAMPE_ABSTAND_CM") + einstellung("AUFHAENGUNG_CM"))


def nutzbare_hoehe_cm(grow, pflanze):
    if not grow.hoehe_cm:
        return None
    return grow.hoehe_cm - pflanze.topf_hoehe - lampenraum_cm(grow)


def sortenhoehe(sorte):
    """(cm, art): art ist 'cm' (Zahl bekannt), 'text' (nur „wird hoch“), oder None (nichts bekannt)."""
    if sorte is None:
        return None, None
    if sorte.max_hoehe_indoor_cm:
        return sorte.max_hoehe_indoor_cm, "cm"
    hinweis = sorte.hoehe_hinweis or ""
    if "outdoor" not in hinweis.lower():
        for m in ZAHL_MUSTER.finditer(hinweis):
            wert = float((m.group(2) or m.group(1)).replace(",", "."))
            cm = wert * 100 if m.group(3).lower() == "m" else wert
            if 20 <= cm <= 500:
                return round(cm), "cm"
    if HOCH_MUSTER.search(hinweis) and not NICHT_HOCH_MUSTER.search(hinweis):
        return None, "text"
    return None, None


def sorten_gruppen(pflanzen):
    """Pflanzen nach Sorte gruppieren (gleiche Sorte = ein Hinweis)."""
    gruppen = {}
    for p in pflanzen:
        key = f"sorte:{p.sorte_id}" if p.sorte_id else f"frei:{p.sorte_freitext.strip().lower() or p.pk}"
        gruppen.setdefault(key, []).append(p)
    return gruppen


def liste(namen):
    namen = list(dict.fromkeys(namen))
    return namen[0] if len(namen) == 1 else ", ".join(namen[:-1]) + " und " + namen[-1]


def hoehe_pruefen(grow, pflanzen):
    befunde = []
    knapp = einstellung("HOEHE_KNAPP_PROZENT") / 100
    for key, gruppe in sorten_gruppen(pflanzen).items():
        p0 = gruppe[0]
        name = p0.sorte_name
        nutzbar = min(nutzbare_hoehe_cm(grow, p) for p in gruppe)
        cm, art = sortenhoehe(p0.sorte)
        ids = [p.pk for p in gruppe]
        werte = {"sorte": name, "nutzbar_cm": nutzbar, "sorte_cm": cm,
                 "zelt_cm": grow.hoehe_cm, "lampenraum_cm": lampenraum_cm(grow)}
        if art == "cm" and cm > nutzbar:
            befunde.append(Befund(
                "HOEHE_ZU_HOCH", WARNUNG, f"Vorsicht, {name} kann zu hoch für dein Zelt werden",
                f"{name} wird laut Breeder bis zu {cm} cm hoch, in deinem Zelt sind etwa {nutzbar} cm nutzbar. "
                "Plane Toppen, LST oder eine kürzere Wachstumsphase ein.",
                f"HOEHE_ZU_HOCH:{key}", ids, werte))
        elif art == "cm" and cm >= nutzbar * knapp:
            befunde.append(Befund(
                "HOEHE_KNAPP", WARNUNG, f"Bei {name} könnte es knapp werden",
                f"{name} erreicht bis zu {cm} cm, nutzbar sind etwa {nutzbar} cm. "
                "Behalte den Abstand zur Lampe im Blick.",
                f"HOEHE_KNAPP:{key}", ids, werte))
        elif art == "text":
            befunde.append(Befund(
                "HOEHE_TEXT", WARNUNG, f"Vorsicht, {name} wird als hochwüchsig beschrieben",
                f"Der Breeder schreibt: „{p0.sorte.hoehe_hinweis}“. Eine genaue Höhe ist nicht bekannt. "
                f"In deinem Zelt sind etwa {nutzbar} cm nutzbar. Plane Toppen oder LST ein und trag die Höhe "
                "regelmäßig im Tagebuch ein.",
                f"HOEHE_TEXT:{key}", ids, werte))
        elif art is None:
            befunde.append(Befund(
                "HOEHE_UNBEKANNT", INFO, f"Keine Höhenangabe für {name}",
                f"Für {name} gibt es keine Höhenangabe, deshalb können wir nicht prüfen, ob sie ins Zelt passt "
                f"(nutzbar sind etwa {nutzbar} cm). Trag die Höhe regelmäßig im Tagebuch ein, dann warnen wir "
                "rechtzeitig.",
                f"HOEHE_UNBEKANNT:{key}", ids, werte))
    return befunde


# ---------------------------------------------------------------- Erntezeit

def ernte_pruefen(grow, pflanzen):
    befunde = []
    start = grow.startdatum
    termine = {}
    for key, gruppe in sorten_gruppen(pflanzen).items():
        for p in gruppe:
            tag = erntetag_schaetzen(p, start, einstellung("KEIMUNG_TAGE"))
            if tag is None:
                if not any(b.schluessel == f"DAUER_UNBEKANNT:{key}" for b in befunde):
                    befunde.append(Befund(
                        "DAUER_UNBEKANNT", INFO, f"Keine Dauer für {p.sorte_name} bekannt",
                        f"Für {p.sorte_name} ist keine Dauer bekannt. Sie ist deshalb nicht in der "
                        "Erntezeit-Prüfung enthalten.",
                        f"DAUER_UNBEKANNT:{key}", [q.pk for q in gruppe], {"sorte": p.sorte_name}))
                continue
            termine[p] = tag
    if len(termine) < 2:
        return befunde

    frueh, spaet = min(termine.values()), max(termine.values())
    abstand = (spaet - frueh).days
    fruehe = [p for p, t in termine.items() if (t - frueh).days <= abstand / 2]
    spaete = [p for p in termine if p not in fruehe]
    werte = {"abstand_tage": abstand, "fruehste_ernte": frueh.isoformat(), "spaeteste_ernte": spaet.isoformat(),
             "trocknung_tage": einstellung("TROCKNUNG_TAGE")}
    if abstand > einstellung("ERNTE_ABSTAND_WARNUNG_TAGE"):
        befunde.append(Befund(
            "TROCKENZELT", WARNUNG, "Vorsicht, du brauchst einen zweiten Platz zum Trocknen",
            f"{liste(p.sorte_name for p in fruehe)} {'ist' if len(set(p.sorte_name for p in fruehe)) == 1 else 'sind'} "
            f"voraussichtlich etwa {abstand} Tage vor {liste(p.sorte_name for p in spaete)} erntereif. "
            "Im laufenden Zelt ist es zum Trocknen zu warm, zu hell und zu feucht. Plane ein Trockenzelt oder einen "
            f"dunklen, belüfteten Raum ein. Nach etwa {einstellung('TROCKNUNG_TAGE')} Tagen Trocknung ist er wieder "
            "frei, die späteren Pflanzen können dann im leeren Growzelt trocknen.",
            "TROCKENZELT", [p.pk for p in termine], werte))
    elif abstand >= einstellung("ERNTE_ABSTAND_INFO_TAGE"):
        befunde.append(Befund(
            "ERNTE_GESTAFFELT", INFO, "Deine Pflanzen werden nicht gleichzeitig reif",
            f"Zwischen der ersten und der letzten Ernte liegen etwa {abstand} Tage. Das lässt sich meist lösen, "
            "indem du die frühen Pflanzen zuerst erntest oder alle gemeinsam etwas später.",
            "ERNTE_GESTAFFELT", [p.pk for p in termine], werte))
    return befunde


# ---------------------------------------------------------------- Licht und Platz

def licht_pruefen(grow, pflanzen):
    mit_sorte = [p for p in pflanzen if p.sorte_id or p.autoflower is not None]
    autos = [p for p in mit_sorte if p.ist_auto]
    photos = [p for p in mit_sorte if not p.ist_auto]
    if autos and photos:
        return [Befund(
            "AUTO_PHOTO_MIX", WARNUNG, "Vorsicht, unterschiedlicher Lichtbedarf",
            "Photoperiodische Sorten brauchen für die Blüte 12/12 Stunden Licht. Autoflower blühen auch dann, "
            f"bringen bei weniger Licht aber meist weniger Ertrag. Betroffen: {liste(p.sorte_name for p in autos)} "
            f"(Autoflower) und {liste(p.sorte_name for p in photos)} (photoperiodisch).",
            "AUTO_PHOTO_MIX", [p.pk for p in mit_sorte])]
    return []


def komma(zahl):
    return f"{zahl:.2f}".replace(".", ",")


def platz_pruefen(grow, pflanzen):
    if not (grow.breite_cm and grow.tiefe_cm):
        return []
    zelt = grow.breite_cm * grow.tiefe_cm / 10000
    toepfe = sum(topfflaeche_m2(p.topf_liter) for p in pflanzen)
    if toepfe > zelt:
        return [Befund(
            "PLATZ_ZU_KLEIN", WARNUNG, "Vorsicht, die Töpfe passen eventuell nicht ins Zelt",
            f"{len(pflanzen)} Töpfe brauchen etwa {komma(toepfe)} m², dein Zelt hat {komma(zelt)} m².",
            "PLATZ_ZU_KLEIN", [p.pk for p in pflanzen], {"toepfe_m2": round(toepfe, 2), "zelt_m2": round(zelt, 2)})]
    return []


# ---------------------------------------------------------------- Ablauf

class AnalyseFehler(ValueError):
    pass


def analysieren(grow):
    if not grow.hoehe_cm:
        raise AnalyseFehler("Bitte zuerst die Höhe des Zelts angeben.")
    pflanzen = list(grow.pflanzen.select_related("sorte").order_by("nummer"))
    if not pflanzen:
        raise AnalyseFehler("Bitte zuerst mindestens einen Topf anlegen.")
    return (hoehe_pruefen(grow, pflanzen) + ernte_pruefen(grow, pflanzen)
            + licht_pruefen(grow, pflanzen) + platz_pruefen(grow, pflanzen))


PLAN_REGELN = ("HOEHE_ZU_HOCH", "HOEHE_KNAPP", "HOEHE_TEXT", "HOEHE_UNBEKANNT", "TROCKENZELT", "ERNTE_GESTAFFELT",
               "AUTO_PHOTO_MIX", "DAUER_UNBEKANNT", "PLATZ_ZU_KLEIN")


@transaction.atomic
def befunde_speichern(grow, befunde, regeln):
    """Gleicht Befunde mit gespeicherten Hinweisen der angegebenen Regeln ab."""
    alt = {h.schluessel: h for h in grow.hinweise.filter(regel__in=regeln)}
    neu = {b.schluessel: b for b in befunde}
    grow.hinweise.filter(regel__in=regeln).exclude(schluessel__in=neu).delete()
    for schluessel, b in neu.items():
        h = alt.get(schluessel)
        if h is None:
            h = GrowHinweis(grow=grow, schluessel=schluessel)
        elif h.text != b.text or h.schwere != b.schwere:
            h.bestaetigt_am = None  # Inhalt hat sich geändert: neu bestätigen
        h.regel, h.schwere, h.titel, h.text, h.werte = b.regel, b.schwere, b.titel, b.text, b.werte
        h.save()
        h.pflanzen.set(b.pflanzen)


def analyse_speichern(grow):
    befunde = analysieren(grow)
    befunde_speichern(grow, befunde, PLAN_REGELN)
    grow.analysiert_am = timezone.now()
    grow.save(update_fields=["analysiert_am", "geaendert_am"])
    return grow.hinweise.all()


# ---------------------------------------------------------------- Tagebuch

TAGEBUCH_REGELN = ("TB_STRETCH", "TB_LAMPE_NAH")


def tagebuch_pruefen(pflanze):
    """Prüft nach einem Eintrag die gemessene Höhe gegen die nutzbare Höhe (auch ohne Sortenangabe)."""
    grow = pflanze.grow
    if not grow.hoehe_cm:
        return
    hoehe = pflanze.letzte_hoehe
    nutzbar = nutzbare_hoehe_cm(grow, pflanze)
    befunde = []
    if hoehe is not None:
        werte = {"hoehe_cm": hoehe, "nutzbar_cm": nutzbar}
        if hoehe >= nutzbar:
            befunde.append(Befund(
                "TB_LAMPE_NAH", WARNUNG, f"{pflanze} ist zu nah an der Lampe",
                f"{pflanze} ist {hoehe:g} cm hoch, nutzbar sind etwa {nutzbar} cm. Häng die Lampe höher, dimm sie "
                "oder bind die Pflanze herunter.",
                f"TB_LAMPE_NAH:{pflanze.pk}", [pflanze.pk], werte))
        elif (not pflanze.ist_auto and pflanze.phase == Pflanze.Phase.BLUETE
              and hoehe > nutzbar * einstellung("STRETCH_ANTEIL_PROZENT") / 100):
            befunde.append(Befund(
                "TB_STRETCH", WARNUNG, f"{pflanze} könnte in der Blüte zu hoch werden",
                f"{pflanze} ist zu Blütebeginn schon {hoehe:g} cm hoch, nutzbar sind etwa {nutzbar} cm. Die Pflanze "
                "streckt sich in der Blüte meist noch deutlich, es könnte zu hoch werden.",
                f"TB_STRETCH:{pflanze.pk}", [pflanze.pk], werte))
    # nur die Hinweise dieser Pflanze abgleichen
    eigene = [f"{r}:{pflanze.pk}" for r in TAGEBUCH_REGELN]
    vorhanden = {h.schluessel: h for h in grow.hinweise.filter(schluessel__in=eigene)}
    neu = {b.schluessel: b for b in befunde}
    for s, h in vorhanden.items():
        if s not in neu:
            h.delete()
    for s, b in neu.items():
        h = vorhanden.get(s) or GrowHinweis(grow=grow, schluessel=s)
        if h.pk and h.text != b.text:
            h.bestaetigt_am = None
        h.regel, h.schwere, h.titel, h.text, h.werte = b.regel, b.schwere, b.titel, b.text, b.werte
        h.save()
        h.pflanzen.set(b.pflanzen)
