# Lezioni per il template

> Le lezioni nate in questo progetto che valgono oltre il progetto, cioè che passano le due domande della sezione 16 di `.claude/PROJECT-SYSTEM.md`: restano vere tolti i nomi propri, e non sono già nella testa di chi lavora bene. Una voce per lezione, creata con `python .claude/templates/tools/lezioni-template.py nuova` nel giro di lavoro in cui la lezione nasce. Lo stato non si scrive qui: una lezione è recepita quando il template la elenca in `.claude/templates/lezioni-recepite.json`, che arriva con l'allineamento.

Adottato il: 2026-12-04

## L-001 - 2026-12-04 - Immagini a impaginazione fissa: si legge una zona di pixel, non l'immagine

Quando un corpus è fatto di schermate della stessa app sullo stesso telefono, cioè con risoluzione e impaginazione identiche, il dato cercato sta sempre nella stessa zona di pixel. Conviene allora ritagliare in locale quella zona su coordinate fisse e passare al riconoscimento, o all'occhio del modello, soltanto il ritaglio, invece dell'immagine intera: il costo in token di lettura scende di un ordine di grandezza e la lettura migliora, perché il riconoscitore su riquadro fisso non perde le cifre isolate che il rilevatore di testo su pagina intera scarta (misurato in un progetto istanziato su schermate 1440x3120). I ritagli dubbi si raccolgono in un foglio unico da guardare, mentre le immagini intere si aprono solo per eccezione. Va nel settore Economia del contesto del catalogo e nella regola token-economy, sezione Deterministico prima del linguistico: la geometria fissa è lavoro deterministico, e al modello resta soltanto il giudizio sui casi dubbi.
