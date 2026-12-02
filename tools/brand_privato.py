#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Il brand privato del proprietario applicato ai documenti stampabili del progetto.

Dal 2026-12-02 i documenti di questo progetto seguono il design system privato
`privato-tecnico-sobrio`, riallineato quel giorno alla palette e ai caratteri del CV:
titoli in Roboto Slab blu navy, testo in Lato blu scuro, accenti SoftBlue, filetti azzurri.
La fonte dei valori è `.claude/templates/craft-apps/stili/privato-tecnico-sobrio.css`;
qui stanno soltanto le regole che li portano sulla struttura dei fogli di stile del progetto,
aggiunte in coda così che prevalgano senza riscrivere l'impaginazione.

I colori semantici restano: il rosso di un'anomalia o di un avviso non è un colore di marca.
"""

BASE = """
/* brand privato: privato-tecnico-sobrio, palette del CV, dal 2026-12-02 */
:root { --ink:#172B45; --mute:#3D5A8C; --rule:#D9E2EE; --accent:#2E4A7D; }
body { font-family:"Lato","Segoe UI",Arial,sans-serif; }
h1, h2, h3 { font-family:"Roboto Slab",Georgia,serif; color:#091F3A; font-weight:700; }
h2 { border-bottom-color:#8AA7CC; }
h3 { color:#2E4A7D; }
table, figcaption { font-family:"Lato","Segoe UI",Arial,sans-serif; }
th { background:#F2F4F7; color:#091F3A; }
tbody tr:nth-child(even) td { background:#F7F9FC; }
.toc { background:#F2F4F7; }
code { background:#F2F4F7; }
.footnotes { color:#3D5A8C; }
"""

GRAFICI = """
/* brand privato sui grafici: caratteri e serie principale */
.viz figcaption, .viz table, .ax, .val, .lbl { font-family:"Lato","Segoe UI",Arial,sans-serif; }
.lbl.s1, .lbl.pos { fill:#2E4A7D; }
.ln.s1 { stroke:#2E4A7D; }
.pt.s1 { fill:#2E4A7D; }
.bar.pos, .bar.seq { fill:#2E4A7D; }
"""
