"""Maskierung mit Ausnahmeliste für das Modell-Gateway LiteLLM (Presidio-Schutzregel).

Die Schutzregel „presidio“ von LiteLLM maskiert personenbezogene Angaben vor jedem Modellaufruf. Eine Ausnahmeliste
(Whitelist) kennt sie in der freien Fassung nicht: Presidio nimmt `allow_list` nur je Anfrage an, und LiteLLM reicht
Zusatzfelder je Anfrage nur in der Enterprise-Fassung durch. Diese Klasse erweitert die Schutzregel um eine
Ausnahmeliste, die die Administratoren in einer Textdatei pflegen: Begriffe darin (etwa Namen und Funktionen der
eigenen Verwaltung, Ortsnamen) bleiben stehen, alles andere wird wie bisher maskiert.

Einrichten (nur Konfiguration, config.yaml von LiteLLM; Beispiel in plattform/beispiel/litellm-config.yaml):

    guardrails:
      - guardrail_name: maskierung
        litellm_params:
          guardrail: litellm_ausnahmeliste.PresidioMitAusnahmeliste
          mode: pre_call
          default_on: true
          presidio_language: de
          ausnahmeliste_datei: /config/ausnahmeliste.txt

Die Datei: ein Begriff je Zeile, `#` leitet einen Kommentar ein. Änderungen gelten ohne Neustart ab der nächsten
Anfrage (die Datei wird bei geänderter Uhrzeit neu gelesen). `ausnahme_vergleich: regex` macht jede Zeile zu einem
regulären Ausdruck; Standard ist der genaue Vergleich.
"""
from __future__ import annotations

import os
from pathlib import Path

try:  # LiteLLM ist nur im Gateway installiert; die reinen Hilfsfunktionen sind ohne LiteLLM testbar.
    from litellm.proxy.guardrails.guardrail_hooks.presidio import OPTIONAL_PresidioPIIMasking as _Basis
except ImportError:  # pragma: no cover - nur außerhalb des Gateways
    _Basis = object  # type: ignore[assignment,misc]

VERGLEICHE = ("exact", "regex")


def liste_lesen(text: str) -> list[str]:
    """Ein Eintrag je Zeile; leere Zeilen und Kommentare (#) fallen weg, doppelte Einträge zählen einmal."""
    eintraege: list[str] = []
    for zeile in text.splitlines():
        eintrag = zeile.split("#", 1)[0].strip()
        if eintrag and eintrag not in eintraege:
            eintraege.append(eintrag)
    return eintraege


def anfrage_ergaenzen(anfrage: dict, liste: list[str], vergleich: str = "exact") -> dict:
    """Die Analyse-Anfrage an Presidio um die Ausnahmeliste ergänzen (Presidio-API: allow_list, allow_list_match)."""
    if vergleich not in VERGLEICHE:
        raise ValueError(f"ausnahme_vergleich muss {' oder '.join(VERGLEICHE)} sein, nicht {vergleich!r}")
    if not liste:
        return anfrage
    return {**anfrage, "allow_list": list(liste), "allow_list_match": vergleich}


class Ausnahmeliste:
    """Liest die Liste aus einer Datei und liest sie neu, sobald sich die Datei ändert."""

    def __init__(self, datei: str | None = None, eintraege: list[str] | None = None) -> None:
        self.datei = Path(datei) if datei else None
        self.feste = list(eintraege or [])
        self._stand: float | None = None
        self._aus_datei: list[str] = []

    def eintraege(self) -> list[str]:
        if self.datei is not None:
            try:
                stand = self.datei.stat().st_mtime
            except FileNotFoundError:
                stand = None
                self._aus_datei = []
            if stand is not None and stand != self._stand:
                self._aus_datei = liste_lesen(self.datei.read_text(encoding="utf-8"))
            self._stand = stand
        return list(dict.fromkeys(self.feste + self._aus_datei))


class PresidioMitAusnahmeliste(_Basis):  # type: ignore[misc,valid-type]
    """Presidio-Schutzregel von LiteLLM mit Ausnahmeliste; alles Übrige wie die eingebaute Schutzregel."""

    def __init__(self, *, ausnahmeliste: list[str] | None = None, ausnahmeliste_datei: str | None = None,
                 ausnahme_vergleich: str = "exact", **kwargs) -> None:
        if ausnahme_vergleich not in VERGLEICHE:
            raise ValueError(f"ausnahme_vergleich muss {' oder '.join(VERGLEICHE)} sein")
        datei = ausnahmeliste_datei or os.environ.get("UNKENNTLICH_AUSNAHMELISTE")
        super().__init__(**kwargs)
        self.ausnahmeliste = Ausnahmeliste(datei, ausnahmeliste)
        self.ausnahme_vergleich = ausnahme_vergleich

    def _get_presidio_analyze_request_payload(self, text, presidio_config, request_data):  # noqa: D401
        anfrage = super()._get_presidio_analyze_request_payload(text, presidio_config, request_data)
        return anfrage_ergaenzen(dict(anfrage), self.ausnahmeliste.eintraege(), self.ausnahme_vergleich)
