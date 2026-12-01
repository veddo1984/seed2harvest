"""Abläufe, die Web-Oberfläche und API gemeinsam nutzen."""
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from . import analyse
from .models import Grow, GrowHinweis, Pflanze


class Abgelehnt(Exception):
    """Aktion ist im aktuellen Zustand nicht möglich (Text für den User)."""


def plan_geaendert(grow):
    """Nach jeder Änderung am Plan muss vor dem Start neu analysiert werden."""
    if grow.status == Grow.Status.PLANUNG and grow.analysiert_am:
        grow.analysiert_am = None
        grow.save(update_fields=["analysiert_am", "geaendert_am"])


@transaction.atomic
def pflanzen_anlegen(grow, anzahl=1, **felder):
    start = (grow.pflanzen.aggregate(m=Max("nummer"))["m"] or 0) + 1
    pflanzen = [Pflanze.objects.create(grow=grow, nummer=start + i, **felder) for i in range(anzahl)]
    plan_geaendert(grow)
    return pflanzen


def hinweis_bestaetigen(hinweis):
    if not hinweis.bestaetigt_am:
        hinweis.bestaetigt_am = timezone.now()
        hinweis.save(update_fields=["bestaetigt_am"])
    return hinweis


def grow_starten(grow, datum=None):
    if grow.status != Grow.Status.PLANUNG:
        raise Abgelehnt("Dieser Grow läuft bereits.")
    try:
        # immer auf dem aktuellen Stand prüfen; Hinweise bleiben gespeichert, auch wenn der Start abgelehnt wird
        analyse.analyse_speichern(grow)
    except analyse.AnalyseFehler as e:
        raise Abgelehnt(str(e))
    offen = grow.offene_warnungen.count()
    if offen:
        raise Abgelehnt(f"Bitte erst alle Warnungen zur Kenntnis nehmen ({offen} offen).")
    datum = datum or timezone.localdate()
    with transaction.atomic():
        grow.status = Grow.Status.AKTIV
        grow.gestartet_am = datum
        grow.save(update_fields=["status", "gestartet_am", "geaendert_am"])
        grow.pflanzen.filter(keimung_am__isnull=True).update(keimung_am=datum)
    return grow


def nach_eintrag(eintrag):
    """Übernimmt Phase und Blütebeginn aus einem Eintrag und prüft die gemessene Höhe."""
    p = eintrag.pflanze
    if p is None:
        return
    geaendert = []
    if eintrag.phase and eintrag.phase != p.phase and p.phase != Pflanze.Phase.GEERNTET:
        p.phase = eintrag.phase
        geaendert.append("phase")
    if (eintrag.phase == Pflanze.Phase.BLUETE or "bluete" in (eintrag.massnahmen or [])) and not p.bluete_ab:
        p.bluete_ab = timezone.localtime(eintrag.zeitpunkt).date()
        p.phase = Pflanze.Phase.BLUETE
        geaendert += ["bluete_ab", "phase"]
    if geaendert:
        p.save(update_fields=list(set(geaendert)) + ["geaendert_am"])
    if eintrag.grow.status in (Grow.Status.AKTIV,):
        analyse.tagebuch_pruefen(p)


def ernte_gespeichert(ernte):
    p = ernte.pflanze
    p.phase = Pflanze.Phase.GEERNTET
    p.geerntet_am = ernte.geerntet_am
    p.save(update_fields=["phase", "geerntet_am", "geaendert_am"])
    # Hinweise aus dem Tagebuch sind nach der Ernte erledigt
    GrowHinweis.objects.filter(grow=p.grow, regel__in=analyse.TAGEBUCH_REGELN, pflanzen=p).delete()
    p.grow.status_aktualisieren()
