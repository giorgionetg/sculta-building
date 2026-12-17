# Contratto Blender → generatore di facciate

## Scopo

Blender fornisce la geometria di riferimento e le scelte architettoniche.
Il generatore produce solidi di facciata, cornici, aperture, balconi e terrazze
in Sculta. Non occorre una pianta chiusa. Il contratto descrive l’input JSON del modulo
`sculta_building.facade`, utilizzato dall’add-on Blender.

Lo schema [facade-contract.schema.json](facade-contract.schema.json) usa JSON
Schema 2020-12. L’esempio completo è [example-facade.json](example-facade.json).

## Coordinate e angoli

- Sistema destrorso, Z verso l’alto, misure in metri. Convertire le unità della
  scena Blender prima dell’esportazione.
- Ogni percorso è orientato. L’interno della parete è a sinistra guardando
  nella direzione del percorso. Balconi e cornici sporgono verso destra.
- `z` è la quota assoluta della base. `height` è l’altezza del solido di
  facciata a quella quota. Percorsi diversi possono rappresentare piani diversi.
- Fornire `points` in XY oppure `start`, `bearing`, `lengths` e `corners`.
  `bearing` è misurato dall’asse X positivo in senso antiorario, in gradi.
- Ogni angolo è il minore angolo tra il segmento entrante invertito e quello
  uscente, in gradi. `turn` indica la svolta vista dall’alto, `left` o
  `right`. Per una svolta a sinistra la direzione aumenta di 180° meno
  l’angolo. Per una svolta a destra diminuisce della stessa quantità.
- A 90° il taglio in pianta segue la bisettrice a 45°. A 120° segue quella
  a 60°. A 180° il taglio è perpendicolare alla facciata. Il generatore
  calcola gli offset condivisi per muri e cornici.

## Campi

| Campo | Significato |
| --- | --- |
| `style` | `roman-umbertine` (predefinito) o `contemporary` |
| `wall_thickness` | Spessore verso l’interno, predefinito 0,45 m |
| `facades` | Percorsi indipendenti, ciascuno con quota e altezza |
| `id` | Identificatore univoco, necessario per le connessioni |
| `segments` | Oggetto indicizzato dal segmento, a partire da `"0"` |
| `bays` | Numero di finestre automatiche nel segmento |
| `openings` | Aperture esplicite, in alternativa a `bays` |
| `center` | Distanza del centro dall’inizio del segmento |
| `width`, `height`, `sill` | Larghezza, altezza e quota del davanzale rispetto alla base |
| `balcony` | Sporgenza opzionale dell’apertura in metri |
| `parapet` | Tipo di parapetto per apertura, terrazza o connessione |
| `terraces` | Terrazze perpendicolari a un singolo segmento, alla quota base |
| `connections` | Collegamenti tra percorsi inferiori e superiori |
| `neighbors` | Edifici adiacenti alle estremità della facciata |

Un segmento senza aperture rimane cieco. Per `terraces` indicare `segment`,
`start`, `end` e `depth`. Per una connessione indicare gli ID `lower`
e `upper`. `thickness` è lo spessore del solaio, predefinito 0,18 m.
`guard` abilita il parapetto ed è attivo per impostazione predefinita.

I valori di `parapet` sono `iron`, `stone_balustrade`,
`solid_masonry` e `none`. Il valore predefinito è `iron`.
La balaustra comprende basamento, pilastrini e copertina. Il parapetto
in muratura comprende un corpo pieno e una copertina.

Vedere [example-parapets.json](example-parapets.json) per balconi
con i tre tipi di parapetto.

## Esempio minimo

```json
{
  "style": "roman-umbertine",
  "facades": [
    {
      "id": "corner",
      "start": [0, 0],
      "bearing": 0,
      "lengths": [12, 8],
      "corners": [{"angle": 120, "turn": "left"}],
      "z": 0,
      "height": 3.6,
      "segments": {"0": {"bays": 4}, "1": {"bays": 2}}
    }
  ]
}
```

## Arretramenti e raccordi

Per una connessione, i due percorsi devono avere lo stesso numero di vertici,
in ordine corrispondente. Ogni coppia di segmenti genera una porzione di
solaio tra i due bordi. L’esempio completo mostra un arretramento ad angolo.
La quota `z` del percorso superiore è la superficie finita della terrazza.
La sommità del percorso inferiore deve essere al massimo
`upper.z - thickness`. Blender deve verificare che i bordi non si incrocino,
che le porzioni di solaio non si sovrappongano e che i vertici corrispondano
agli angoli desiderati. Il generatore non ricava automaticamente tale
corrispondenza da due percorsi arbitrari.

## Aperture e decorazioni

Ogni apertura accetta `shape` con valori `rectangular` (predefinito),
`round_arch` o `segmental_arch`. Per l’arco ribassato `rise` indica
la freccia dell’arco in metri. Il valore predefinito è un quarto della
larghezza. La forma modifica il foro nella parete e il vetro.

`kind: "door"` genera un portale con cornice più larga e superficie
in legno. `keystone: true` aggiunge una chiave di volta agli archi.
`decoration` seleziona `none`, `triangular_pediment` o
`curved_pediment`. `pediment_rise` controlla l’altezza del timpano.
Il timpano deve rientrare nell’altezza disponibile sopra l’apertura.

## Bugnato e fasce

- `corner_quoins` sul percorso genera conci angolari alternati. `long`
  e `short` definiscono le lunghezze sui due lati, `course_height` il
  corso, `joint` il giunto e `projection` lo sbalzo. Con `ends: false`
  si decorano soltanto gli angoli interni al percorso.
- `rustication` sul segmento è una lista di zone con `start`, `end`,
  `z`, `height`, `course_height`, `block_width`, `joint` e
  `projection`. I giunti verticali sono sfalsati a corsi alterni.
  `block_widths` permette una sequenza di larghezze in metri, per esempio
  `[1.4, 0.75]`. La sequenza si ripete lungo il corso e parte da un
  elemento successivo nei corsi alterni. In sua assenza si usa `block_width`.
- `vertical_bands` sul segmento è una lista di fasce con `start`,
  `end`, `z`, `height` e `projection`. `course_height` positivo
  suddivide la fascia in conci.

Le quote `z` delle zone sono relative alla base del percorso. Le decorazioni
si interrompono attorno alle aperture. I conci angolari hanno precedenza sulle
fasce verticali, che hanno precedenza sul bugnato diffuso.

Esempio [example-ornaments.json](example-ornaments.json). Le sottoricette
Sculta sono in `facade-openings.sculta` e `facade-ornaments.sculta`.

### Regola del piano terra

I tratti con bugnato al piano terra non possono avere balconi o terrazzini.
Il generatore segnala un errore per queste combinazioni. Il campo `level`
identifica il piano, con `0` per il piano terra. In assenza di `level`, i
percorsi alla quota minima dell’input sono considerati piano terra.
Il seminterrato usa finestre con inferriate a filo facciata.

### Colori del bugnato

`color` imposta un colore RGB uniforme per una zona, una fascia verticale
o i conci angolari. Ogni componente è compresa tra 0 e 1. I singoli blocchi
condividono la stessa tinta.

Per una tinta uniforme rispetto alla parete, usare `tone` sulla zona
rusticata o sui conci angolari. Il valore moltiplica i componenti RGB di `wall_color` e viene
limitato a 1 per componente. Ad esempio `tone: 0.85` scurisce il bugnato.
Non combinare `tone` con `color` nella stessa zona.
Per raccordare il colore ai bordi, assegnare lo stesso `tone` al bugnato
e ai conci angolari.
`wall_color` e `trim_color` impostano i colori RGB della parete e delle
cornici per l’intera generazione.

## Seminterrato

Il campo opzionale `basement` genera il muro sottostante. La base del
percorso `z` è la quota superiore del seminterrato. `height` misura
l’altezza verso il basso. `bays` indica il numero di finestre rettangolari
per segmento. `grilles` abilita le inferriate di sicurezza davanti ai vetri
ed è attivo per impostazione predefinita.

Il seminterrato rimane a filo facciata lungo tutto il percorso, inclusi
gli angoli. Non genera solai sporgenti o ringhiere. Lo schema rifiuta i
parametri di sporgenza e parapetto nel campo `basement`.

La finitura segue il piano terra. Dove è presente il bugnato, i corsi
proseguono sotto la quota del piano terra con le stesse proporzioni e tinte.
Anche i conci angolari proseguono verso il basso. Nelle zone prive di bugnato
si generano lastre di pietra regolari. Le finestre del seminterrato interrompono
entrambe le finiture.

Vedere [example-basement.json](example-basement.json).

## Edifici adiacenti di altezza diversa

Per una facciata al confine con un altro edificio, Blender può fornire
`neighbors.start` e/o `neighbors.end`. Ogni vicino contiene
`height` (quota assoluta della sommità), `angle` (angolo in pianta tra
la facciata e il ritorno verso l’interno) e `length` (lunghezza del muro
laterale da generare, misurata dal vertice).

Se il vicino è più basso, viene generato un ritorno cieco sul lato della
facciata, dalla quota maggiore tra la base della facciata e la sommità del
vicino fino alla sommità della facciata. Il taglio alla giunzione segue
la bisettrice. Se il vicino è alto quanto la facciata o di più, il ritorno
non viene generato. In assenza del campo il bordo rimane libero.

La lunghezza del ritorno deve essere fornita da Blender in base alla profondità
effettivamente esposta. Il generatore non deduce la sagoma del vicino.
Per edifici con più quote lungo il confine, fornire percorsi separati per
ciascuna porzione con altezza costante.

Il campo opzionale `finish` seleziona il trattamento del ritorno.

| Valore | Risultato |
| --- | --- |
| `raw` | Parete cieca grigia, senza cornici o fasce. È il valore predefinito. |
| `facade` | Parete con aperture, vetri, cornici e fascia superiore nello stile scelto. |

Con `facade`, `bays` controlla il numero di finestre sul tratto esposto.
Il valore automatico dipende dalla lunghezza. Se l’altezza esposta è inferiore
a 1,8 m il tratto rimane cieco. Per allineare le finestre ai piani, fornire
percorsi distinti con quote di base corrispondenti ai piani.

Esempio [example-neighbors.json](example-neighbors.json).

## Validazione e limiti

```sh
python3 pipe/validate-facade.py pipe/example-facade.json
SCULTA_CLI=/path/to/sculta.mjs python3 tests/test_facade.py
```

Il validatore richiede `jsonschema`. Nel pannello Sculta, **Generate facade
from JSON** importa la facciata al cursore 3D. La compilazione avviene per
componenti a causa del limite di espansione delle macro del compilatore.
La verifica delle intersezioni e dei solidi richiede anche il controllo
geometrico in Blender. I percorsi indipendenti non vengono raccordati
automaticamente.

## Altezze e composizione verticale

Blender può fornire `storeys.heights` come lista di interpiani in metri,
dal piano terra verso l’alto. `base_z` resta la quota del piano terra.
La lista è alternativa a `ground_height` e `upper_height`, ancora supportati.
Ogni percorso indica il proprio `level` a partire da zero.
Le quote strutturali sono calcolate in Sculta dalla somma degli interpiani.

Per attivare la composizione storica, impostare
`composition.vertical_layout: "historic"` con lo stile e il profilo di
apertura romano umbertino. Il comportamento predefinito resta `legacy`.
Sculta sceglie davanzale e altezza del vano in base al livello e allo spazio
disponibile. La fascia segue il davanzale, con un distacco dalla quota
strutturale. `sill`, `headroom` e `band_offset` consentono di regolare
rispettivamente davanzale, spazio sopra il vano e quota superiore della fascia,
tutti rispetto alla base del piano. Le quote sono limitate allo spazio disponibile.
`band_style` accetta `single`, `double` o `none`. `band: false`
disabilita la fascia. Le cornici di transizione restano configurabili con
`transition`, evitando fasce duplicate sul livello successivo.

Vedere [example-historic-levels.json](example-historic-levels.json).

Con `vertical_layout: "historic"` e `classic_cornice: true` in sommità,
Sculta riserva automaticamente spazio tra la finestra e il cornicione.
Il valore `headroom`, se presente, misura la distanza totale dal vano alla
sommità del piano e viene limitato a un minimo di 0,62 m per il cornicione.

Per il livello più alto con composizione storica e cornicione classico,
Sculta conserva l’altezza di riferimento del vano e riserva di default
1,90 m tra la sommità del vano e quella della facciata, di cui 0,52 m
per il cornicione. Con un timpano aggiunge 0,20 m. Se l’interpiano
fornito non basta, la sommità della parete viene rialzata quanto serve.
Le quote dei pavimenti restano invariate. `headroom` permette di
impostare la distanza totale, con minimo 1,30 m.

## Margine sopra il portone
Per i portoni espliciti del piano terra Sculta riserva 0,55 m di intonaco
tra la sommità della cornice del portone e la fascia superiore.
Se manca spazio, riduce l’altezza del vano mantenendo la soglia a quota strada.
Cornici, vetro o legno e conci dell’arco seguono il vano corretto.


## Zoccolo in pietra e cornicione originale

Il campo facoltativo `plinth` sul piano terra genera lastre regolari
con giunti, raccordate agli angoli e interrotte dalle aperture. Senza il
campo resta la finitura precedente. Con il seminterrato, lo zoccolo parte
dalla sua base e deve rientrare nella sua altezza. Senza seminterrato
parte dalla base del piano terra.

Esempio `"plinth": {"height": 1.25, "panel_width": 1.4,
"projection": 0.15, "joint": 0.018, "color": [0.78, 0.70, 0.55]}`.

Con `classic_cornice: true`, lo stile romano usa per default i tre
profili originali della vecchia ricetta, adattati alla sommità del
prospetto. `cornice_profile: "simple"` conserva il profilo semplificato.
`cornice_projection` regola l’aggetto originale (default 0,68 m) e
`cornice_brackets: false` disabilita le mensole. Il colore dei conci
angolari si può impostare con `corner_quoins.color`.


Il cornicione originale comprende ora dentelli ravvicinati ogni circa
22 cm e mensole a gradini ogni circa 54 cm. Le mensole scendono fino
a 88 cm dalla sommità. La distanza predefinita sopra i vani dell’ultimo
piano è 1,90 m, misurata fino alla sommità della facciata.
Le quote della facciata possono aumentare per lasciare libero il vano.


## Persiane
La sottoricetta `facade-shutters.sculta` genera due ante incernierate.
Ogni anta misura metà del vano più 2,5 cm per il bordo della cerniera.
L’angolo 0° indica chiusa, 180° indica aperta contro la parete.

Il campo globale facoltativo `shutter_seed` (intero) varia in modo
ripetibile e indipendente le due ante di ogni finestra con persiane.
Senza seed le ante sono aperte a 180°. Per una posizione precisa su
un’apertura usare `shutter_angles: [55, 120]` nell’ordine sinistra,
destra. Questo campo abilita le persiane per quell’apertura.

## Dettagli architettonici
Ogni segmento accetta `details`, una lista di elementi con `kind`,
`z` relativo alla base del piano, dimensioni in metri e `color` opzionale.
Le posizioni X sono misurate dall’inizio del segmento.

- `pilaster` usa `x`, `width`, `height`, `projection` e
  `variant` tra `plain`, `fluted` e `ornate`.
- `frieze` usa `start`, `end`, `height`, `projection`, `spacing`
  e `variant` tra `plain`, `rosettes` e `diamonds`.
- `crown` usa `x`, `z` alla base del timpano, `width`, `height`
  e `variant` tra `lintel`, `triangular`, `curved` e `ornate`.
- `arch_ring` usa `x`, `z` alla base del vano, `width` e `height`
  per i conci radiali e la chiave dell’arco semicircolare.

Le zone `rustication` accettano `profile: "bossed"` per corsi a
rilievo a due livelli. Il profilo predefinito resta `flat`.
Le aperture con balcone accettano `balcony_supports: true` per le
mensole. Le balaustre in pietra usano colonnine tornite a sezioni.
Le famiglie sono in `facade-stonework.sculta`, `facade-orders.sculta`
e `facade-balconies.sculta`.

### Angoli arrotondati
`rounded_corners: {"1": 2.0}` arrotonda il vertice interno 1 con raggio
esterno di 2 m. Il raggio deve superare lo spessore del muro e lasciare
spazio sui due segmenti. Sono supportate svolte convesse a sinistra.
I percorsi `align_to` ereditano i raggi. Le aperture restano sui tratti
rettilinei. Sculta genera il raccordo curvo, le fasce e il cornicione.
Il raccordo delle decorazioni locali delle lesene resta sul tratto piano.
