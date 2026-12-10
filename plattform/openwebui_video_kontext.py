"""
title: Video als Kontext
author: Panagiotis Herbe (Unkenntlich)
version: 0.3.1
license: AGPL-3.0-or-later
description: Gibt einem bildfähigen Modell zu jedem Video im Chat Einzelbilder mit Zeitangabe mit; die Tonspur
  verschriftet Open WebUI wie bisher. Erweiterung (Filter) für Open WebUI, Teil von Unkenntlich.

Open WebUI legt ein Video im Chat als Datei ab und verschriftet den Ton, gibt dem Modell aber kein Bild aus dem Video.
Dieser Filter nimmt vor dem Modellaufruf je Video gleichmäßig verteilte Einzelbilder (ffmpeg, im Image von Open WebUI
enthalten) und hängt sie als Bilder an die Nachricht, jeweils mit der Zeit im Video. Einrichten: in Open WebUI unter
Verwaltung → Funktionen importieren, aktivieren und den bildfähigen Modellen zuordnen; Anzahl und Größe der Bilder
sind Einstellungen (Valves). Die Bilder gehen wie jedes Bild unverändert an das Modell (Bildinhalte werden nicht
maskiert); darum nur Modellen zuordnen, die Bilder dort verarbeiten dürfen.
"""
from __future__ import annotations

import base64
import json
import subprocess
import tempfile
from pathlib import Path

try:
    from pydantic import BaseModel, Field
except ImportError:  # pragma: no cover - nur außerhalb von Open WebUI
    BaseModel = object  # type: ignore[assignment,misc]

    def Field(default=None, **_):  # type: ignore[no-redef]
        return default

VIDEO_ENDUNGEN = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", ".mpeg", ".mpg")


def ist_video(content_type: str | None, name: str | None) -> bool:
    if content_type and content_type.lower().startswith("video/"):
        return True
    return bool(name) and name.lower().endswith(VIDEO_ENDUNGEN)


def zeitpunkte(dauer: float, anzahl: int) -> list[float]:
    """Gleichmäßig verteilte Zeitpunkte in der Mitte jedes Abschnitts, nie am Rand (dort oft schwarz)."""
    if dauer <= 0 or anzahl <= 0:
        return [0.0]
    return [round(dauer * (i + 0.5) / anzahl, 2) for i in range(anzahl)]


def zeit_text(sekunden: float) -> str:
    m, s = divmod(int(round(sekunden)), 60)
    return f"{m}:{s:02d}"


def nachricht_ergaenzen(messages: list[dict], teile: list[dict]) -> list[dict]:
    """Bildteile an die letzte Nachricht der Person hängen; Text bleibt vorne."""
    if not teile:
        return messages
    for nachricht in reversed(messages):
        if nachricht.get("role") != "user":
            continue
        inhalt = nachricht.get("content")
        if isinstance(inhalt, str):
            inhalt = [{"type": "text", "text": inhalt}]
        nachricht["content"] = list(inhalt or []) + teile
        break
    return messages


def dauer_messen(pfad: str) -> float:
    aus = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", pfad],
                         capture_output=True, text=True, timeout=60, check=True).stdout
    return float(json.loads(aus)["format"]["duration"])


def einzelbild(pfad: str, sekunde: float, max_kante: int, ziel: Path) -> bytes:
    skala = f"scale='if(gt(iw,ih),min({max_kante},iw),-2)':'if(gt(iw,ih),-2,min({max_kante},ih))'"
    subprocess.run(["ffmpeg", "-v", "error", "-ss", str(sekunde), "-i", pfad, "-frames:v", "1", "-vf", skala,
                    "-q:v", "4", "-y", str(ziel)], capture_output=True, timeout=120, check=True)
    return ziel.read_bytes()


class Filter:
    class Valves(BaseModel):
        priority: int = Field(default=0, description="Reihenfolge unter den Filtern")
        bilder_je_video: int = Field(default=6, description="Einzelbilder je Video")
        max_kante: int = Field(default=768, description="längste Bildkante in Pixeln")
        max_videos: int = Field(default=2, description="höchstens so viele Videos je Nachricht")

    def __init__(self) -> None:
        self.valves = self.Valves()

    async def _video_dateien(self, body: dict) -> list[tuple[str, str]]:
        from open_webui.models.files import Files
        from open_webui.storage.provider import Storage

        gefunden: list[tuple[str, str]] = []
        for eintrag in body.get("files") or []:
            if not isinstance(eintrag, dict) or eintrag.get("type") not in (None, "file"):
                continue
            datei_id = eintrag.get("id") or (eintrag.get("file") or {}).get("id")
            if not datei_id:
                continue
            datei = await Files.get_file_by_id(datei_id)
            if datei is None or not datei.path:
                continue
            meta = datei.meta or {}
            name = eintrag.get("name") or datei.filename
            if ist_video(meta.get("content_type"), name):
                gefunden.append((Storage.get_file(datei.path), name or datei_id))
        return gefunden[: self.valves.max_videos]

    async def inlet(self, body: dict, __user__: dict | None = None) -> dict:
        videos = await self._video_dateien(body)
        teile: list[dict] = []
        with tempfile.TemporaryDirectory() as ordner:
            for nr, (pfad, name) in enumerate(videos, start=1):
                try:
                    dauer = dauer_messen(pfad)
                except (subprocess.SubprocessError, ValueError, KeyError):
                    teile.append({"type": "text", "text": f"Video {nr} „{name}“ ließ sich nicht lesen."})
                    continue
                punkte = zeitpunkte(dauer, self.valves.bilder_je_video)
                teile.append({"type": "text", "text": f"Video {nr} „{name}“ ({zeit_text(dauer)} min): "
                                                      f"{len(punkte)} Einzelbilder mit Zeitangabe."})
                for i, sekunde in enumerate(punkte):
                    jpg = einzelbild(pfad, sekunde, self.valves.max_kante, Path(ordner) / f"{nr}-{i}.jpg")
                    teile.append({"type": "text", "text": f"Einzelbild bei {zeit_text(sekunde)}:"})
                    teile.append({"type": "image_url", "image_url": {
                        "url": "data:image/jpeg;base64," + base64.b64encode(jpg).decode()}})
        body["messages"] = nachricht_ergaenzen(body.get("messages") or [], teile)
        return body
