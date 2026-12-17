# Facciate Sculta in Blender

La ricetta `sculta_building/facade-agnostic.sculta` è la fonte della
geometria, dei raccordi e delle finiture. Il modulo
`sculta_building/facade.py` traduce i parametri del contratto in chiamate
Sculta. L'add-on compila e importa i componenti nella scena.

Nel pannello Sculta scegliere **Generate facade from JSON** e selezionare
un file di esempio dalla cartella `pipe`. La facciata viene posizionata
al cursore 3D. Configurare Node.js e Sculta nelle preferenze dell'add-on
come per la generazione degli edifici.

Il compilatore Sculta 0.4.7 limita le espansioni delle macro per esecuzione.
L'add-on compila i componenti separatamente e li raccoglie sotto un unico
oggetto radice. Tutti i componenti sono già posizionati nelle coordinate
della ricetta.

Il contratto JSON è descritto in [FACADE-BLENDER-CONTRACT.md](FACADE-BLENDER-CONTRACT.md).
Gli esempi e lo schema restano in `pipe` per documentazione e test.
La ricetta originale dell'edificio rimane indipendente.

Per eseguire i test di compilazione dal repository

```sh
SCULTA_CLI=/path/to/sculta.mjs python3 tests/test_facade.py
```

## Dettagli storici opzionali

`classic_cornice` sulla facciata attiva una cornice a più livelli con
dentelli. Nei segmenti, `pilasters` elenca le posizioni dei pilastri e
`pilaster_width` ne imposta la larghezza. Nelle aperture, `shutters`
attiva le persiane aperte e `arch_stones` i conci radiali degli archi
semicircolari.

## Protocollo compositivo

La quota `z` e l'altezza della facciata rappresentano il riferimento
strutturale. Il modulo Sculta calcola numero e larghezza delle campate,
altezza delle aperture, davanzale, spazio superiore e quota della fascia.
Per una composizione automatica si usa `composition` nel segmento.
Anche `bays` da solo attiva le regole compositive. Le aperture esplicite
restano disponibili per casi particolari.

Nel profilo Roman Umbertine la fascia è a 1,25 m sopra la quota strutturale
quando l'altezza lo consente. Il davanzale predefinito è a 1,52 m.
Le dimensioni sono limitate in funzione dell'altezza disponibile.
`band_offset` e `sill` sono misurati da `z`. `headroom` è lo spazio tra
la sommità della finestra e la sommità del livello. `width_ratio` è il
rapporto tra larghezza della finestra e campata. `spacing` indica la
distanza indicativa tra assi. `band: false` omette la fascia.
La cornice superiore storica si attiva separatamente con `classic_cornice`.

Vedere [example-composition.json](example-composition.json).

## Piano terra e raccordo orizzontale

Il parametro globale `storeys` permette di indicare `base_z`,
`ground_height` e `upper_height`. In questo caso ogni facciata dichiara
`level` (0 per il piano terra). Sculta calcola le quote dei livelli.
Senza `storeys` rimangono disponibili `z` e `height` espliciti.

Il parametro `transition` su una facciata controlla il raccordo alla
base o alla sommità del livello. `kind` accetta `double`, `single` e
`none`. Il doppio raccordo usa due profili con sporgenze diverse.
`gap` regola la distanza verticale oltre la quota di raccordo e
`projection` la sporgenza massima. Il raccordo a sommità del piano
terra può così essere attivato indipendentemente dalla fascia del
registro delle finestre.

Vedere [example-storeys.json](example-storeys.json).

## Profilo aperture Roman Umbertine

Le dimensioni nominali del vano, senza cornice, sono definite in Sculta.

| Livello | Larghezza × altezza |
| --- | --- |
| Seminterrato | 1,13 × 0,99 m |
| Piano rialzato, livello 0 | 1,35 × 2,52 m |
| Primo piano, livello 1 | 1,42 × 2,55 m |
| Secondo piano, livello 2 | 1,21 × 2,05 m |
| Ultimo piano, livello 3 e successivi | 1,20 × 2,16 m |

La composizione Roman Umbertine usa il profilo quando è presente
`level`. `shape: round_arch` seleziona il vano ad arco. Il seminterrato
usa il profilo Roman Umbertine per questo stile e mantiene le griglie a filo.
`opening_profile: free` seleziona le proporzioni libere.

La ricetta limita le dimensioni quando la campata o l'altezza disponibili
sono insufficienti, riservando spazio sopra il vano. Le aperture esplicite
conservano le misure fornite.

Gli ingressi al livello 0 raggiungono la quota inferiore del seminterrato.
Le griglie vengono omesse nelle campate occupate dagli ingressi. Per una
quota strada pari a zero con seminterrato da 1,5 m, impostare `base_z: 1.5`.
Il raccordo superiore di un livello sopprime per default la fascia
compositiva del livello immediatamente successivo sullo stesso percorso.
Per richiederla esplicitamente si può impostare `band: true`.

## Assi verticali condivisi

Definire `axis_grids` con il numero di campate e riferire la griglia
nel segmento tramite `axis_grid`. I livelli con lo stesso segmento
ereditano la griglia. I segmenti automatici ripetuti condividono anche
implicitamente il conteggio dichiarato. Conteggi discordanti sono rifiutati. Un'apertura esplicita usa `axis`, indicizzato da
zero, al posto di `center`. Le aperture automatiche e le griglie del
seminterrato condividono gli stessi assi. Il vano del portone occupa
un asse e la griglia sottostante viene omessa. Conteggi incompatibili
generano un errore. Le facciate senza griglia conservano il formato libero.

Vedere [example-storeys.json](example-storeys.json).

## Terrazze arretrate e angoli

Per una terrazza su un fronte rettilineo affiancato ad altri edifici,
il fronte arretrato mantiene gli estremi in asse con il fronte inferiore.
Definire i punti in pianta e usare `side_returns: false` per omettere le
balaustre laterali contro gli edifici adiacenti. La larghezza della terrazza
è data da `start` ed `end` sul segmento.

Per i fronti d'angolo, i punti e gli angoli dei segmenti adiacenti arrivano
da Blender. Sculta usa la bisettrice per il bordo esterno del solaio e
della balaustra. `side_returns` permette di forzare i due ritorni laterali.
In assenza del parametro, i ritorni vengono creati agli estremi liberi.

## Rientro parametrico

Una facciata con `setback: {"from":"ground","setback_depth":3}` deriva
il proprio percorso dalla facciata `ground`, già dichiarata. Sculta
calcola l'offset verso l'interno, i raccordi a bisettrice e il solaio
della terrazza. `thickness`, `guard`, `parapet` e `side_returns`
controllano il solaio e le protezioni. I ritorni laterali sono disattivati
per default. La quota della facciata superiore determina la quota finita
della terrazza. La sommità del livello inferiore deve arrivare
all'intradosso del solaio.

Per i livelli successivi usare `align_to: "id-della-facciata-arretrata"`
per riutilizzare il percorso senza creare un altro solaio. Gli angoli
derivano dai punti o dagli angoli di adiacenza forniti da Blender.
