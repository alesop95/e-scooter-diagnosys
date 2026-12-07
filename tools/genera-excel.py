#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Il foglio di calcolo con tutte le letture del caso, dalla prima finestra all'ultima.

Scrive `consegna/DATI-COMPLETI.xlsx` a partire dai file di `data/`, ed e' un file generato: si
rifa' a ogni nuovo lotto di schermate, quindi una modifica a mano si perde alla corsa successiva.
I conti non sono scritti dallo script ma lasciati a Excel come formule, cosi' chi apre il foglio
vede da dove viene ogni numero e lo ricalcola se cambia un valore.

Fogli:
  Leggimi    che cosa c'e' e come si legge
  Riepilogo  una riga per finestra, con conteggi e medie calcolati da formule
  Grafici    tre grafici nativi che leggono il riepilogo e le soste
  Letture    tutte le letture, con il numero di serie di ogni pacco in colonne proprie
  Soste      le soste a contachilometri fermo, con ore, carica persa e calo atteso in formula

La lettera dello slot ha cambiato significato fra le finestre (nella finestra 3 lo slot A era la
...439, nella 4 e nella 5 la ...135): per questo ogni pacco ha le proprie colonne, e le colonne
slot A e slot B servono solo ai conti sullo scarto e sui pacchi spariti.

    python tools/genera-excel.py
"""

import csv
import io
import json
import pathlib
import sys
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import percorsi as P  # noqa: E402
import privato  # noqa: E402

from openpyxl import Workbook  # noqa: E402
from openpyxl.chart import BarChart, Reference, ScatterChart, Series  # noqa: E402
from openpyxl.chart.data_source import NumFmt  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

OUT = P.CONSEGNA / "DATI-COMPLETI.xlsx"
SOSTA_MIN_ORE = 8
CALO_NATURALE_GIORNO = 0.07   # punti al giorno, misurato nella finestra 2
SOGLIA_PERDITA = 5

# Pacchi per chiave privata, con l'etichetta breve usata nelle intestazioni. I numeri di serie
# completi non stanno nello script, che e' pubblico: si leggono da tools/privato.py.
PACCHI = [("pacco_168", "...168 (proprietario)"),
          ("pacco_439", "...439 (proprietario, tolta ad agosto 2026)"),
          ("pacco_135", "...135 (centro assistenza)")]
PACCHI = [(k, "%s %s" % (privato.dato(k), e[e.index("("):])) for k, e in PACCHI]
# Quale pacco stava in quale slot, per finestra.
SLOT = {"1": ("pacco_168", "pacco_439"), "2": ("pacco_168", "pacco_439"),
        "3": ("pacco_439", "pacco_168"), "4": ("pacco_135", "pacco_168"),
        "5": ("pacco_135", "pacco_168")}
NOMI_FINESTRE = {"1": "1 - lug/ago 2025", "2": "2 - ago/set 2025", "L": "lacuna - nov 2025",
                 "3": "3 - lug/ago 2026", "4": "4 - ago 2026", "5": "5 - ago/nov 2026"}

NAVY, INK, SOFT, RULE = "091F3A", "172B45", "2E4A7D", "D9E2EE"


def f(x):
    """Numero da una cella di testo, o None."""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return x
    s = str(x).strip().replace(",", ".")
    if s in ("", "-", "--", "None"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def riga(finestra, quando, a, b, ta=None, tb=None, ca=None, cb=None, **altro):
    r = {"finestra": finestra, "quando": quando, "a": a, "b": b, "ta": ta, "tb": tb, "ca": ca, "cb": cb}
    r.update(altro)
    return r


def leggi_f1():
    righe = list(csv.reader(io.open(P.DATI / "finestra1-traccia.csv", encoding="utf-8-sig"), delimiter=";"))
    fuori = []
    for c in righe[1:]:
        if len(c) < 22 or not c[1].strip():
            continue
        try:
            q = datetime.strptime(c[1][:10] + " " + c[2].strip(), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        pct = lambda v: None if f(v) is None else round(f(v) * 100) if f(v) <= 1 else f(v)
        fuori.append(riga("1", q, pct(c[4]), pct(c[7]), f(c[5]), f(c[8]), f(c[6]), f(c[9]),
                          spare=pct(c[3]), tragitto_km=f(c[18]) or None, durata=c[19] if c[19] not in ("0:00:00", "") else None,
                          note=c[21].strip() or None))
    return fuori


def leggi_f23(n):
    fuori = []
    for c in csv.DictReader(io.open(P.DATI / ("finestra%s-letture.csv" % n), encoding="utf-8-sig"), delimiter=";"):
        q = datetime.strptime(c["data"] + " " + c["ora"], "%Y-%m-%d %H:%M:%S")
        a = next(k for k in c if k.startswith("A_pct"))
        b = next(k for k in c if k.startswith("B_pct"))
        fuori.append(riga(n, q, f(c[a]), f(c[b]), f(c["temp_A_C"]), f(c["temp_B_C"]), f(c["cicli_A"]), f(c["cicli_B"]),
                          km=f(c["odo_km"]), spare=f(c["spare_pct"]), uso30=f(c["usato_pct"]), autonomia=f(c["range_km"]),
                          tragitto_km=f(c["ride_km"]), durata=c["ride_time"] or None, note=c["note"] or None))
    return fuori


def leggi_jsonl(n, nome):
    fuori = []
    for l in io.open(P.DATI / nome, encoding="utf-8"):
        if not l.strip():
            continue
        b = json.loads(l)
        q = datetime.strptime(b["ts"][:19], "%Y-%m-%d %H:%M:%S")
        fuori.append(riga(n, q, f(b["a_pct"]), f(b["b_pct"]), f(b["temp_a_c"]), f(b["temp_b_c"]), f(b["cicli_a"]), f(b["cicli_b"]),
                          km=f(b["km_totali"]), spare=f(b["spare_pct"]), uso30=f(b["uso_30gg_pct"]), autonomia=f(b["autonomia_km"]),
                          consumo=f(b["consumo_pct_km"]), stato=b.get("stato"), tragitto_km=f(b["ultimo_tragitto_km"]),
                          durata=b.get("ultimo_tragitto_durata"), note=b.get("note")))
    return fuori


def leggi_lacuna():
    fuori = []
    for l in io.open(P.DATI / "lacuna-letture.jsonl", encoding="utf-8"):
        if not l.strip():
            continue
        b = json.loads(l)
        q = datetime.strptime(b["ts"][:16], "%Y-%m-%d %H:%M")
        fuori.append(riga("L", q, f(b.get("a_pct")), f(b.get("b_pct")), km=f(b.get("km")),
                          note="; ".join(x for x in (b.get("fonte"), b.get("nota")) if x)))
    return fuori


def serie_pacco(r, serie):
    """Carica, temperatura e cicli di un pacco in una lettura, secondo lo slot che occupava."""
    if r["finestra"] not in SLOT:
        return None, None, None
    sa, sb = SLOT[r["finestra"]]
    if serie == sa:
        # finestra 4: prima del 14/08/2026 10:08 nello slot A c'era un pacco diverso (2 cicli)
        if r["finestra"] == "4" and (r["ca"] is not None and r["ca"] < 100):
            return None, None, None
        return r["a"], r["ta"], r["ca"]
    if serie == sb:
        return r["b"], r["tb"], r["cb"]
    return None, None, None


def soste(letture):
    """Coppie di letture consecutive con lo stesso contachilometri e almeno SOSTA_MIN_ORE di distanza.

    Come in statistica-finestra5.py: le letture senza contachilometri si saltano prima di formare le
    coppie, e una sosta resta anche se un solo pacco e' misurabile; il foglio decide per formula
    quale pacco conta (carica > 0 a entrambi i capi e nessuna ricarica).
    """
    fuori = []
    for k in NOMI_FINESTRE:
        validi = [r for r in letture if r["finestra"] == k and r.get("km")]
        for x, y in zip(validi, validi[1:]):
            if x["km"] != y["km"] or (y["quando"] - x["quando"]).total_seconds() / 3600 < SOSTA_MIN_ORE:
                continue
            ok = lambda p, q: p is not None and q is not None and p > 0 and q > 0 and q <= p + 1
            if ok(x["a"], y["a"]) or ok(x["b"], y["b"]):
                fuori.append((x, y))
    fuori.sort(key=lambda c: c[0]["quando"])
    return fuori


def finestra1(wb):
    """Il foglio Dati dell'originale, con le stesse colonne e le stesse formule riga per riga."""
    ws = wb.create_sheet("Periodo 1")
    a, b = privato.dato("pacco_168"), privato.dato("pacco_439")
    intestazione(ws, ["Data e ora", "Riserva", "Slot 2 (A) %s" % a, "Temp. A °C", "Cicli A", "Slot 1 (B) %s" % b,
                      "Temp. B °C", "Cicli B", "Differenza A-B", "Consumo tragitto %s" % a, "Consumo tragitto %s" % b,
                      "Delta (B - A)", "#S1", "#S2", "#S3", "#S4", "Percorso km", "Tempo", "Media km/h", "Note"],
                 [16, 8, 10, 7, 7, 10, 7, 7, 10, 11, 11, 10, 6, 6, 6, 6, 9, 9, 8, 60])
    righe = list(csv.reader(io.open(P.DATI / "finestra1-traccia.csv", encoding="utf-8-sig"), delimiter=";"))
    for c in righe[1:]:
        if len(c) < 22 or not c[1].strip():
            continue
        try:
            q = datetime.strptime(c[1][:10] + " " + c[2].strip(), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        val = lambda x: f(x) if f(x) is not None else (x.strip() or "-")
        n = ws.max_row + 1
        ws.append([q, val(c[3]), val(c[4]), val(c[5]), val(c[6]), val(c[7]), val(c[8]), val(c[9]),
                   # dove l'autore aveva lasciato "-" pur avendo le due cariche (ricariche di
                   # allineamento e valori stimati dopo una schermata dimenticata) si tiene la sua scelta
                   "-" if c[10].strip() == "-" else
                   '=IF(AND(ISNUMBER(C{0}),ISNUMBER(F{0})),ROUND(C{0}-F{0},4),"-")'.format(n),
                   val(c[11]), val(c[12]),
                   '=IF(OR(NOT(ISNUMBER(J{0})),NOT(ISNUMBER(K{0}))),"valore mancante",ROUND(K{0}-J{0},4))'.format(n),
                   # le quattro formule dell'originale, senza modifiche nella logica
                   '=AND(I{0}>0,L{0}<0)'.format(n),
                   '=IF(L{0}="valore mancante",FALSE,AND(I{0}>0,L{0}>0))'.format(n),
                   '=AND(I{0}<0,L{0}<0)'.format(n),
                   '=IF(L{0}="valore mancante",FALSE,AND(I{0}<0,L{0}>0))'.format(n),
                   f(c[18]) or 0, c[19], f(c[20]) or 0, c[21].strip() or None])
        ws.cell(row=n, column=1).number_format = "dd/mm/yyyy hh:mm"
        for k in (2, 3, 6, 9, 10, 11, 12):
            ws.cell(row=n, column=k).number_format = "0%"
    return ws, ws.max_row


def statistiche_finestra1(wb, u):
    """Il foglio Simple statistics dell'originale, con le stesse formule."""
    ws = wb.create_sheet("Statistiche periodo 1")
    R = lambda col: "'Periodo 1'!%s2:%s%d" % (col, col, u)
    I, J, K, Q, S, M, N, O, Pp = R("I"), R("J"), R("K"), R("Q"), R("S"), R("M"), R("N"), R("O"), R("P")
    voci = [
        ("Statistiche del periodo 1, 24/07 - 16/08/2025, con le formule del foglio originale", None, None),
        ("A = slot 2, pacco ...168; B = slot 1, pacco ...439. Le percentuali sono frazioni: -0,0686 vuol dire -6,86 punti.", None, None),
        ("", None, None),
        ("Quante volte A-B è più grande di 3 punti (la ...439 sta abbastanza sotto)", '=COUNTIF(%s,">0.03")' % I, 10),
        ("Quante volte A-B è più grande di 0 (la ...439 sta sotto)", '=COUNTIF(%s,">0")' % I, 19),
        ("Quante volte A-B è minore di 0 (la ...168 sta sotto)", '=COUNTIF(%s,"<0")' % I, 22),
        ("#S1: A-B più grande di 0 e la ...439 ha consumato più della ...168", '=COUNTIF(%s,TRUE)' % M, 7),
        ("#S2: A-B più grande di 0 e la ...439 ha consumato meno della ...168", '=COUNTIF(%s,TRUE)' % N, 2),
        ("#S3: A-B minore di 0 e la ...439 ha consumato più della ...168", '=COUNTIF(%s,TRUE)' % O, 0),
        ("#S4: A-B minore di 0 e la ...439 ha consumato meno della ...168", '=COUNTIF(%s,TRUE)' % Pp, 13),
        ("", None, None),
        ("Tragitti registrati (percorso maggiore di 0 km)", '=COUNTIF(%s,">0")' % Q, 81),
        ("Distanza totale percorsa, km", '=ROUND(SUM(%s),1)' % Q, 467.4),
        ("Distanza media per tragitto, km", '=ROUND(AVERAGEIF(%s,">0"),1)' % Q, 5.8),
        ("Velocità media complessiva, km/h", '=ROUND(AVERAGEIF(%s,">0"),1)' % S, 29.1),
        ("Consumo medio per tragitto, A", '=ROUND(AVERAGEIFS(%s,%s,"<0"),4)' % (J, J), -0.0686),
        ("Consumo medio per tragitto, B", '=ROUND(AVERAGEIFS(%s,%s,"<0"),4)' % (K, K), -0.0678),
        ("Consumo massimo su un tragitto, A", '=_xlfn.MINIFS(%s,%s,"<0")' % (J, J), -0.23),
        ("Consumo massimo su un tragitto, B", '=_xlfn.MINIFS(%s,%s,"<0")' % (K, K), -0.22),
        ("Consumo medio per km, A (media dei tragitti, come nell'originale)", '=ROUND(SUMIFS(%s,%s,"<0")/SUMIFS(%s,%s,"<0"),4)' % (J, J, Q, J), -0.0112),
        ("Consumo medio per km, B (media dei tragitti, come nell'originale)", '=ROUND(SUMIFS(%s,%s,"<0")/SUMIFS(%s,%s,"<0"),4)' % (K, K, Q, K), -0.0111),
        ("", None, None),
        ("Differenza A-B, media", '=ROUND(AVERAGEIFS(%s,%s,"<>-"),4)' % (I, I), 0.0024),
        ("Differenza A-B, massima (A molto sopra B)", '=MAX(%s)' % I, 0.10),
        ("Differenza A-B, minima (B sopra A)", '=ROUND(_xlfn.MINIFS(%s,%s,"<>"),4)' % (I, I), -0.05),
        ("", None, None),
        ("Scariche a vuoto (percorso 0, differenza A-B diversa da 0)", '=COUNTIFS(%s,0,%s,"<>0",%s,"<>-")' % (Q, I, I), 11),
        ("   di cui A si è scaricata più di B", '=COUNTIFS(%s,0,%s,">0")' % (Q, I), 5),
        ("   di cui B si è scaricata più di A", '=COUNTIFS(%s,0,%s,"<0")' % (Q, I), 6),
    ]
    ws.append(["Grandezza", "Valore (formula)", "Valore del foglio originale"])
    for t, fo, orig in voci:
        ws.append([t, fo, orig])
    ws.append([])
    ws.append(["Il consumo per km dell'originale divide il consumo per i soli chilometri dei tragitti in cui quel pacco ha un consumo registrato."])
    ws.append(["Il report di diagnosi lo ricalcola come rapporto fra consumo totale e chilometri totali sui tragitti con il dato completo:"])
    ws.append(["0,99 punti/km sulla ...168 e 0,98 sulla ...439. La differenza dipende dal modo di fare la media, non dai dati."])
    ws.column_dimensions["A"].width = 80
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 24
    ws["A2"].font = Font(name="Roboto Slab", bold=True, size=12, color=NAVY)
    for c in ws[1]:
        c.font = Font(name="Lato", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
    return ws


# ---------------------------------------------------------------------- periodi uniformi
# Dal 2026-12-04, su richiesta del proprietario: il foglio dati e il foglio di statistiche del
# periodo 1 si ripetono per ogni periodo e per lo storico intero, con le stesse colonne e gli
# stessi conti, in punti percentuali (il foglio originale del periodo 1 usava frazioni).
COLONNE_U = ["Periodo", "Data e ora", "Km totali", "Slot A %", "Slot B %", "Temp. A °C", "Temp. B °C", "Cicli A", "Cicli B",
             "Differenza A-B", "Km percorsi", "Ore dalla lettura precedente", "Consumo tragitto A (punti)",
             "Consumo tragitto B (punti)", "Delta consumo (B - A)", "#S1", "#S2", "#S3", "#S4", "Riserva %",
             "Autonomia km", "Note"]
LARGHEZZE_U = [16, 16, 9, 8, 8, 7, 7, 7, 7, 9, 9, 9, 10, 10, 10, 6, 6, 6, 6, 8, 9, 60]
KM_MAX_TRAGITTO, ORE_MAX_TRAGITTO = 60, 12


def foglio_uniforme(wb, nome, righe, titolo_a="Slot A %", titolo_b="Slot B %"):
    """Una riga per lettura; differenza, chilometri, consumo e scenari sono formule riga per riga.

    Il consumo di un tragitto e' la carica persa fra due letture consecutive dello stesso periodo
    con il contachilometri avanzato di non piu' di KM_MAX_TRAGITTO km, a non piu' di
    ORE_MAX_TRAGITTO ore di distanza, senza ricarica in mezzo e con il pacco leggibile ai due capi.
    Nel periodo 1 il contachilometri non c'e' e i km sono quelli del tragitto scritti a mano.
    """
    ws = wb.create_sheet(nome)
    cols = list(COLONNE_U)
    cols[3], cols[4] = titolo_a, titolo_b
    intestazione(ws, cols, LARGHEZZE_U)
    for r in righe:
        n, p = ws.max_row + 1, ws.max_row
        km = ('=IF(AND(A{0}=A{1},ISNUMBER(C{0}),ISNUMBER(C{1})),C{0}-C{1},"")'.format(n, p)
              if r["finestra"] != "1" else (r.get("tragitto_km") or 0))
        cons = lambda c: ('=IF(AND(A{0}=A{1},ISNUMBER(K{0}),N(K{0})>0,N(K{0})<={2},N(L{0})<={3},N({4}{0})>0,N({4}{1})>0,'
                          'N({4}{0})<=N({4}{1})),{4}{1}-{4}{0},"")').format(n, p, KM_MAX_TRAGITTO, ORE_MAX_TRAGITTO, c)
        ws.append([NOMI_FINESTRE[r["finestra"]], r["quando"], r.get("km"), r["a"], r["b"], r["ta"], r["tb"], r["ca"], r["cb"],
                   '=IF(AND(N(D{0})>0,N(E{0})>0),D{0}-E{0},"")'.format(n), km,
                   '=IF(A{0}=A{1},ROUND((B{0}-B{1})*24,2),"")'.format(n, p),
                   cons("D"), cons("E"),
                   '=IF(AND(ISNUMBER(M{0}),ISNUMBER(N{0})),N{0}-M{0},"")'.format(n),
                   '=AND(ISNUMBER(J{0}),ISNUMBER(O{0}),N(J{0})>0,N(O{0})>0)'.format(n),
                   '=AND(ISNUMBER(J{0}),ISNUMBER(O{0}),N(J{0})>0,N(O{0})<0)'.format(n),
                   '=AND(ISNUMBER(J{0}),ISNUMBER(O{0}),N(J{0})<0,N(O{0})>0)'.format(n),
                   '=AND(ISNUMBER(J{0}),ISNUMBER(O{0}),N(J{0})<0,N(O{0})<0)'.format(n),
                   r.get("spare"), r.get("autonomia"), r.get("note")])
        ws.cell(row=n, column=2).number_format = "dd/mm/yyyy hh:mm"
    u = ws.max_row
    # grafici del periodo, come nel foglio originale: carica dei due slot e loro differenza nel tempo
    for titolo, serie, ancora in (("Carica dei due slot nel tempo (per cento)", ((4, titolo_a), (5, titolo_b)), "X1"),
                                  ("Differenza A - B nel tempo (punti)", ((10, "A - B"),), "X24")):
        sc = ScatterChart()
        sc.title = "%s - %s" % (nome, titolo)
        sc.style = 13
        for c, t in serie:
            se = Series(Reference(ws, min_col=c, min_row=2, max_row=u), Reference(ws, min_col=2, min_row=2, max_row=u), title=t)
            se.marker.symbol = "circle"
            se.marker.size = 3
            se.graphicalProperties.line.noFill = True
            sc.series.append(se)
        sc.x_axis.numFmt = NumFmt(formatCode="dd/mm/yy", sourceLinked=False)
        if len(serie) == 1:
            sc.legend = None
        sc.width, sc.height = 22, 11
        ws.add_chart(sc, ancora)
    return ws, u


def statistiche_uniformi(ws, foglio, u, periodo, us):
    """Gli stessi conti per ogni periodo, scritti a partire dalla prima riga libera di ws.

    periodo e' il nome del periodo oppure "*" per tutto lo storico: i conti filtrano la colonna
    Periodo con quel criterio, e "*" in COUNTIFS e SUMIFS vale per qualunque testo.
    """
    R = lambda c: "'%s'!$%s$2:$%s$%d" % (foglio, c, c, u)
    S = lambda c: "Soste!$%s$2:$%s$%d" % (c, c, max(us, 2))
    A, cr = R("A"), '"%s"' % periodo
    ci = lambda *coppie: ",".join([A, cr] + ["%s,%s" % (R(c), v) for c, v in coppie])
    cs = lambda *coppie: ",".join([S("A"), cr] + ["%s,%s" % (S(c), v) for c, v in coppie])
    voci = [
        ("Letture", "=COUNTIFS(%s)" % ci()),
        ("Letture con entrambi i pacchi leggibili", '=COUNTIFS(%s)' % ci(("J", '">=-100"'))),
        ("", None),
        ("Quante volte A-B è più grande di 3 punti (B sta abbastanza sotto)", '=COUNTIFS(%s)' % ci(("J", '">3"'))),
        ("Quante volte A-B è più grande di 0 (B sta sotto)", '=COUNTIFS(%s)' % ci(("J", '">0"'))),
        ("Quante volte A-B è minore di 0 (A sta sotto)", '=COUNTIFS(%s)' % ci(("J", '"<0"'))),
        ("Quante volte A e B sono uguali", '=COUNTIFS(%s)' % ci(("J", "0"))),
        ("Probabilità di vedere uno sbilanciamento così o più forte se nessuno dei due slot fosse più basso dell'altro (letture)",
         "=IFERROR(MIN(1,2*_xlfn.BINOM.DIST(MIN(B{0},B{1}),B{0}+B{1},0.5,TRUE)),\"\")"),
        ("#S1: B sotto e B ha consumato di più nel tragitto", '=COUNTIFS(%s)' % ci(("P", "TRUE"))),
        ("#S2: B sotto e B ha consumato di meno", '=COUNTIFS(%s)' % ci(("Q", "TRUE"))),
        ("#S3: A sotto e B ha consumato di più", '=COUNTIFS(%s)' % ci(("R", "TRUE"))),
        ("#S4: A sotto e B ha consumato di meno", '=COUNTIFS(%s)' % ci(("S", "TRUE"))),
        ("", None),
        ("Tragitti con consumo misurato su almeno un pacco", '=COUNTIFS(%s)+COUNTIFS(%s)-COUNTIFS(%s)' % (
            ci(("M", '">=0"')), ci(("N", '">=0"')), ci(("M", '">=0"'), ("N", '">=0"')))),
        ("Km percorsi fra letture consecutive", '=ROUND(SUMIFS(%s,%s),1)' % (R("K"), ci(("K", '">0"')))),
        ("Km medi fra due letture con chilometri", '=IFERROR(ROUND(AVERAGEIFS(%s,%s),1),"")' % (R("K"), ci(("K", '">0"')))),
        ("Consumo medio per tragitto, A (punti)", '=IFERROR(ROUND(AVERAGEIFS(%s,%s),2),"")' % (R("M"), ci(("M", '">=0"')))),
        ("Consumo medio per tragitto, B (punti)", '=IFERROR(ROUND(AVERAGEIFS(%s,%s),2),"")' % (R("N"), ci(("N", '">=0"')))),
        ("Consumo massimo su un tragitto, A (punti)", '=IF(COUNTIFS(%s)=0,"",_xlfn.MAXIFS(%s,%s))' % (ci(("M", '">=0"')), R("M"), ci(("M", '">=0"')))),
        ("Consumo massimo su un tragitto, B (punti)", '=IF(COUNTIFS(%s)=0,"",_xlfn.MAXIFS(%s,%s))' % (ci(("N", '">=0"')), R("N"), ci(("N", '">=0"')))),
        ("Consumo per km, A (consumo totale diviso km totali; fra due letture, quindi comprende la carica persa nella sosta in mezzo)", '=IFERROR(ROUND(SUMIFS(%s,%s)/SUMIFS(%s,%s),2),"")' % (R("M"), ci(("M", '">=0"')), R("K"), ci(("M", '">=0"')))),
        ("Consumo per km, B (come sopra)", '=IFERROR(ROUND(SUMIFS(%s,%s)/SUMIFS(%s,%s),2),"")' % (R("N"), ci(("N", '">=0"')), R("K"), ci(("N", '">=0"')))),
        ("Autonomia mostrata con entrambi gli slot al 100 per cento, media km", '=IFERROR(ROUND(AVERAGEIFS(%s,%s),1),"")' % (R("U"), ci(("D", "100"), ("E", "100"), ("U", '">0"')))),
        ("", None),
        ("Differenza A-B, media (punti)", '=IFERROR(ROUND(AVERAGEIFS(%s,%s),2),"")' % (R("J"), ci(("J", '">=-100"')))),
        ("Differenza A-B, massima (A molto sopra B)", '=IF(B{2}=0,"",_xlfn.MAXIFS(%s,%s))' % (R("J"), ci(("J", '">=-100"')))),
        ("Differenza A-B, minima (B sopra A)", '=IF(B{2}=0,"",_xlfn.MINIFS(%s,%s))' % (R("J"), ci(("J", '">=-100"')))),
        ("", None),
        ("Scariche a vuoto (nessun km fra due letture, differenza A-B diversa da 0)", '=COUNTIFS(%s)' % ci(("K", "0"), ("J", '"<>0"'), ("J", '">=-100"'))),
        ("   di cui A si è scaricata più di B", '=COUNTIFS(%s)' % ci(("K", "0"), ("J", '"<0"'))),
        ("   di cui B si è scaricata più di A", '=COUNTIFS(%s)' % ci(("K", "0"), ("J", '">0"'))),
        ("", None),
        ("Letture con lo slot A sparito (0 per cento e 0 gradi, B carico)", '=COUNTIFS(%s)' % ci(("D", "0"), ("F", "0"), ("E", '">0"'))),
        ("Letture con lo slot B sparito (0 per cento e 0 gradi, A carico)", '=COUNTIFS(%s)' % ci(("E", "0"), ("G", "0"), ("D", '">0"'))),
        ("", None),
        ("Soste di almeno %d ore con entrambi i pacchi misurabili" % SOSTA_MIN_ORE, '=COUNTIFS(%s)' % cs(("L", '">=0"'))),
        ("   ore di sosta in tutto", '=ROUND(SUMIFS(%s,%s),1)' % (S("I"), cs(("L", '">=0"')))),
        ("   punti persi dallo slot A in tutto", '=SUMIFS(%s,%s)' % (S("J"), cs(("L", '">=0"')))),
        ("   punti persi dallo slot B in tutto", '=SUMIFS(%s,%s)' % (S("K"), cs(("L", '">=0"')))),
        ("   punti persi al giorno, media dei due slot", '=IFERROR(ROUND((B{3}+B{4})/2/B{5}*24,2),"")'),
        ("   soste con perdita di %d punti o più" % SOGLIA_PERDITA, '=COUNTIFS(%s)' % cs(("N", '"sì"'))),
        ("   soste stabili (al massimo 1 punto)", '=COUNTIFS(%s)' % cs(("L", '"<=1"'))),
    ]
    inizio = ws.max_row + 1
    ws.append(["Grandezza", "Valore (formula)"])
    for c in ws[ws.max_row]:
        c.font = Font(name="Lato", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
    riga_di = {}
    for t, fo in voci:
        riga_di[t] = ws.max_row + 1
        ws.append([t, fo])
    # i rimandi interni: B{0}/B{1} sono i conteggi sopra e sotto zero, B{2} le letture leggibili,
    # B{3}..B{5} i punti persi e le ore di sosta
    rif = [riga_di["Quante volte A-B è più grande di 0 (B sta sotto)"], riga_di["Quante volte A-B è minore di 0 (A sta sotto)"],
           riga_di["Letture con entrambi i pacchi leggibili"], riga_di["   punti persi dallo slot A in tutto"],
           riga_di["   punti persi dallo slot B in tutto"], riga_di["   ore di sosta in tutto"]]
    for r in ws.iter_rows(min_row=inizio + 1, max_row=ws.max_row, min_col=2, max_col=2):
        if isinstance(r[0].value, str) and "{" in r[0].value:
            r[0].value = r[0].value.replace("{0}", str(rif[0])).replace("{1}", str(rif[1])).replace("{2}", str(rif[2])) \
                .replace("{3}", str(rif[3])).replace("{4}", str(rif[4])).replace("{5}", str(rif[5]))
    ws.column_dimensions["A"].width = 95
    ws.column_dimensions["B"].width = 18
    return inizio


def foglio_statistiche(wb, nome, foglio, u, periodo, us, descrizione):
    ws = wb.create_sheet(nome)
    ws.append([descrizione])
    ws["A1"].font = Font(name="Roboto Slab", bold=True, size=12, color=NAVY)
    ws.append(["Valori in punti percentuali. A e B sono gli slot dell'app; quale pacco stava in quale slot è scritto nel foglio Leggimi."])
    ws.append([])
    statistiche_uniformi(ws, foglio, u, periodo, us)
    return ws


def giorni_e_prove(wb, letture, us):
    """Il foglio Giorni e il foglio Prove statistiche.

    Le prove usano soltanto formule native di Excel (BINOM.DIST, HYPGEOM.DIST, RANK.AVG, CORREL,
    T.DIST.2T), cosi' chi apre il file vede da dove viene ogni probabilita' e la ricalcola. Ogni prova
    dice in chiaro che cosa presume: dove le letture non sono indipendenti fra loro si conta per
    giorno invece che per lettura.
    """
    wl = wb["Letture"]
    cl = {c.value: get_column_letter(c.column) for c in wl[1]}
    ul = wl.max_row
    LR = lambda nome: "Letture!$%s$2:$%s$%d" % (cl[nome], cl[nome], ul)
    # ---------------------------------------------------------------- Giorni
    wg = wb.create_sheet("Giorni")
    intestazione(wg, ["Periodo", "Giorno", "Letture con entrambi gli slot", "Differenza A-B media del giorno (formula)", "Slot più basso"],
                 [18, 12, 12, 14, 12])
    visti = []
    for r in letture:
        if r["a"] and r["b"] and r["a"] > 0 and r["b"] > 0 and (r["finestra"], r["quando"].date()) not in visti:
            visti.append((r["finestra"], r["quando"].date()))
    for k, g in visti:
        n = wg.max_row + 1
        crit = '%s,A%d,%s,">="&B%d,%s,"<"&(B%d+1)' % (LR("Finestra"), n, LR("Data e ora"), n, LR("Data e ora"), n)
        wg.append([NOMI_FINESTRE[k], datetime(g.year, g.month, g.day),
                   '=COUNTIFS(%s,%s,">=-100")' % (crit, LR("Differenza A-B (formula)")),
                   '=IFERROR(ROUND(AVERAGEIFS(%s,%s),2),"")' % (LR("Differenza A-B (formula)"), crit),
                   '=IF(D{0}="","",IF(D{0}<0,"A",IF(D{0}>0,"B","pari")))'.format(n)])
        wg.cell(row=n, column=2).number_format = "dd/mm/yyyy"
    ug = wg.max_row
    G = lambda c: "Giorni!$%s$2:$%s$%d" % (c, c, ug)
    S = lambda c: "Soste!$%s$2:$%s$%d" % (c, c, us)

    # ---------------------------------------------------------------- Prove statistiche
    wp = wb.create_sheet("Prove statistiche", 2)
    wp.append(["Prove statistiche: quanto è probabile che quello che si vede sia un caso"])
    wp["A1"].font = Font(name="Roboto Slab", bold=True, size=14, color=NAVY)
    wp.append(["Ogni prova dà una probabilità: quanto sarebbe probabile vedere un risultato come questo, o più netto, se la spiegazione innocua fosse vera."])
    wp.append(["Sotto 0,05 (una volta su venti) si dice di solito che il caso non basta a spiegarlo; sotto 0,001 il caso è praticamente escluso."])
    wp.append(["Una probabilità alta non dimostra che la spiegazione innocua sia vera: dice solo che questi dati non bastano a escluderla."])
    wp.append(["Tutte le formule leggono i fogli Soste, Letture e Giorni, e si possono controllare cella per cella."])
    wp.append([])
    p1, p2 = NOMI_FINESTRE["1"], NOMI_FINESTRE["2"]
    nuovi = [NOMI_FINESTRE[k] for k in ("3", "4", "5")]
    som = lambda col, nomi, extra="": "+".join('SUMIFS(%s,%s,"%s",%s,">=0"%s)' % (S(col), S("A"), x, S("L"), extra) for x in nomi)
    cnt = lambda nomi, crit: "+".join('COUNTIFS(%s,"%s",%s,">=0"%s)' % (S("A"), x, S("L"), crit) for x in nomi)
    c168 = privato.dato("pacco_168")[-3:]
    blocchi = []

    def blocco(titolo, domanda, righe, lettura):
        wp.append([titolo])
        wp[wp.max_row][0].font = Font(name="Roboto Slab", bold=True, size=12, color=NAVY)
        wp.append([domanda])
        wp[wp.max_row][0].alignment = Alignment(wrap_text=True)
        # la riga di partenza si legge dopo aver scritto titolo e domanda: una riga vuota appesa con
        # append([]) non fa crescere max_row, e un conto fatto prima sbaglierebbe tutti i rimandi
        base = wp._current_row + 1
        for valori in righe:
            wp.append([v.format(*range(base, base + len(righe))) if isinstance(v, str) and v.startswith("=") else v
                       for v in valori])
        wp.append(["Come si legge", lettura])
        wp[wp.max_row][1].alignment = Alignment(wrap_text=True)
        wp.append([])
        blocchi.append(base)
        return base

    # 1 - lo stesso pacco da fermo, 2025 contro 2026
    blocco("1. Lo stesso pacco, fermo, nel 2025 e nel 2026",
           "Il pacco ...%s è sempre stato a bordo. Se perdesse carica da fermo allo stesso ritmo nel 2025 e nel 2026, i punti persi si dividerebbero fra i due anni in proporzione alle ore di sosta." % c168,
           [("Punti persi da fermo nel 2025 (periodo 2)", "=%s" % som("R", [p2])),
            ("Ore di sosta nel 2025", "=ROUND(%s,1)" % som("I", [p2])),
            ("Punti persi da fermo nel 2026 (periodi 3, 4 e 5)", "=%s" % som("R", nuovi)),
            ("Ore di sosta nel 2026", "=ROUND(%s,1)" % som("I", nuovi)),
            ("Punti al giorno nel 2025", "=IFERROR(ROUND(B{0}/B{1}*24,2),\"\")"),
            ("Punti al giorno nel 2026", "=IFERROR(ROUND(B{2}/B{3}*24,2),\"\")"),
            ("Probabilità che la differenza sia un caso (stesso ritmo nei due anni)",
             "=_xlfn.BINOM.DIST(B{0},B{0}+B{2},B{1}/(B{1}+B{3}),TRUE)")],
           "Se la probabilità è piccolissima, lo stesso pacco nelle stesse condizioni di sosta ha cominciato a perdere carica da fermo molto più in fretta. Il conto presume che le perdite siano eventi indipendenti a ritmo costante in ciascun anno.")

    # 2 - i due pacchi perdono insieme
    blocco("2. I due pacchi perdono carica insieme",
           "Se ogni pacco perdesse carica per conto suo, una forte perdita su un pacco non renderebbe più probabile una forte perdita sull'altro nella stessa sosta.",
           [("Soste in cui entrambi i pacchi perdono 5 punti o più", '=%s' % cnt(NOMI_FINESTRE.values(), ',%s,">=5",%s,">=5"' % (S("J"), S("K")))),
            ("Soste in cui solo lo slot A perde 5 punti o più", '=%s' % cnt(NOMI_FINESTRE.values(), ',%s,">=5",%s,"<5"' % (S("J"), S("K")))),
            ("Soste in cui solo lo slot B perde 5 punti o più", '=%s' % cnt(NOMI_FINESTRE.values(), ',%s,"<5",%s,">=5"' % (S("J"), S("K")))),
            ("Soste in cui nessuno dei due perde 5 punti", '=%s' % cnt(NOMI_FINESTRE.values(), ',%s,"<5",%s,"<5"' % (S("J"), S("K")))),
            ("Probabilità che la coincidenza sia un caso (pacchi indipendenti)",
             "=1-_xlfn.HYPGEOM.DIST(B{0}-1,B{0}+B{1},B{0}+B{2},SUM(B{0}:B{3}),TRUE)"),
            ("Legame fra punti persi dallo slot A e dallo slot B nella stessa sosta (1 = sempre insieme, 0 = nessun legame)",
             '=ROUND(CORREL(%s,%s),2)' % (S("J"), S("K")))],
           "Se la probabilità è piccolissima, le forti perdite dei due pacchi non sono indipendenti: arrivano insieme, anche quando uno dei due pacchi è del centro assistenza. È quello che ci si aspetta se a consumare è qualcosa che i due pacchi hanno in comune, cioè il veicolo.")

    # 3 - durata e perdita
    blocco("3. La perdita non cresce con la durata della sosta",
           "Una batteria che si scarica da sola perde di più nelle soste più lunghe. Si confronta l'ordine delle soste per durata con l'ordine per carica persa (il più perso dei due pacchi).",
           [("Soste misurabili", '=COUNT(%s)' % S("O")),
            ("Legame fra durata e perdita, per ordine (1 = più lunga sempre più persa, 0 = nessun legame)", '=ROUND(CORREL(%s,%s),2)' % (S("P"), S("Q"))),
            ("Probabilità di un legame così o più forte se la perdita non dipendesse dalla durata",
             "=IFERROR(_xlfn.T.DIST.2T(ABS(B{1})*SQRT((B{0}-2)/(1-B{1}^2)),B{0}-2),\"\")"),
            ("Legame sui valori invece che sull'ordine (sensibile alle soste più lunghe)", '=ROUND(CORREL(%s,%s),2)' % (S("O"), S("L")))],
           "Se il legame per ordine è debole e la probabilità non è piccola, la carica persa da fermo non dipende da quanto dura la sosta: si perde a scatti, non goccia a goccia. Il legame sui valori è più alto solo perché una sosta di cinque giorni ha perso 19 punti; per questo conta quello per ordine.")

    # 4 - lo slot piu' basso, giorno per giorno
    righe = [("Periodo", "Giorni con lo slot A più basso", "Giorni con lo slot B più basso",
              "Probabilità che sia un caso (nessuno slot sistematicamente più basso)")]
    for k in ("1", "2", "3", "4", "5"):
        x = NOMI_FINESTRE[k]
        ca = 'COUNTIFS(%s,"%s",%s,"A")' % (G("A"), x, G("E"))
        cb = 'COUNTIFS(%s,"%s",%s,"B")' % (G("A"), x, G("E"))
        righe.append((x, "=" + ca, "=" + cb, "=IFERROR(MIN(1,2*_xlfn.BINOM.DIST(MIN(%s,%s),%s+%s,0.5,TRUE)),\"\")" % (ca, cb, ca, cb)))
    blocco("4. Quale slot è più scarico, giorno per giorno",
           "Le letture dello stesso giorno non sono indipendenti, quindi si conta per giorno: in quanti giorni la media dello slot A è sotto quella dello slot B, e viceversa. Se nessuno slot fosse sistematicamente più basso, i giorni si dividerebbero a metà.",
           righe,
           "Periodi 1-2: A = ...168, B = ...439. Periodo 3: A = ...439, B = ...168. Periodi 4-5: A = ...135, B = ...168. Nel 2026 lo slot più basso è sempre lo slot A, con due pacchi diversi: sembra quindi legato allo slot A o al suo ramo, e non soltanto al pacco ...439.")

    # 5 - pacchi spariti per slot
    p45 = [NOMI_FINESTRE["4"], NOMI_FINESTRE["5"]]
    spariti = lambda zero, temp, altro: "+".join('COUNTIFS(%s,"%s",%s,0,%s,0,%s,">0")' % (LR("Finestra"), x, LR(zero), LR(temp), LR(altro)) for x in p45)
    blocco("5. Quale pacco sparisce, da agosto a novembre 2026",
           "Se a sparire fosse un pacco difettoso, le letture con un pacco sparito riguarderebbero soprattutto quello.",
           [("Letture con lo slot A (...135, del centro) sparito", "=" + spariti("Slot A carica %", "Slot A temp °C", "Slot B carica %")),
            ("Letture con lo slot B (...168, mio) sparito", "=" + spariti("Slot B carica %", "Slot B temp °C", "Slot A carica %")),
            ("Probabilità di una divisione così o più squilibrata se i due pacchi sparissero ugualmente",
             "=MIN(1,2*_xlfn.BINOM.DIST(MIN(B{0},B{1}),B{0}+B{1},0.5,TRUE))")],
           "Una probabilità alta vuol dire che i due pacchi spariscono più o meno allo stesso modo: il problema non sembra di un pacco solo. Non dimostra che sia del veicolo, ma è quello che ci si aspetta se lo è.")

    # 6 - forti perdite 2025 contro 2026
    blocco("6. Soste con forti perdite, 2025 contro 2026",
           "Conta le soste, non i punti: in quale anno una sosta finisce più spesso con 5 punti persi o più.",
           [("Soste del 2025 con forte perdita", '=%s' % cnt([p2], ',%s,"sì"' % S("N"))),
            ("Soste del 2025 in tutto", '=%s' % cnt([p2], "")),
            ("Soste del 2026 con forte perdita", '=%s' % cnt(nuovi, ',%s,"sì"' % S("N"))),
            ("Soste del 2026 in tutto", '=%s' % cnt(nuovi, "")),
            ("Probabilità che il 2026 abbia tante o più forti perdite per caso",
             "=1-_xlfn.HYPGEOM.DIST(B{2}-1,B{3},B{0}+B{2},B{1}+B{3},TRUE)")],
           "Le soste misurate del 2025 sono solo cinque, quindi questa prova è debole: una probabilità alta qui non vuol dire che non sia cambiato niente, ma che contando le soste del 2025 non lo si può dire. La prova 1, che conta i punti persi dallo stesso pacco, è molto più forte.")

    wp.column_dimensions["A"].width = 100
    wp.column_dimensions["B"].width = 60
    wp.column_dimensions["C"].width = 22
    wp.column_dimensions["D"].width = 30
    return wp


def intestazione(ws, valori, larghezze):
    ws.append(valori)
    for i, w in enumerate(larghezze, 1):
        c = ws.cell(row=ws.max_row, column=i)
        c.font = Font(name="Lato", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A%d" % (ws.max_row + 1)


def main():
    letture = leggi_f1() + leggi_f23("2") + leggi_lacuna() + leggi_f23("3") + \
        leggi_jsonl("4", "finestra4-letture.jsonl") + leggi_jsonl("5", "finestra5-letture.jsonl")
    letture.sort(key=lambda r: r["quando"])
    wb = Workbook()

    # ------------------------------------------------------------------ Letture
    wl = wb.active
    wl.title = "Letture"
    cols = ["Finestra", "Data e ora", "Km totali", "Slot A carica %", "Slot B carica %", "Slot A temp °C", "Slot B temp °C"]
    for s, e in PACCHI:
        cols += ["%s carica %%" % e, "%s temp °C" % e, "%s cicli" % e]
    cols += ["Riserva %", "Uso 30 giorni %", "Autonomia km", "Consumo %/km", "Ultimo tragitto km", "Ultimo tragitto durata",
             "Scarto fra gli slot (formula)", "Pacco sparito (formula)", "Differenza A-B (formula)", "Note"]
    intestazione(wl, cols, [16, 17, 10, 9, 9, 9, 9] + [11, 9, 8] * 3 + [9, 9, 10, 9, 10, 10, 11, 10, 10, 60])
    for r in letture:
        v = [NOMI_FINESTRE[r["finestra"]], r["quando"], r.get("km"), r["a"], r["b"], r["ta"], r["tb"]]
        for s, _ in PACCHI:
            v += list(serie_pacco(r, s))
        v += [r.get("spare"), r.get("uso30"), r.get("autonomia"), r.get("consumo"), r.get("tragitto_km"), r.get("durata")]
        n = wl.max_row + 1
        v += ['=IF(AND(ISNUMBER(D%d),ISNUMBER(E%d),D%d>0,E%d>0),ABS(D%d-E%d),"")' % ((n,) * 6),
              '=IF(OR(AND(D%d=0,F%d=0,E%d>0),AND(E%d=0,G%d=0,D%d>0)),1,0)' % ((n,) * 6),
              '=IF(AND(N(D%d)>0,N(E%d)>0),D%d-E%d,"")' % ((n,) * 4),
              r.get("note")]
        wl.append(v)
        wl.cell(row=n, column=2).number_format = "dd/mm/yyyy hh:mm"
    ultima = wl.max_row
    col = {nome: get_column_letter(i + 1) for i, nome in enumerate(cols)}

    # ------------------------------------------------------------------ Soste
    wsos = wb.create_sheet("Soste")
    intestazione(wsos, ["Finestra", "Inizio", "Fine", "Km", "Slot A inizio %", "Slot A fine %", "Slot B inizio %", "Slot B fine %",
                        "Ore (formula)", "Persi slot A", "Persi slot B", "Persi, il massimo", "Calo naturale atteso",
                        "Perdita di %d punti o più" % SOGLIA_PERDITA, "Ore, solo soste misurabili", "Rango delle ore",
                        "Rango della perdita", "Persi dal pacco ...%s" % privato.dato("pacco_168")[-3:]],
                 [16, 17, 17, 9, 9, 9, 9, 9, 9, 9, 9, 10, 11, 12, 10, 9, 9, 10])
    coppie = soste(letture)
    us_prev = len(coppie) + 1
    for x, y in coppie:
        n = wsos.max_row + 1
        # il pacco ...168 e' sempre a bordo: nello slot A nei periodi 1-2, nello slot B dal periodo 3
        c168 = "J" if SLOT[x["finestra"]][0] == "pacco_168" else "K"
        wsos.append([NOMI_FINESTRE[x["finestra"]], x["quando"], y["quando"], x["km"], x["a"], y["a"], x["b"], y["b"],
                     "=ROUND((C%d-B%d)*24,1)" % (n, n),
                     # un pacco conta solo se e' carico a entrambi i capi e non e' stato ricaricato
                     '=IF(AND(N(E%d)>0,N(F%d)>0,N(F%d)<=N(E%d)+1),E%d-F%d,"")' % ((n,) * 6),
                     '=IF(AND(N(G%d)>0,N(H%d)>0,N(H%d)<=N(G%d)+1),G%d-H%d,"")' % ((n,) * 6),
                     # il massimo solo dove entrambi i pacchi sono misurabili, come nel report
                     '=IF(AND(ISNUMBER(J%d),ISNUMBER(K%d)),MAX(J%d,K%d),"")' % ((n,) * 4),
                     "=ROUND(%s*I%d/24,2)" % (CALO_NATURALE_GIORNO, n),
                     '=IF(L%d="","",IF(L%d>=%d,"sì","no"))' % (n, n, SOGLIA_PERDITA),
                     '=IF(ISNUMBER(L%d),I%d,"")' % (n, n),
                     '=IF(ISNUMBER(O{0}),_xlfn.RANK.AVG(O{0},$O$2:$O${1},1),"")'.format(n, us_prev),
                     '=IF(ISNUMBER(L{0}),_xlfn.RANK.AVG(L{0},$L$2:$L${1},1),"")'.format(n, us_prev),
                     '=IF(ISNUMBER(L%d),%s%d,"")' % (n, c168, n)])
        wsos.cell(row=n, column=2).number_format = wsos.cell(row=n, column=3).number_format = "dd/mm/yyyy hh:mm"
    us = wsos.max_row

    # ------------------------------------------------------------------ Riepilogo
    wr = wb.create_sheet("Riepilogo", 0)
    intestazione(wr, ["Finestra", "Letture", "Km da", "Km a", "Consumo medio %/km", "Autonomia media al 100% (km)",
                      "Letture con slot allineati entro 1 punto", "Letture con entrambi gli slot", "Pacchi spariti",
                      "Soste con entrambi i pacchi misurabili", "Soste con perdita di %d punti o più" % SOGLIA_PERDITA, "Perdita media in quelle soste",
                      "Soste stabili (al massimo 1 punto)"],
                 [18, 9, 9, 9, 11, 12, 12, 11, 9, 9, 12, 11, 11])
    L = "Letture!"
    for k, nome in NOMI_FINESTRE.items():
        n = wr.max_row + 1
        fl = "%s$A$2:$A$%d" % (L, ultima)
        rng = lambda c: "%s$%s$2:$%s$%d" % (L, col[c], col[c], ultima)
        so = lambda c: "Soste!$%s$2:$%s$%d" % (c, c, max(us, 2))
        wr.append([nome,
                   '=COUNTIF(%s,A%d)' % (fl, n),
                   '=IF(COUNTIFS(%s,A%d,%s,">0")=0,"",_xlfn.MINIFS(%s,%s,A%d))' % (fl, n, rng("Km totali"), rng("Km totali"), fl, n),
                   '=IF(COUNTIFS(%s,A%d,%s,">0")=0,"",_xlfn.MAXIFS(%s,%s,A%d))' % (fl, n, rng("Km totali"), rng("Km totali"), fl, n),
                   '=IFERROR(ROUND(AVERAGEIFS(%s,%s,A%d),2),"")' % (rng("Consumo %/km"), fl, n),
                   '=IFERROR(ROUND(AVERAGEIFS(%s,%s,A%d,%s,100,%s,100),1),"")' % (rng("Autonomia km"), fl, n, rng("Slot A carica %"), rng("Slot B carica %")),
                   '=COUNTIFS(%s,A%d,%s,"<=1")' % (fl, n, rng("Scarto fra gli slot (formula)")),
                   '=COUNTIFS(%s,A%d,%s,">=0")' % (fl, n, rng("Scarto fra gli slot (formula)")),
                   '=SUMIFS(%s,%s,A%d)' % (rng("Pacco sparito (formula)"), fl, n),
                   '=COUNTIFS(%s,A%d,%s,">=0")' % (so("A"), n, so("L")),
                   '=COUNTIFS(%s,A%d,%s,"sì")' % (so("A"), n, so("N")),
                   '=IFERROR(ROUND(AVERAGEIFS(%s,%s,A%d,%s,"sì"),1),"")' % (so("L"), so("A"), n, so("N")),
                   '=COUNTIFS(%s,A%d,%s,"<=1")' % (so("A"), n, so("L"))])
    fine = wr.max_row
    wr.append(["Totale"] + ["=SUM(%s2:%s%d)" % (c, c, fine) if c in "BGHIJKM" else "" for c in "BCDEFGHIJKLM"])
    for c in wr[wr.max_row]:
        c.font = Font(name="Lato", bold=True, color=NAVY)
    wr.append([])
    wr.append(["Legame fra durata della sosta e carica persa", "=IFERROR(ROUND(CORREL(Soste!I2:I%d,Soste!L2:L%d),2),\"\")" % (us, us),
               "1 vuol dire che più la sosta è lunga più carica si perde, come in una batteria che si scarica da sola; vicino a 0 vuol dire che la perdita non dipende dalla durata."])
    wr.append(["Calo naturale usato per confronto", CALO_NATURALE_GIORNO, "punti al giorno, misurati a riposo nella finestra 2"])

    # ------------------------------------------------------------------ Grafici
    wg = wb.create_sheet("Grafici", 1)
    sc = ScatterChart()
    # i titoli degli assi non si mettono: un lettore li ha resi sull'asse sbagliato, quindi la
    # lettura degli assi sta nel titolo del grafico
    sc.title = "Punti di carica persi da fermo (in verticale) e ore di sosta (in orizzontale)"
    sc.style = 13
    s1 = Series(Reference(wsos, min_col=12, min_row=2, max_row=us), Reference(wsos, min_col=9, min_row=2, max_row=us), title="Soste")
    s1.marker.symbol = "circle"
    s1.graphicalProperties.line.noFill = True
    s2 = Series(Reference(wsos, min_col=13, min_row=2, max_row=us), Reference(wsos, min_col=9, min_row=2, max_row=us), title="Calo naturale atteso")
    s2.marker.symbol = "dash"
    s2.graphicalProperties.line.noFill = True
    sc.series += [s1, s2]
    sc.width, sc.height = 16, 12
    wg.add_chart(sc, "A1")
    for titolo, colonna, ancora in (("Pacchi spariti per finestra", 9, "A26"), ("Soste con perdita di 5 punti o più", 11, "A45")):
        bc = BarChart()
        bc.title = titolo
        bc.add_data(Reference(wr, min_col=colonna, min_row=1, max_row=fine), titles_from_data=True)
        bc.set_categories(Reference(wr, min_col=1, min_row=2, max_row=fine))
        bc.legend = None
        bc.width, bc.height = 16, 9
        wg.add_chart(bc, ancora)

    # ------------------------------------------------------------------ Finestra 1, come il foglio originale
    # Dal 2026-12-04: il foglio di tracciamento del 2025 (caso/fonti/_traccia_batterie.xlsx) aveva un
    # foglio di statistiche e tre grafici che la prima versione di questo file non portava. Qui si
    # riproducono con le stesse formule dell'originale, adattate ai riferimenti di cella, e il
    # risultato si confronta con i valori dell'originale in caso/data/finestra1-statistiche.md.
    w1, u1 = finestra1(wb)
    ws1 = statistiche_finestra1(wb, u1)

    # ------------------------------------------------------------------ Tutti i periodi e lo storico
    fs, us_ = foglio_uniforme(wb, "Storico", letture)
    ws1.append([])
    ws1.append(["Gli stessi conti degli altri periodi, in punti, calcolati sul foglio Storico"])
    ws1[ws1.max_row][0].font = Font(name="Roboto Slab", bold=True, size=12, color=NAVY)
    statistiche_uniformi(ws1, "Storico", us_, NOMI_FINESTRE["1"], us)
    serie = dict(PACCHI)
    for k in ("2", "L", "3", "4", "5"):
        righe = [r for r in letture if r["finestra"] == k]
        nome = "Periodo nov25-mar26" if k == "L" else "Periodo %s" % k
        ta, tb = (("Slot A %", "Slot B %") if k not in SLOT else
                  ("Slot A %% %s" % serie[SLOT[k][0]].split(" ")[0], "Slot B %% %s" % serie[SLOT[k][1]].split(" ")[0]))
        _, u = foglio_uniforme(wb, nome, righe, ta, tb)
        foglio_statistiche(wb, "Statistiche " + nome[0].lower() + nome[1:], nome, u, NOMI_FINESTRE[k], us,
                           "Statistiche del periodo %s, con gli stessi conti del periodo 1" % NOMI_FINESTRE[k])
    foglio_statistiche(wb, "Statistiche storico", "Storico", us_, "*", us,
                       "Statistiche di tutto lo storico, luglio 2025 - %s" % letture[-1]["quando"].strftime("%d/%m/%Y"))
    giorni_e_prove(wb, letture, us)

    # grafici del foglio originale, estesi dove i dati lo permettono a tutti i periodi
    col_l = {nome: i + 1 for i, nome in enumerate(cols)}
    sc2 = ScatterChart()
    sc2.title = "Carica di ciascun pacco nel tempo, tutti i periodi (per cento)"
    sc2.style = 13
    for s, e in PACCHI:
        c = col_l["%s carica %%" % e]
        se = Series(Reference(wl, min_col=c, min_row=2, max_row=ultima), Reference(wl, min_col=2, min_row=2, max_row=ultima), title=e)
        se.marker.symbol = "circle"
        se.marker.size = 3
        se.graphicalProperties.line.noFill = True
        sc2.series.append(se)
    sc2.x_axis.numFmt = NumFmt(formatCode="mm/yyyy", sourceLinked=False)
    sc2.width, sc2.height = 24, 11
    wg.add_chart(sc2, "K1")
    sc3 = ScatterChart()
    sc3.title = "Scarto fra i due slot nel tempo, tutti i periodi (punti)"
    sc3.style = 13
    se = Series(Reference(wl, min_col=col_l["Scarto fra gli slot (formula)"], min_row=2, max_row=ultima),
                Reference(wl, min_col=2, min_row=2, max_row=ultima), title="Scarto")
    se.marker.symbol = "circle"
    se.marker.size = 3
    se.graphicalProperties.line.noFill = True
    sc3.series.append(se)
    sc3.x_axis.numFmt = NumFmt(formatCode="mm/yyyy", sourceLinked=False)
    sc3.legend = None
    sc3.width, sc3.height = 24, 11
    wg.add_chart(sc3, "K24")
    bc = BarChart()
    bc.title = "Periodo 1: consumo per tragitto, ...168 contro ...439 (frazione di carica)"
    bc.add_data(Reference(w1, min_col=10, max_col=11, min_row=1, max_row=u1), titles_from_data=True)
    bc.width, bc.height = 24, 11
    wg.add_chart(bc, "K47")
    lc = ScatterChart()
    lc.title = "Periodo 1: differenza A - B nel tempo (frazione di carica)"
    lc.style = 13
    se = Series(Reference(w1, min_col=9, min_row=2, max_row=u1), Reference(w1, min_col=1, min_row=2, max_row=u1), title="A - B")
    se.marker.symbol = "circle"
    se.marker.size = 4
    lc.series.append(se)
    lc.x_axis.numFmt = NumFmt(formatCode="dd/mm", sourceLinked=False)
    lc.legend = None
    lc.width, lc.height = 24, 11
    wg.add_chart(lc, "K70")

    # ------------------------------------------------------------------ Leggimi
    wi = wb.create_sheet("Leggimi", 0)
    testo = [
        "Dati completi delle letture dello scooter, luglio 2025 - %s" % letture[-1]["quando"].strftime("%d/%m/%Y"),
        "",
        "Riepilogo: una riga per periodo di raccolta. Tutti i numeri sono formule che leggono i fogli Letture e Soste.",
        "Grafici: carica persa da fermo contro durata della sosta, pacchi spariti e soste con forti perdite per periodo.",
        "Letture: ogni lettura dell'app. Ogni pacco ha le sue colonne con il numero di serie, perché la lettera dello slot",
        "   ha cambiato pacco fra un periodo e l'altro (periodi 1-2: A = ...168, B = ...439; periodo 3: A = ...439, B = ...168;",
        "   periodi 4-5: A = ...135 del centro assistenza, B = ...168).",
        "   Pacco sparito = 1 quando l'app mostra uno slot a 0 per cento e 0 gradi mentre l'altro è carico.",
        "Soste: due letture consecutive con il contachilometri fermo e almeno %d ore di distanza, in cui entrambi i pacchi" % SOSTA_MIN_ORE,
        "   sono leggibili e nessuno è stato ricaricato. Il calo naturale atteso è %s punti al giorno." % str(CALO_NATURALE_GIORNO).replace(".", ","),
        "",
        "Periodo 1: il registro scritto a mano nell'estate 2025, con le colonne e le formule del foglio originale",
        "   (consumo per tragitto di ciascun pacco, scenari #S1-#S4, percorso, tempo, velocità).",
        "Statistiche periodo 1: gli stessi conti del foglio Simple statistics originale, con accanto il valore dell'originale.",
        "Grafici: anche carica di ciascun pacco e scarto fra gli slot nel tempo, e i due grafici del periodo 1 del foglio originale.",
        "",
        "Periodo 2, 3, 4, 5 e nov25-mar26: per ogni periodo un foglio dati con le stesse colonne (differenza A-B, km, consumo di ogni",
        "   tragitto, scenari #S1-#S4) e accanto due grafici; e un foglio Statistiche con gli stessi conti del periodo 1, in punti.",
        "Storico e Statistiche storico: gli stessi fogli per tutte le letture insieme, da luglio 2025 alla consegna.",
        "Giorni: la differenza media fra gli slot giorno per giorno, che serve alla prova 4.",
        "Prove statistiche: sei prove con formule di Excel (BINOM.DIST, HYPGEOM.DIST, CORREL): per ciascuna la probabilità che",
        "   quello che si vede sia un caso, e in chiaro come si legge e che cosa presume.",
        "",
        "Il file è generato dai dati del fascicolo e si rifà a ogni nuovo lotto di schermate: le modifiche fatte a mano qui",
        "si perdono alla rigenerazione successiva. Per prove proprie conviene farne una copia.",
        "Nel periodo 1 il contachilometri non era registrato, quindi le soste partono dal periodo 2.",
    ]
    for t in testo:
        wi.append([t])
    wi["A1"].font = Font(name="Roboto Slab", bold=True, size=14, color=NAVY)
    wi.column_dimensions["A"].width = 120
    for ws in (wl, wsos, wr):
        for r in ws.iter_rows(min_row=2):
            for c in r:
                if c.font.name != "Lato":
                    c.font = Font(name="Lato", color=INK, bold=c.font.bold)
    wb.active = 0
    # I luoghi delle note restano reali, per scelta del proprietario del 2026-12-04: al centro
    # assistenza servono partenza e arrivo veri, perché sono quelli che danno senso ai chilometri.
    wb.save(OUT)
    # openpyxl scrive le formule senza i risultati: Excel le ricalcola all'apertura, ma l'anteprima
    # di un allegato di posta mostrerebbe celle vuote. Se GridCraft c'e', calcola e riscrive il file
    # con i risultati dentro; altrimenti il file resta valido e si calcola all'apertura.
    gc = pathlib.Path(r"C:/Program Files/GridCraft/gridcraft-cli.exe")
    if gc.exists():
        import subprocess
        tmp = OUT.with_name(OUT.stem + ".calcolo.xlsx")
        subprocess.run([str(gc), "run", "--in", str(OUT), "--cmd", "formulas.calculateNow={}", "--out", str(tmp), "--quiet"],
                       check=True, capture_output=True)
        tmp.replace(OUT)
        print("risultati delle formule calcolati con GridCraft")
    else:
        print("GridCraft assente: le formule si calcolano all'apertura del file")
    print("scritto %s: %d letture, %d soste, %d periodi" % (OUT.name, len(letture), us - 1, len(NOMI_FINESTRE)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
