---
generated-from-commit: ca00df9
generated-from-branch: main
generated-date: 2026-10-14
covers-paths:
  - caso/media/**
  - tools/leggi-schermate.py
  - tools/aggiorna.py
  - caso/data/**
last-verified-commit: ca00df9
stato: in corso
---

# Lavoro in corso

> La fonte di verità su cosa è fatto resta `memory/index.md` e il work-log, non le spunte di questo file.

## Feature: lettura delle immagini nuove del S25 Ultra

Cosa fa: il proprietario manda immagini nuove; si mettono in `caso/media/_arrivo/`, si assorbono con `python tools/aggiorna.py ingest`, il lettore locale ne fa la bozza e il foglio dei ritagli dubbi, e le letture si trascrivono in `caso/data/` dopo averle verificate.

Stato al 2026-12-04: il lotto agosto-novembre 2026 è assorbito (988 file, 57 giorni, campagna «Agosto - Novembre 2026») e letto in bozza (213 sessioni, 56 campi dubbi in `caso/lavorazione/bozze/ago-nov-2026-*`). Fatti lo stesso giorno: campi dubbi verificati, trascrizione in `caso/data/finestra5-letture.jsonl`, statistica con `tools/statistica-finestra5.py`, documento `caso/consegna/AGGIORNAMENTO-2026-12.pdf` (ADR-010), riscritto per un lettore meccanico; quadro completo `caso/consegna/STORIA-COMPLETA.pdf`, riscritto per intero dopo la correzione del proprietario (23 pagine, ADR-012), e foglio `caso/consegna/DATI-COMPLETI.xlsx` da `tools/genera-excel.py` (ADR-011). Chiusi lo stesso giorno: finestra 5 in `FINESTRE` e nel catalogo, statistica, documenti e foglio rigenerati da `tools/aggiorna.py`. Lo stesso giorno il foglio ha avuto dati e statistiche per ogni periodo e per lo storico e le prove statistiche (ADR-013), e lo squilibrio è stato riletto come legato allo slot A. Resta: l'invio al centro assistenza, a cura del proprietario, o il nuovo invio se i documenti erano già partiti. Lo scooter dal 2026-11-25 è presso il centro assistenza: il lotto è completo fino alla consegna.

Definition of done: immagini nuove in `caso/media/` con catalogo aggiornato; letture trascritte in una finestra di `caso/data/` (se il periodo è nuovo, finestra aggiunta a `FINESTRE` in `tools/catalogo.py` e decisione su come parametrizzare `tools/genera-grafici.py`, che legge la finestra 4 per nome); documenti aggiornati con un addendum se riguardano materiale già consegnato; `python tools/aggiorna.py` con otto controlli verdi.

Domande aperte: nessuna per la finestra 5. Una finestra 6 chiederebbe un proprio generatore di statistica e grafici, come la 4 e la 5.

Limiti d'ambiente: `caso/media/` è fuori da git ed è l'unica copia degli originali.
