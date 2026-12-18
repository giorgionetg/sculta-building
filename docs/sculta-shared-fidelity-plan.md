# Building Sculta → Shared Building · Piano di fedeltà

## Riferimento

La scena è salvata in [palazzo-confronto-sculta-shared.blend](../palazzo-confronto-sculta-shared.blend).
Il modello condiviso deriva da [building-sculta-comparison.json](examples/building-sculta-comparison.json).
Il riferimento è Building Sculta, generato dal preset con seed 42. La
ricostruzione è Shared Building · confronto Sculta.

La ricostruzione è una prima approssimazione. Restano differenze visibili nel
basamento, nelle modanature, nelle cornici e nei dettagli delle aperture. Questo
documento propone il lavoro successivo. Il generatore resta invariato.

## Che cosa produce il riferimento

La ricetta legacy è pipe/building-block.sculta. Il preset applica variation(seed)
e le dimensioni in place_single di sculta_building/__init__.py. I parametri
salvati nell’oggetto hanno precedenza sui valori di default del file.

- Dimensioni nominali 13,5 × 10,2 m, scala verticale 1.
- Quote legacy: basamento 0–1,65 m, piano rialzato 1,65–6,55 m, primo piano
  6,55–11,20 m, secondo 11,20–15,25 m, ultimo 15,25–18,90 m.
- Il preset salvato usa base_type=0, stone_base=1,
  first_floor_pediment_type=1, first_floor_balcony_type=0,
  top_floor_arches=2, entrance_arch=0 e cornice_dentils=0.
- stone_base_mesh ritaglia la superficie esterna fino a z2=6,55 e la colora
  con stone_color. Con base_type=0 le fughe orizzontali di joints sono
  disabilitate. Il basamento visibile è prevalentemente liscio e chiaro.
  rustication_levels governa anche i blocchi d’angolo, che sul fronte senza
  ritorno non vengono emessi.
- band_profiles, cornice_profiles e lod_cornice posizionano fasce a z2, z3,
  z4 e z5. La modanatura presso z4=15,25 m va distinta dal bordo a z5.
- moldings definisce misure diverse per ogni ordine di finestre. Pediments,
  pilasters, portal e gli eventuali balconi aggiungono geometria.
  top_floor_small_balcony resta al default 1 se il preset non lo sovrascrive.
  Le persiane con angolo -1 sono disabilitate.
- L’edificio legacy con attached_volume=1 contiene un volume di fondo.
  Verificare anche la chiusura del tetto e il materiale delle superfici laterali.

## Differenze della ricostruzione

| Elemento | Situazione attuale | Intervento da valutare |
| --- | --- | --- |
| Basamento | Il JSON unisce 6,55 m in un piano e usa plinth da 1,65 m e rustication sul fronte. I pannelli hanno fughe e rilievi e resta parete color intonaco. | Finitura liscia color pietra fino a 6,55 m, ritagliata sulle aperture. Rendere esplicita l’assenza di fughe. Separare basamento e piano rialzato nel modello se necessario. |
| Bugnato | rust_zone crea blocchi estrusi con giunti alternati. bossed_zone aggiunge una seconda fascia. plinth_panels crea corsi e pannelli. Nessuno coincide automaticamente con la pelle liscia legacy. | Conservare i profili esistenti. Aggiungere una finitura liscia continua e verificare separatamente bugnato a fasce, a giunti sfalsati e a bugne. |
| Cornici interpiano | Per sezioni esplicite senza transition il ponte può emettere cornice a ogni sommità. Le composizioni automatiche possono emettere bande legate al davanzale. Transition offre singola, doppia o nessuna a base o sommità. | Rappresentare una cornice di confine con quota relativa, più profili e sporgenza. Confrontare z2, z3, z4, z5 ed evitare doppioni tra due piani. |
| Cornice superiore | classic_cornice e original_cornice includono dentelli. Disabilitare i modiglioni non elimina i dentelli di original_cornice. | Profilo a più fasce senza dentelli, con dentelli e con modiglioni controllabili separatamente. |
| Aperture | Le quote e le dimensioni del JSON sono approssimate. L’architrave, il davanzale e la cornice usano profili diversi. | Usare le quote zc0…zc4 e le misure di openings, distinguendo il basamento. Verificare il piccolo balcone centrale superiore. |
| Colori | Il generatore accetta wall_color e trim_color a livello di contratto facciata. Il traduttore building non li inoltra oggi dalle facciate. | Inoltrare e validare i colori, oltre alla finitura per quota. Confrontare con illuminazione e gestione colore uguali. |
| Angoli | Le fasce sono raccordate mediante i parametri dei vicini. I conci hanno logiche proprie. | Verificare mitre, continuità dei materiali e interruzioni su angoli retti e obliqui. |

## Dove intervenire

**Solo Blender, con i controlli attuali** permette di sperimentare altezze,
posizioni delle aperture, colori di alcune superfici di rilievo, griglie,
transition, rustication, plinth e dettagli per sezione tramite il JSON
dell’editor. Una modifica manuale a mesh o materiali serve per una prova
visiva e può essere sostituita alla rigenerazione.

**Solo Sculta** può produrre profili e geometrie nuovi aggiungendo funzioni a
facade-agnostic.sculta o facade-stonework.sculta. Senza collegare i parametri
nel ponte Python e nel modello non saranno selezionabili stabilmente
dall’editor.

**Per una soluzione parametrica completa** servono il modello e il ponte
parametric_model.py / facade.py, e nuove funzioni Sculta dove i profili
esistenti non bastano. La ricetta legacy rimane invariata come riferimento.
Il pannello Blender può esporre i nuovi parametri dopo la loro definizione
e validazione.

## Sequenza proposta

1. **Misura di riferimento.** Registrare quote, sezioni delle modanature,
   sporgenze e colori dalla ricetta legacy con i parametri effettivi. Produrre
   viste frontale e obliqua a camera e scala uguali. Confrontare basamento,
   cornice interpiano, cornice sommitale e finestre.
2. **Prova con ciò che esiste.** Su una copia del modello togliere il bugnato
   a blocchi non presente nel riferimento. Provare transition e profili
   esistenti sulle quote di confine, disattivando le bande duplicate.
   Verificare se il ponte consente il risultato senza nuove primitive.
3. **Finiture per quota.** Definire un campo opzionale per finitura liscia o
   a corsi, colore, proiezione e intervallo verticale. Generare la pelle
   ritagliata sulle stesse aperture della parete. Riusare wall_part dove
   possibile. Validare intervalli e colori prima della compilazione.
4. **Cornici modulari.** Definire una cornice sul confine fra due piani con
   elenco di profili (quota, altezza, sporgenza). Riutilizzare strip per
   il raccordo agli angoli. Rendere indipendenti dentelli e modiglioni.
   Preservare il comportamento dei modelli senza il nuovo campo.
5. **Editor.** Esporre finitura, colore e cornice sul piano selezionato.
   Consentire anteprima e rigenerazione dell’intero edificio. Mantenere
   bozza e geometria precedenti quando la validazione fallisce.
6. **Accettazione.** Testare prima il contratto e poi compilare con Sculta.
   Misurare quote e sezioni delle mesh, controllare aperture e giunti su
   quattro angoli. Confrontare immagini frontali e oblique a pari camera.
   Cambiare un’altezza condivisa, rigenerare, salvare e riaprire. Verificare
   assenza di doppie superfici, compenetrazioni e regressioni dei task 001–006.

## Decisioni da confermare con il confronto

- Se il basamento liscio legacy basta come finitura della parete o richiede
  una pelle distinta con spessore proprio.
- Se le fasce legacy sono riproducibili con transition oppure richiedono
  profili composti. Confrontare anche le sezioni geometriche.
- Se il balcone centrale superiore va riprodotto con balcony esistente o
  richiede larghezza, quota e parapetto indipendenti.
- Se suddividere 1,65 + 4,90 m in due livelli strutturali oppure usare
  intervalli di finitura nello stesso piano. La scelta influenza indici,
  griglie e successivi aggiornamenti.
