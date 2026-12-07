#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Un documento che ne consolida altri non deve perdere contenuti per strada.

Nasce il 2026-12-04: il quadro completo per il centro assistenza, riscritto in linguaggio piano
per un lettore nuovo, era sceso a 5 pagine e aveva perso le prove, le ipotesi e le richieste dei
documenti che consolidava; il foglio di calcolo che sostituiva il registro originale ne aveva
perso il foglio di statistiche e i grafici, e una volta corretto li portava per un solo periodo.
Nessun controllo poteva accorgersene, perché ciascun file era corretto preso da solo.

Lo strumento confronta ogni artefatto derivato con un inventario scritto quando si decide che
cosa deve contenere: le voci che devono comparire nel testo, i fogli che un file Excel deve
avere, e un numero minimo di parole. L'inventario sta nel layer privato, perche' le voci sono
valori del caso, ed e' una lista corta di cose verificabili, non una copia del documento.

    python tools/verifica-copertura.py            controlla, esce con 1 se manca qualcosa
    python tools/verifica-copertura.py --autotest prova lo strumento su file di prova

Forma dell'inventario (caso/lavorazione/copertura.json):

    {"artefatti": [
       {"file": "consegna/DOCUMENTO.md", "parole_minime": 8000,
        "voci": ["testo che deve comparire", "..."]},
       {"file": "consegna/DATI.xlsx", "fogli": ["Periodo 1", "Statistiche periodo 1"]}
    ]}
"""

import json
import pathlib
import sys
import tempfile
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import percorsi as P  # noqa: E402

INVENTARIO = P.CASO / "lavorazione" / "copertura.json"


def fogli_xlsx(percorso):
    import re
    with zipfile.ZipFile(percorso) as z:
        xml = z.read("xl/workbook.xml").decode("utf-8")
    return [n.replace("&amp;", "&") for n in re.findall(r'<sheet[^>]*name="([^"]+)"', xml)]


def controlla(inventario, radice):
    difetti = []
    for a in json.loads(inventario.read_text(encoding="utf-8"))["artefatti"]:
        f = radice / a["file"]
        if not f.exists():
            difetti.append("%s: file assente" % a["file"])
            continue
        if f.suffix.lower() == ".xlsx":
            presenti = fogli_xlsx(f)
            for nome in a.get("fogli", []):
                if nome not in presenti:
                    difetti.append("%s: manca il foglio «%s»" % (a["file"], nome))
            continue
        testo = f.read_text(encoding="utf-8")
        parole = len(testo.split())
        if parole < a.get("parole_minime", 0):
            difetti.append("%s: %d parole, ne servono almeno %d" % (a["file"], parole, a["parole_minime"]))
        for v in a.get("voci", []):
            if v not in testo:
                difetti.append("%s: manca «%s»" % (a["file"], v))
    return difetti


def autotest():
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        (d / "doc.md").write_text("una prova con la voce presente", encoding="utf-8")
        inv = d / "inv.json"
        inv.write_text(json.dumps({"artefatti": [{"file": "doc.md", "parole_minime": 3, "voci": ["voce presente"]}]}), encoding="utf-8")
        assert controlla(inv, d) == [], "falso allarme su un documento completo"
        inv.write_text(json.dumps({"artefatti": [{"file": "doc.md", "parole_minime": 50, "voci": ["voce assente"]}]}), encoding="utf-8")
        assert len(controlla(inv, d)) == 2, "non vede una voce mancante o un documento troppo corto"
        inv.write_text(json.dumps({"artefatti": [{"file": "manca.md"}]}), encoding="utf-8")
        assert len(controlla(inv, d)) == 1, "non vede un file assente"
    print("autotest verifica-copertura: ok")
    return 0


def main():
    if "--autotest" in sys.argv:
        return autotest()
    if not P.CASO.exists():
        print("verifica-copertura: la cartella del caso non c'e' su questa macchina, nessun artefatto da controllare")
        return 0
    if not INVENTARIO.exists():
        print("verifica-copertura: inventario assente (%s); senza inventario la copertura non e' verificata" % INVENTARIO)
        return 1
    difetti = controlla(INVENTARIO, P.CASO)
    for x in difetti:
        print("  manca  " + x)
    print("verifica-copertura: %s" % ("%d difetti" % len(difetti) if difetti else "tutte le voci presenti"))
    return 1 if difetti else 0


if __name__ == "__main__":
    sys.exit(main())
