# Snapshot di sincronizzazione

> Da leggere per primo a inizio sessione. Fotografa lo stato del progetto al commit di riferimento e mappa ogni scheda al suo stato di verifica. È la fonte di verità su cosa è fatto, non le spunte del diario.

## Stato

```
Branch attivo:        main
Commit di riferimento: 3c8a13e (riconciliato alla ripresa; le schede restano non ancorate)
Data snapshot:        2026-12-04
Albero autorevole:    unico
Ambienti:             nessuno, progetto locale
```

## Stato di verifica delle schede

| Scheda | last-verified | Stato |
|---|---|---|
| STACK.md | ca00df9 | superata: strumenti aggiunti dopo, fra cui brand_privato.py e i controlli del template; da riallineare con sync-context |
| design-and-security.md | ca00df9 | identica al primo commit, nessun percorso coperto cambiato |
| deployment.md | ca00df9 | superata: genera-pdf.py usa chrome-headless-shell dal 2026-12-02; da riallineare |
| dev-testing.md | ca00df9 | identica al primo commit, nessun percorso coperto cambiato |
| current-work.md | ca00df9 | aggiornata il 2026-12-04 al lotto agosto-novembre |
| roadmap.md | ca00df9 | identica al primo commit, nessun percorso coperto cambiato |

## Punto di ripresa

Struttura: pubblico in radice, materiale del caso in `caso/` (ADR-008).


Al 2026-12-04: lotto agosto-novembre 2026 assorbito e letto in bozza (213 sessioni, 56 campi dubbi), gate dei pacchetti in pari (ADR-009). Finestra 5 trascritta e analizzata, AGGIORNAMENTO-2026-12 generato e riscritto in linguaggio piano per il meccanico (ADR-010, ADR-011). Nuovi documenti da consegnare: `caso/consegna/STORIA-COMPLETA.{md,html,pdf}`, quadro completo di tutti i periodi in 17 sezioni e 23 pagine con richieste da 1 a 20 e prove statistiche a parole (ADR-012, ADR-013), e `caso/consegna/DATI-COMPLETI.xlsx`, generato da `tools/genera-excel.py`, con dati e statistiche per ogni periodo e per lo storico e sei prove statistiche (ADR-013); la copertura dei documenti derivati la controlla `tools/verifica-copertura.py`. Finestra 5 in `FINESTRE`, statistica, documenti e foglio agganciati ad `aggiorna.py`, schede STACK e deployment riallineate, ripiego di `genera-pdf.py` dichiarato. Prossimo passo: invio dei tre file al centro assistenza. Dopo: script di esportazione anonimizzata dei documenti e dei dati in una cartella pubblica (per esempio `docs/`), README di portfolio che mostri il lavoro fatto, e pagina con grafico interattivo su GitHub Pages servita da quella cartella (punti 22-24 di `_notes/RESUME_PROMPT.md`, ADR-007).
