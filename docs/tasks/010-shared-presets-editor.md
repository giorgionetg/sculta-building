# 010 — Preset modificabili e controlli nell’editor condiviso

## Stato
Implementazione completata · [Verifiche](../reviews/010/verifica-editor.md) · Revisione interattiva aperta. Il 004 resta indipendente.

## Prima di iniziare
Leggi il [piano di fedeltà](../sculta-shared-fidelity-plan.md). Verifica branch e stato Git. Lavora su feature/agnostic-face preservando le modifiche esistenti. Non sovrascrivere la scena originale, il JSON di riferimento o il generatore legacy. Usa docs/reviews/010/ per i nuovi risultati. Non installare add-on nella sessione di lavoro.

## Obiettivo
Consentire di riprodurre e modificare le due varianti del 008 dall’editor Blender, mantenendo il modello condiviso come fonte dei dati.

## File e procedura
1. Leggi esito.md del 009, [004](004-blender-building-editor-sync.md), sculta_building/building_editor.py, facade_presets.py e tests/blender_building_editor_check.py. Estendi l’editor condiviso e i test. Tocca __init__.py solo se necessario per registrare i controlli. Documenta il flusso nel tutorial.
2. Crea preset modificabili per pietra liscia e bugnato colorato usando i parametri verificati. Applica la scelta alla facciata, al piano e alla sezione selezionati. Mostra l’ambito prima di applicare. Evita modifiche globali implicite. Non sovrascrivere ID, aperture, griglie, altezze o personalizzazioni estranee.
3. Esponi profilo, colore, intervallo, sporgenza, fughe e cornici secondo il contratto. Riusa la bozza, valida prima della rigenerazione e sostituisci la geometria solo dopo un esito positivo. Conserva bozza e ultimo risultato valido in caso di errore.
4. Prova in Blender isolato con l’add-on del ramo. Registra versione e percorso caricato. Su una copia applica il preset, modifica il colore soltanto sul primo piano, rigenera, cambia un’altezza condivisa, salva con altro nome, riapri e rigenera.

## Accettazione e arresto
- [ ] Confronta valori serializzati e viste con il 008 e il 009. Verifica persistenza delle modifiche, assenza di duplicati e invariabilità delle sezioni estranee al cambio colore.
- [x] Simula un intervallo invalido e un errore di compilazione. Verifica che il risultato precedente sia intatto e la bozza correggibile.
- [ ] Registra in verifica-editor.md test automatici, passaggi UI eseguiti e immagini. Se manca la prova interattiva, lasciala esplicitamente aperta. Non chiudere il 004 né avviare i LOD.

## Consegna
Esegui python3 -B -m unittest discover -s tests -v con SCULTA_CLI configurata. Registra versione, esiti e test saltati.

Aggiorna questa scheda con prove, percorsi e limiti. Spunta solo i controlli eseguiti. Distingui ricette, compilazione, mesh e verifica visiva. Se manca uno strumento completa i controlli indipendenti e segnala quelli bloccati. Fermati al termine di questa scheda.

## Risultati e limiti

- [Rapporto e immagini](../reviews/010/verifica-editor.md), [esito Blender](../reviews/010/blender-check.json), [modello salvato](../reviews/010/modello-modificato.json).
- Confrontati i valori e le viste delle due varianti con 008–009. La scansione rileva 8 facce wall/wall coincidenti già presenti nel 009. Il primo controllo resta aperto per l’assenza assoluta di duplicati.
- Eseguiti gli operatori in Blender 5.3.1 isolato con il pacchetto del ramo 0.6.9. Verificati colore circoscritto, altezza +0,40 m, salvataggio, riapertura e rigenerazione.
- La verifica interattiva della sidebar resta aperta. Nessuna installazione, modifica della scena originale o lavoro sui LOD. Il 004 resta aperto separatamente.
