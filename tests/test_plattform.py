"""Tests der Plattform-Erweiterungen ohne LiteLLM und ohne Open WebUI (reine Hilfsfunktionen)."""
import os
import time

from plattform import litellm_ausnahmeliste as al
from plattform import openwebui_video_kontext as vk


def test_liste_lesen_kommentare_und_doppelte():
    assert al.liste_lesen("Landrat\n# Kommentar\n\nMusterstadt  # Ort\nLandrat\n") == ["Landrat", "Musterstadt"]


def test_anfrage_ergaenzen():
    basis = {"text": "x", "language": "de"}
    assert al.anfrage_ergaenzen(basis, []) == basis
    assert al.anfrage_ergaenzen(basis, ["Musterstadt"]) == {**basis, "allow_list": ["Musterstadt"], "allow_list_match": "exact"}
    assert al.anfrage_ergaenzen(basis, ["^Amt"], "regex")["allow_list_match"] == "regex"


def test_anfrage_ergaenzen_falscher_vergleich():
    try:
        al.anfrage_ergaenzen({}, ["a"], "ungefaehr")
    except ValueError:
        return
    raise AssertionError("ValueError erwartet")


def test_ausnahmeliste_liest_neu_bei_aenderung(tmp_path):
    datei = tmp_path / "ausnahmeliste.txt"
    datei.write_text("Musterstadt\n", encoding="utf-8")
    liste = al.Ausnahmeliste(str(datei), ["Musterland"])
    assert liste.eintraege() == ["Musterland", "Musterstadt"]
    datei.write_text("Musterstadt\nBeispielhausen\n", encoding="utf-8")
    spaeter = time.time() + 5
    os.utime(datei, (spaeter, spaeter))
    assert liste.eintraege() == ["Musterland", "Musterstadt", "Beispielhausen"]
    datei.unlink()
    assert liste.eintraege() == ["Musterland"]


def test_video_erkennen():
    assert vk.ist_video("video/mp4", "a.bin")
    assert vk.ist_video(None, "Aufnahme.MOV")
    assert not vk.ist_video("audio/mpeg", "a.mp3")


def test_zeitpunkte_und_text():
    assert vk.zeitpunkte(60, 3) == [10.0, 30.0, 50.0]
    assert vk.zeitpunkte(0, 3) == [0.0]
    assert vk.zeit_text(75.4) == "1:15"


def test_nachricht_ergaenzen():
    nachrichten = [{"role": "user", "content": "alt"}, {"role": "assistant", "content": "a"},
                   {"role": "user", "content": "Was zeigt das Video?"}]
    teil = {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,AA=="}}
    aus = vk.nachricht_ergaenzen(nachrichten, [teil])
    assert aus[0]["content"] == "alt"
    assert aus[2]["content"] == [{"type": "text", "text": "Was zeigt das Video?"}, teil]


def test_liste_lesen_maskiertes_rautenzeichen():
    assert al.liste_lesen("Raum \\#3  # Kommentar\n") == ["Raum #3"]



def test_bildauftrag_angleichen():
    daten = {"prompt": "Plakat für Mary Jones", "messages": [{"role": "user", "content": "Plakat für Mary Jones"}]}
    al.bildauftrag_angleichen(daten, ["Plakat für Mary Jones"], ["Plakat für <PERSON>"])
    assert daten["messages"][0]["content"] == "Plakat für <PERSON>"
    chat = {"messages": [{"role": "user", "content": "x"}]}
    assert al.bildauftrag_angleichen(chat, ["x"], ["y"]) == {"messages": [{"role": "user", "content": "x"}]}
