# Sculta Building · feature/agnostic-face

## Scopo

Il branch sviluppa il modello parametrico condiviso per edifici con facciate
collegate. Un solo elenco di piani determina le quote di tutte le facciate.
Sezioni e griglie possono variare lungo una facciata, mantenendo identificativi
persistenti. Il tetto calpestabile segue la sommità dell’edificio.

Il modello versione 1 contiene perimetro, lati, facciate, piani, angoli e
opzionalmente griglie e terrazza. `parametric_model.translate` valida l’intero
edificio e restituisce contratti per `facade.generate`. Il ponte Blender
compila le ricette tramite Sculta e importa i GLB. Le mesh sono rigenerabili dal
modello.

## Stato del branch

| Task | Risultato | Verifica manuale |
| --- | --- | --- |
| [001](tasks/001-shared-building-model.md) | Modello JSON condiviso e identificativi | Disponibile nel pannello |
| [002](tasks/002-two-sections-on-one-edge.md) | Due sezioni sulla stessa facciata | Disponibile nel pannello |
| [003](tasks/003-neighbor-top-elevation.md) | Quote dei vicini e angoli corretti | Disponibile nel pannello |
| [004](tasks/004-blender-building-editor-sync.md) | Editor dell’intero edificio e checklist | Revisione visiva e riapertura da completare |
| [005](tasks/005-shared-section-grids.md) | Griglie condivise per sezione | Disponibile nel pannello |
| [006](tasks/006-whole-building-validation.md) | Validazione completa prima della generazione | Errore e conservazione verificabili nel pannello |

I task 001–003, 005 e 006 hanno completato i controlli previsti nei rispettivi
ambiti. Il 004 rimane aperto fino alla revisione manuale. Le caselle nella
sidebar sono annotazioni dell’operatore e si azzerano dopo una rigenerazione.

## Installazione e avvio

1. Installare `dist/sculta-building-addon.zip` da Preferences → Add-ons in
   Blender. Il pacchetto contiene il modulo `sculta_building`.
2. Servono Node.js e Sculta CLI 0.4.7. Preparare la CLI con
   `npx -y sculta-3d@0.4.7 version` oppure configurare i percorsi nelle
   preferenze dell’add-on.
3. Nella 3D View premere N e aprire Sculta. In Object Mode scegliere
   **Create shared building example** e **Validate and regenerate building**.
4. Selezionare l’edificio o un suo componente per mostrare i controlli condivisi.
   Per modificare un valore selezionare l’indice, premere **Load selected values**,
   modificare il campo e premere il relativo pulsante di aggiornamento.
5. **Validate model only** controlla il modello. **Validate and regenerate
   building** valida e sostituisce le componenti generate dopo la compilazione.
   **Discard draft changes** ripristina il modello dell’ultima generazione riuscita.

La bozza è un Text datablock del file .blend. **Open model in Text Editor**
permette di modificare sezioni, angoli e altri campi JSON. Tornare alla vista 3D
con Shift F5. Salvare il .blend per conservare modello, bozza e checklist.
Le modifiche dirette alle mesh generate possono essere perse alla rigenerazione.

## Verifica manuale 001–006

- **001** — Selezionare il secondo piano, caricare i valori, aumentare l’altezza
  di 0,4 m e impostarla. Rigenerare e controllare che tutti i fronti seguano le
  nuove quote. Nell’editor di testo verificare gli ID dei lati e dei piani.
- **002** — Selezionare il primo fronte nell’ispezione del modello risolto.
  Controllare le due sezioni della facciata da 20 m, divise a 8 m, e le aperture
  nella vista 3D.
- **003** — Dopo la variazione di altezza, orbitare attorno ai quattro angoli.
  L’ispezione mostra angoli e quota superiore dei vicini. Controllare giunti e
  cornici nella geometria.
- **004** — Controllare il tetto, il parapetto da 1,20 m e l’arretramento del
  piano di calpestio da 0,40 m. Aggiungere e rimuovere un piano superiore,
  rigenerare, salvare e riaprire il file, poi rigenerare ancora.
- **005** — Selezionare la griglia di indice 1, caricare i valori e impostare
  `4, 10`. Premere **Set grid positions** e rigenerare. L’ultimo asse passa
  da 17 a 18 m dalla partenza del fronte. Controllare ogni piano e verificare
  che la prima sezione e gli altri fronti siano invariati.
- **006** — Nel Text Editor impostare un’altezza negativa. Tornare alla vista 3D
  e validare. Tentare la rigenerazione e controllare che la geometria precedente
  rimanga. Usare **Discard draft changes** per ripristinare la bozza valida.

Spuntare le caselle della checklist dopo ogni verifica visiva. Per il 004 seguire
anche il [protocollo dedicato](tasks/004-blender-building-editor-sync.md).

## Verifiche tecniche

```sh
python3 scripts/build.py
python3 -B -m unittest discover -s tests -v
node --check sculta_building/compile_jobs.mjs
```

Per eseguire anche i test CLI configurare `SCULTA_CLI` con il percorso della
CLI compatibile. Senza CLI alcuni test possono essere saltati.

`tests/blender_building_editor_check.py` espone `check(editor)` da eseguire
in una sessione Blender con l’add-on abilitato. Usa una scena temporanea e
ripristina quella precedente. Controlla generazione, variazione della quota del
tetto, aggiunta/rimozione di un piano, griglia, conservazione su errore e
scrittura/lettura dei datablock da un file .blend di libreria.

La sessione Blender 5.3.1 collegata ha superato il test con l’add-on installato.
Il 18 dicembre 2026 lo ZIP è stato installato e abilitato nella sessione
collegata. I 22 file del pacchetto installato corrispondevano allo ZIP.
La versione dichiarata resta 0.6.9. È stata lasciata aperta una scena separata
`Sculta · Review 001–006` con l’esempio generato. Salvare il .blend per
conservarla. La scena precedente è ancora presente nel file in memoria.

Il salvataggio e la riapertura dell’intero file e la revisione visiva restano
da verificare manualmente.

## Sviluppo e limiti

- `sculta_building/building_editor.py` gestisce bozza, controlli, validazione e
  sostituzione delle geometrie generate.
- `sculta_building/building_example.json` contiene l’esempio della sidebar.
- `sculta_building/parametric_model.py` gestisce identità, quote, copertura,
  angoli e associazione delle griglie.
- `sculta_building/composition_grid.py` risolve le griglie.
- `sculta_building/facade.py` valida e produce le ricette.
- `scripts/build.py` crea lo ZIP installabile.

Le griglie condivise richiedono sezioni con gli stessi intervalli su tutti i
piani interessati. Il modello completo supporta perimetri convessi. L’import
OSM, la pubblicazione automatica e i LOD per qualsiasi perimetro restano
attività della [roadmap](architecture-roadmap.md). I LOD del generatore
precedente rimangono disponibili nel relativo flusso.

Il branch include i commit `09e4487` (modello e traduzione), `c0f5dac`
(tetto e quote agli angoli) e `49cfb32` (griglie condivise). L’editor
dell’intero edificio e le ultime correzioni di validazione sono presenti
nelle modifiche locali del working tree.
