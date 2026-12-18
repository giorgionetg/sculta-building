# 009 — Finiture per quota e cornici modulari

## Stato
Completato · [Esito e prove](../reviews/009/esito.md) · Limiti residui documentati.

## Prima di iniziare
Leggi il [piano di fedeltà](../sculta-shared-fidelity-plan.md). Verifica branch e stato Git. Lavora su feature/agnostic-face preservando le modifiche esistenti. Non sovrascrivere la scena originale, il JSON di riferimento o il generatore legacy. Usa docs/reviews/009/ per i nuovi risultati. Non installare add-on nella sessione di lavoro.

## Obiettivo
Colmare le lacune dimostrate dal 008 nelle finiture e nelle cornici. Se una funzione esiste già, riutilizzala e aggiungi la relativa prova. Registra eventuali altri dettagli mancanti separatamente.

## File e procedura
1. Leggi confronto.md, [modello parametrico](../proposals/parametric-model.md), pipe/FACADE-BLENDER-CONTRACT.md e i test 005–006. Limita gli interventi a documentazione del contratto, sculta_building/parametric_model.py, facade.py, moduli Sculta condivisi necessari e test mirati. Verifica il percorso effettivamente caricato. Escludi editor, ricetta originale e distribuzione.
2. Prima scrivi un test che riproduca il limite. Per le finiture definisci opzioni facoltative per sezione e piano con quota locale, estensione, colore, proiezione e profilo. Distingui pietra liscia senza fughe, corsi orizzontali, giunti sfalsati e bugne. Riusa la parete o i suoi ritagli. Conserva porte, archi e finestre liberi anche se attraversano il confine di finitura.
3. Verifica la finitura prima delle cornici. Se transition non basta, assegna a un solo piano la cornice sul confine condiviso. Descrivi i profili per quota relativa, altezza e sporgenza. Distingui fasce intermedie e coronamento, dentelli e modiglioni. Controlla i raccordi obliqui.
4. Valida intervalli, sovrapposizioni incompatibili, colori RGB finiti in [0,1] e dimensioni prima di facade.generate. Un errore sull’ultima facciata deve identificare piano e sezione, lasciare il modello invariato e produrre zero chiamate al generatore.

## Accettazione e arresto
- [x] Ricette invariate per i modelli privi delle nuove opzioni. Ripeti i casi 005–006 e verifica entrambe le varianti del 008 con compilazione e viste a pari camera.
- [x] Misura superfici, fori, sporgenze e raccordi sui quattro angoli. Aumenta di 0,40 m un piano intermedio e controlla che solo gli elementi dipendenti seguano le nuove quote senza duplicati.
- [x] Registra in esito.md le differenze residue e i campi stabili per 010. Se serve rompere la compatibilità o cambiare il numero di livelli, documenta il caso e fermati prima della migrazione.

## Consegna
Esegui python3 -B -m unittest discover -s tests -v con SCULTA_CLI configurata. Registra versione, esiti e test saltati.

Aggiorna questa scheda con prove, percorsi e limiti. Spunta solo i controlli eseguiti. Distingui ricette, compilazione, mesh e verifica visiva. Se manca uno strumento completa i controlli indipendenti e segnala quelli bloccati. Fermati al termine di questa scheda.

## Risultati

- [Rapporto](../reviews/009/esito.md), [pietra liscia](../reviews/009/pietra-liscia.json), [bugnato](../reviews/009/bugnato.json) e viste nel medesimo archivio.
- 60 test superati, nessuno saltato, con SCULTA_CLI. 207 compilazioni strict riuscite fra varianti, modifica di quota e perimetro obliquo.
- [Misure](../reviews/009/misure-mesh.json), [superfici](../reviews/009/superfici-e-vetri.json), [quote e angoli](../reviews/009/quote-e-angoli.json). Le otto facce coincidenti dei muri restano dal modello precedente. I dettagli residui e i limiti dei campioni sono nel rapporto.
- Nessuna modifica all’editor, alla ricetta legacy o alla distribuzione per il 009. Arresto prima del 010.
