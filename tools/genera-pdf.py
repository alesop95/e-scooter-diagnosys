#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Converte in PDF i documenti del progetto, senza passare dalla stampa manuale del browser.

Usa chrome-headless-shell di Playwright; Edge o Chrome solo con --browser-di-sistema, dichiarato. La resa dei fondini e dei grafici richiede che il foglio
di stile dichiari `print-color-adjust: exact`, altrimenti il motore di stampa scarta i colori di
sfondo e le tabelle perdono le righe: la dichiarazione e' nei fogli di stile del progetto.

Uso:
    python tools/genera-pdf.py              tutti i documenti di consegna e fascicolo
    python tools/genera-pdf.py consegna     solo una cartella
    python tools/genera-pdf.py consegna/AGGIORNAMENTO-2026-08.html   un singolo file
"""

import os
import pathlib
import subprocess
import sys
import time
import urllib.request

BASE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import percorsi as P  # noqa: E402

# Prima scelta chrome-headless-shell di Playwright. msedge.exe e chrome.exe, a ogni avvio su un
# profilo nuovo, provano un accesso a Windows con password vuota: ogni lancio conta come tentativo
# fallito e sei di fila bloccano l'account per 30 minuti (diagnosi del 2026-12-02).
# Installazione: npx playwright install chromium-headless-shell
_shell = sorted((pathlib.Path.home() / "AppData" / "Local" / "ms-playwright").glob(
    "chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"),
    key=lambda p: int(p.parts[-3].rsplit("-", 1)[1]))
SISTEMA = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
           r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
           r"C:\Program Files\Google\Chrome\Application\chrome.exe",
           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"]
# Dal 2026-12-04 il ripiego sul browser di sistema non e' piu' silenzioso, come chiede la regola
# browser-senza-finestra: senza chrome-headless-shell lo script si ferma, e Edge o Chrome si usano
# solo con --browser-di-sistema, dopo un avviso sul rischio di blocco dell'account.
RIPIEGO = "--browser-di-sistema" in sys.argv
BROWSER = str(_shell[-1]) if _shell else None
if not BROWSER and RIPIEGO:
    BROWSER = next((c for c in SISTEMA if os.path.exists(c)), None)


def in_pdf(html: pathlib.Path) -> pathlib.Path:
    """Stampa un HTML in PDF con lo stesso nome, restituendo il percorso prodotto."""
    pdf = html.with_suffix(".pdf")
    prima = pdf.stat().st_mtime if pdf.exists() else 0
    profilo = P.LAVORAZIONE / ".profilo-stampa"
    profilo.mkdir(parents=True, exist_ok=True)
    subprocess.run([BROWSER,
                    "--headless=new", "--disable-gpu", "--no-first-run", "--no-sandbox",
                    "--user-data-dir=%s" % profilo,
                    "--no-pdf-header-footer",
                    "--print-to-pdf=%s" % pdf,
                    html.resolve().as_uri()],
                   capture_output=True, timeout=180)
    # il motore scrive il file in modo asincrono rispetto all'uscita del processo
    for _ in range(40):
        if pdf.exists() and pdf.stat().st_mtime > prima and pdf.stat().st_size > 2048:
            return pdf
        time.sleep(0.25)
    return pdf


def bersagli(argv):
    argv = [a for a in argv if not a.startswith("--")]
    if len(argv) > 1:
        q = BASE / argv[1] if (BASE / argv[1]).exists() else P.CASO / argv[1]
        return [q] if q.is_file() else sorted(q.glob("*.html"))
    out = []
    for d in (P.CONSEGNA, P.FASCICOLO):
        out += sorted(d.glob("*.html"))
    return out


def main():
    if not BROWSER:
        sys.exit("chrome-headless-shell non trovato. Installarlo con:\n"
                 "    npx playwright install chromium-headless-shell\n"
                 "In alternativa si puo' rilanciare con --browser-di-sistema, che usa Edge o Chrome:\n"
                 "ogni loro avvio prova un accesso a Windows con password vuota, e sei avvii di fila\n"
                 "bloccano l'account per 30 minuti.")
    if RIPIEGO and "headless-shell" not in BROWSER:
        print("ATTENZIONE: stampa con il browser di sistema, su richiesta. Rischio di blocco dell'account\n"
              "dopo sei avvii in trenta minuti: chrome-headless-shell non e' installato.\n")
    print("motore di stampa: %s\n" % os.path.basename(BROWSER))
    for h in bersagli(sys.argv):
        p = in_pdf(h)
        stato = "%6.0f KB" % (p.stat().st_size / 1024) if p.exists() else "FALLITO"
        print("  %-44s %s" % (h.name, stato))


if __name__ == "__main__":
    main()
