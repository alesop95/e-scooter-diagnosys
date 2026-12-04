#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Statistica della finestra 5: rende misurabili le tre firme del difetto e i due controlli.

Legge le letture verificate di `data/finestra5-letture.jsonl` e scrive
`data/finestra5-statistiche.json` e `data/finestra5-statistiche.md`, da cui il documento di
aggiornamento prende i numeri. Sola libreria standard: la correlazione di rango si prova con un
test per permutazione a seme fisso, quindi ogni corsa produce lo stesso risultato.

Le tre firme:
  perdite di lettura   un pacco montato che l'app mostra a 0 per cento con temperatura 0, mentre
                       l'altro pacco ha valori normali; si contano solo gli zeri mostrati, non i
                       campi vuoti, che dicono soltanto che quella schermata non e' stata catturata
  crollo a riposo      la carica persa fra due sessioni con contachilometri fermo e almeno otto ore
                       di sosta, confrontata con l'autoscarica attesa
  indipendenza dal tempo
                       se la perdita fosse autoscarica crescerebbe con la durata della sosta;
                       la correlazione di rango fra durata e perdita lo misura
I due controlli: consumo in marcia e autonomia a carica piena, che dicono se le celle sono sane.

    python tools/statistica-finestra5.py
"""

import io
import json
import math
import pathlib
import random
import statistics as st
import sys
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import percorsi as P  # noqa: E402

LETTURE = P.DATI / "finestra5-letture.jsonl"
OUT_JSON = P.DATI / "finestra5-statistiche.json"
OUT_MD = P.DATI / "finestra5-statistiche.md"

SOSTA_MIN_ORE = 8
# Autoscarica di riferimento misurata nella finestra 2 e riportata nell'aggiornamento di agosto.
AUTOSCARICA_PUNTI_GIORNO = 0.07
ORE_VICINANZA = 4          # ore attorno a una sosta in cui si cerca un pacco sparito
SOGLIA_CROLLO = 5          # punti persi in una sosta oltre i quali la sosta conta come crollo
PERMUTAZIONI = 20000
SEME = 20261204


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def ts(b):
    return datetime.strptime(b["ts"], "%Y-%m-%d %H:%M:%S")


def ranghi(v):
    ordine = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[ordine[j + 1]] == v[ordine[i]]:
            j += 1
        for k in range(i, j + 1):
            r[ordine[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def pearson(x, y):
    mx, my = st.mean(x), st.mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else float("nan")


def spearman(x, y):
    """Rho di Spearman e valore p bilaterale per permutazione, a seme fisso."""
    rx, ry = ranghi(x), ranghi(y)
    rho = pearson(rx, ry)
    rnd = random.Random(SEME)
    ry2 = list(ry)
    estremi = 0
    for _ in range(PERMUTAZIONI):
        rnd.shuffle(ry2)
        if abs(pearson(rx, ry2)) >= abs(rho) - 1e-12:
            estremi += 1
    return rho, (estremi + 1) / (PERMUTAZIONI + 1)


def soste(bz):
    """Coppie di sessioni consecutive con contachilometri fermo e sosta lunga, senza ricarica."""
    validi = [b for b in bz if num(b["km_totali"])]
    fuori = []
    for x, y in zip(validi, validi[1:]):
        ore = (ts(y) - ts(x)).total_seconds() / 3600
        if y["km_totali"] != x["km_totali"] or ore < SOSTA_MIN_ORE:
            continue
        voce = {"da": x["ts"][:16], "a": y["ts"][:16], "ore": round(ore, 1)}
        for s in ("a", "b"):
            p, q = x[s + "_pct"], y[s + "_pct"]
            # una lettura a zero e' una perdita di lettura, non una carica: la sosta per quel
            # pacco non si misura; una carica che sale oltre un punto e' una ricarica
            if num(p) and num(q) and p > 0 and q > 0 and q <= p + 1:
                voce["perdita_" + s] = p - q
            else:
                voce["perdita_" + s] = None
        if voce["perdita_a"] is None and voce["perdita_b"] is None:
            continue
        voce["attesa"] = round(AUTOSCARICA_PUNTI_GIORNO * ore / 24, 2)
        fuori.append(voce)
    return fuori


def perdite_lettura(bz):
    fuori = []
    for b in bz:
        for s, o in (("a", "b"), ("b", "a")):
            if b[s + "_pct"] == 0 and b["temp_" + s + "_c"] == 0 and num(b[o + "_pct"]) and b[o + "_pct"] > 0:
                fuori.append({"ts": b["ts"][:16], "slot": s.upper(), "altro_pct": b[o + "_pct"],
                              "stato": b["stato"]})
    return fuori


FRAMMENTI = P.LAVORAZIONE / "frammenti-finestra5.json"


def grafico_soste(so):
    """Dispersione perdita contro durata, con la retta dell'autoscarica attesa."""
    pts = [(v["ore"], max(v["perdita_a"], v["perdita_b"])) for v in so
           if v["perdita_a"] is not None and v["perdita_b"] is not None]
    W, H, L, R, T, B = 720, 360, 56, 20, 20, 48
    xmax, ymax = 130, 20
    X = lambda x: L + (W - L - R) * x / xmax
    Y = lambda y: T + (H - T - B) * (1 - y / ymax)
    s = ['<svg class="chart" viewBox="0 0 %d %d" role="img" aria-label="Perdita di carica nelle soste">' % (W, H)]
    for y in range(0, ymax + 1, 5):
        s.append('<line class="grid%s" x1="%d" x2="%d" y1="%.1f" y2="%.1f"/>' % (" zero" if y == 0 else "", L, W - R, Y(y), Y(y)))
        s.append('<text class="ax" x="%d" y="%.1f" text-anchor="end">%d</text>' % (L - 6, Y(y) + 4, y))
    for x in range(0, xmax + 1, 24):
        s.append('<text class="ax" x="%.1f" y="%d" text-anchor="middle">%d h</text>' % (X(x), H - B + 18, x))
    s.append('<line class="grid" x1="%d" x2="%.1f" y1="%.1f" y2="%.1f" stroke-dasharray="4 4"/>'
             % (L, X(xmax), Y(SOGLIA_CROLLO), Y(SOGLIA_CROLLO)))
    s.append('<line class="ln s2" x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f"/>'
             % (X(0), X(xmax), Y(0), Y(AUTOSCARICA_PUNTI_GIORNO * xmax / 24)))
    for x, y in pts:
        if y >= SOGLIA_CROLLO:
            s.append('<circle class="bad" cx="%.1f" cy="%.1f" r="6"/>' % (X(x), Y(y)))
        else:
            s.append('<circle class="pt s1" cx="%.1f" cy="%.1f" r="5"/>' % (X(x), Y(max(y, 0))))
    s.append('<text class="lbl s2" x="%.1f" y="%.1f" text-anchor="end">batteria sana ferma</text>' % (X(xmax), Y(0.36) - 8))
    s.append('<text class="lbl neg" x="%.1f" y="%.1f">perdita di %d punti o più</text>' % (X(76), Y(SOGLIA_CROLLO) - 6, SOGLIA_CROLLO))
    s.append('<text class="ax" x="%d" y="%d">punti di carica persi da fermo</text>' % (L, T - 6))
    s.append("</svg>")
    cap = ("Ogni punto è una sosta di almeno %d ore a veicolo fermo (%d soste). Verso destra le soste più lunghe, verso "
           "l'alto la carica persa. In rosso le soste con 5 punti persi o più. La linea arancione è quanto perderebbe una "
           "batteria sana lasciata ferma: se il calo fosse quello naturale, i punti starebbero lì sopra.") % (SOSTA_MIN_ORE, len(pts))
    return "<figure>%s<figcaption>%s</figcaption></figure>" % ("".join(s), cap)


def grafico_calendario(bz, so, pl):
    """Una corsia per giorno del periodo: crolli a riposo e perdite di lettura."""
    d0 = datetime.strptime(bz[0]["ts"][:10], "%Y-%m-%d")
    d1 = datetime.strptime(bz[-1]["ts"][:10], "%Y-%m-%d")
    n = (d1 - d0).days + 1
    W, L, R = 720, 150, 20
    step = (W - L - R) / n
    corsie = [("pacco sparito, slot A", [e["ts"] for e in pl if e["slot"] == "A"]),
              ("pacco sparito, slot B", [e["ts"] for e in pl if e["slot"] == "B"]),
              ("perdita da fermo", [v["a"] for v in so if v["perdita_a"] is not None and v["perdita_b"] is not None
                                   and max(v["perdita_a"], v["perdita_b"]) >= SOGLIA_CROLLO])]
    H = 40 + 34 * len(corsie)
    s = ['<svg class="chart" viewBox="0 0 %d %d" role="img" aria-label="Calendario delle anomalie">' % (W, H)]
    for i, (nome, quando) in enumerate(corsie):
        y = 16 + 34 * i
        s.append('<rect class="lane" x="%d" y="%d" width="%d" height="22"/>' % (L, y, W - L - R))
        s.append('<text class="ax r" x="%d" y="%d" text-anchor="end">%s</text>' % (L - 8, y + 15, nome))
        for t in quando:
            g = (datetime.strptime(t[:10], "%Y-%m-%d") - d0).days
            s.append('<rect class="ev grave" x="%.1f" y="%d" width="%.1f" height="22"/>' % (L + g * step, y, max(step - 1, 2)))
    y = 16 + 34 * len(corsie) + 14
    for m in sorted({b["ts"][:7] for b in bz}):
        g = (datetime.strptime(m + "-01", "%Y-%m-%d") - d0).days
        if g < 0:
            # il mese iniziale si etichetta solo se lascia spazio all'etichetta del mese dopo
            if (datetime.strptime(m + "-28", "%Y-%m-%d") - d0).days < 10:
                continue
            g = 0
        s.append('<text class="ax" x="%.1f" y="%d">%s</text>' % (L + g * step, y, m))
    s.append("</svg>")
    cap = ("Un giorno per colonna, dal %s al %s. Ogni tacca rossa è un giorno in cui è successo: si vedono lungo "
           "tutti i tre mesi, e il pacco sparisce sia nello slot A sia nello slot B.") % (bz[0]["ts"][8:10] + "/" + bz[0]["ts"][5:7], bz[-1]["ts"][8:10] + "/" + bz[-1]["ts"][5:7])
    return "<figure>%s<figcaption>%s</figcaption></figure>" % ("".join(s), cap)


def main():
    bz = [json.loads(l) for l in io.open(LETTURE, encoding="utf-8") if l.strip()]
    giorni = sorted({b["ts"][:10] for b in bz})
    so = soste(bz)
    misure = [(v["ore"], max(v["perdita_a"] or 0, v["perdita_b"] or 0)) for v in so
              if v["perdita_a"] is not None and v["perdita_b"] is not None]
    rho, p = spearman([m[0] for m in misure], [m[1] for m in misure])
    # crolli e soste stabili si contano sullo stesso insieme della correlazione: le soste in cui
    # entrambi i pacchi sono misurabili
    entrambi = [v for v in so if v["perdita_a"] is not None and v["perdita_b"] is not None]
    crolli = [v for v in entrambi if max(v["perdita_a"], v["perdita_b"]) >= SOGLIA_CROLLO]
    stabili = [v for v in entrambi if max(v["perdita_a"], v["perdita_b"]) <= 1]
    pl = perdite_lettura(bz)
    consumo = [b["consumo_pct_km"] for b in bz if num(b["consumo_pct_km"])]
    autonomia = [b["autonomia_km"] for b in bz if b["soc_medio_pct"] == 100 and num(b["autonomia_km"])]
    scarti = [abs(b["a_pct"] - b["b_pct"]) for b in bz
              if num(b["a_pct"]) and num(b["b_pct"]) and b["a_pct"] > 0 and b["b_pct"] > 0]
    cicli = {s: [b["cicli_" + s] for b in bz if num(b["cicli_" + s]) and b["cicli_" + s] > 0] for s in "ab"}
    km = [b["km_totali"] for b in bz if num(b["km_totali"])]

    ris = {
        "periodo": [giorni[0], giorni[-1]], "giorni_con_letture": len(giorni), "sessioni": len(bz),
        "km": [km[0], km[-1]],
        "cicli": {s.upper(): [v[0], v[-1]] for s, v in cicli.items() if v},
        "perdite_lettura": pl,
        "perdite_lettura_per_slot": {s: sum(1 for e in pl if e["slot"] == s) for s in "AB"},
        "soste": so, "soste_misurate": len(misure),
        "soste_con_crollo": len(crolli), "soste_stabili": len(stabili),
        "perdita_massima": max(m[1] for m in misure),
        "spearman_durata_perdita": {"rho": round(rho, 3), "p": round(p, 4), "n": len(misure),
                                    "permutazioni": PERMUTAZIONI, "seme": SEME},
        "consumo_pct_km": {"n": len(consumo), "min": min(consumo), "max": max(consumo),
                           "mediana": st.median(consumo)},
        "autonomia_a_100": {"n": len(autonomia), "valori": sorted(set(autonomia))},
        "scarto_ab": {"n": len(scarti), "entro_1": sum(1 for d in scarti if d <= 1),
                      "da_2_a_5": sum(1 for d in scarti if 2 <= d <= 5),
                      "oltre_5": sum(1 for d in scarti if d > 5), "max": max(scarti)},
    }
    # Dal 2026-12-04: la verifica dell'aggiornamento di agosto ripetuta sulla finestra 5. Ad agosto
    # le tre soste con perdita forte avevano tutte un pacco sparito entro quattro ore dagli estremi,
    # e nessuna delle cinque soste stabili ne aveva uno. Qui si conta lo stesso.
    finestra = timedelta(hours=ORE_VICINANZA)
    istanti = [datetime.strptime(e["ts"], "%Y-%m-%d %H:%M") for e in pl]

    def vicina(v):
        da = datetime.strptime(v["da"], "%Y-%m-%d %H:%M") - finestra
        a = datetime.strptime(v["a"], "%Y-%m-%d %H:%M") + finestra
        return any(da <= t <= a for t in istanti)
    ris["vicinanza_perdite_lettura"] = {
        "ore": ORE_VICINANZA,
        "crolli_vicini": sum(1 for v in crolli if vicina(v)), "crolli": len(crolli),
        "stabili_vicine": sum(1 for v in stabili if vicina(v)), "stabili": len(stabili)}
    io.open(OUT_JSON, "w", encoding="utf-8", newline="\n").write(json.dumps(ris, ensure_ascii=False, indent=1) + "\n")

    r = []
    r.append("# Statistica della finestra 5\n")
    r.append("Generato da `tools/statistica-finestra5.py` su `data/finestra5-letture.jsonl`: non si modifica a mano.\n")
    r.append("| Grandezza | Valore |\n|---|---|")
    r.append("| Periodo | %s - %s, %d giorni con letture, %d sessioni |" % (giorni[0], giorni[-1], len(giorni), len(bz)))
    r.append("| Chilometri | da %d a %d, %d percorsi |" % (km[0], km[-1], km[-1] - km[0]))
    r.append("| Cicli | slot A da %d a %d, slot B da %d a %d |" % (cicli["a"][0], cicli["a"][-1], cicli["b"][0], cicli["b"][-1]))
    r.append("| Perdite di lettura | %d, di cui %d sullo slot A e %d sullo slot B |" % (len(pl), ris["perdite_lettura_per_slot"]["A"], ris["perdite_lettura_per_slot"]["B"]))
    r.append("| Soste di almeno %d ore misurate | %d |" % (SOSTA_MIN_ORE, len(misure)))
    r.append("| Soste con crollo (almeno %d punti) | %d |" % (SOGLIA_CROLLO, len(crolli)))
    r.append("| Soste stabili (al massimo 1 punto) | %d |" % len(stabili))
    r.append("| Correlazione durata-perdita | rho di Spearman %.2f, p = %.3f, n = %d |" % (rho, p, len(misure)))
    vz = ris["vicinanza_perdite_lettura"]
    r.append("| Pacco sparito entro %d ore dagli estremi della sosta | %d crolli su %d, %d soste stabili su %d |" % (vz["ore"], vz["crolli_vicini"], vz["crolli"], vz["stabili_vicine"], vz["stabili"]))
    r.append("| Consumo in marcia | %.1f - %.1f punti/km, mediana %.1f, n = %d |" % (min(consumo), max(consumo), st.median(consumo), len(consumo)))
    r.append("| Autonomia a carica piena | %s km in %d letture su %d |" % ("/".join(map(str, sorted(set(autonomia)))), len(autonomia), len(autonomia)))
    r.append("| Scarto fra i due pacchi | entro 1 punto in %d letture su %d, oltre 5 in %d, massimo %d |" % (ris["scarto_ab"]["entro_1"], len(scarti), ris["scarto_ab"]["oltre_5"], ris["scarto_ab"]["max"]))
    r.append("\n## Perdite di lettura\n\n| Quando | Slot a zero | Altro pacco | Stato |\n|---|---|---|---|")
    r += ["| %s | %s | %d%% | %s |" % (e["ts"], e["slot"], e["altro_pct"], e["stato"] or "-") for e in pl]
    r.append("\n## Soste\n\n| Da | A | Ore | Perdita A | Perdita B | Autoscarica attesa |\n|---|---|---|---|---|---|")
    f = lambda v: "-" if v is None else str(v)
    r += ["| %s | %s | %.1f | %s | %s | %.2f |" % (v["da"], v["a"], v["ore"], f(v["perdita_a"]), f(v["perdita_b"]), v["attesa"]) for v in so]
    io.open(OUT_MD, "w", encoding="utf-8", newline="\n").write("\n".join(r) + "\n")
    fr = {"grafico_soste": grafico_soste(so), "grafico_calendario": grafico_calendario(bz, so, pl)}
    io.open(FRAMMENTI, "w", encoding="utf-8", newline="\n").write(json.dumps(fr, ensure_ascii=False) + "\n")
    print("scritti %s, %s e %s" % (OUT_JSON.name, OUT_MD.name, FRAMMENTI.name))
    print("perdite di lettura %d (A %d, B %d); soste %d, crolli %d, stabili %d; rho %.2f p %.4f"
          % (len(pl), ris["perdite_lettura_per_slot"]["A"], ris["perdite_lettura_per_slot"]["B"],
             len(misure), len(crolli), len(stabili), rho, p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
