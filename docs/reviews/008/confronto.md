# Confronto delle configurazioni condivise

## Risultato

Il [candidato](candidato.json) riproduce il colore chiaro e la continuità apparente del basamento, le quote principali, le finestre superiori, i timpani e il balcone centrale. La [variante](variante-bugnato.json) aggiunge bugnato al solo primo piano sopra il rialzato. Il riferimento legacy resta quello del [007](../007/inventario.md).

Le due configurazioni mantengono ID, origine, base_z=0, perimetro 13,5 × 10,2 m, quattro piani di 6,55 / 4,65 / 4,05 / 3,65 m e gli assi originali. Entrambe derivano dal JSON incorporato nella scena, identico al JSON iniziale. Il candidato modifica dettagli e aperture. La variante aggiunge una sola zona di bugnato alla facciata 1, floor-2.

| Configurazione | Frontale | Obliqua |
| --- | --- | --- |
| Candidato | [PNG](candidato-frontale.png) | [PNG](candidato-obliqua.png) |
| Bugnato | [PNG](variante-frontale.png) | [PNG](variante-obliqua.png) |

## Prove di configurazione

Ogni passaggio è stato validato con translate in modalità completa, mantenendo le modifiche precedenti.

1. Rimossi rustication e plinth iniziali dalle quattro facciate.
2. Sul fronte applicato plinth alto 6,54 m, colore [0.86, 0.79, 0.67], sporgenza 0,036 m, larghezza pannello 100 m e fuga 0,0001 m. Il singolo pannello approssima la pelle liscia. Il contratto richiede altezza inferiore a quella del piano.
3. Impostate le due aperture rialzate a 1,35 × 2,52 m, centro Z 4,443, e soglia del portale a zero. Il tentativo di aggiungere le aperture basse a Z 0,3135, 1,13 × 0,99 m, sugli stessi assi ha restituito «Overlapping openings». Il validatore confronta gli intervalli X anche con quote verticali disgiunte. Le aperture basse sono quindi escluse dal candidato. Il campo basement genera la propria fascia sotto la quota del piano, con Z iniziale Z−height. Usarlo qui sposterebbe la base sotto zero.
4. Dimensioni superiori allineate a quelle nominali legacy. Il centro del balcone superiore usa balcony=0,53 e parapet=iron. Le quattro lesene usano pilasters e pilaster_width=0,31.
5. Fasce singole con transition a sommità, sporgenza 0,16 m ai confini 6,55 e 11,20. Cornice original a 15,25 con projection 0,68 e brackets disattivati. Bordo singolo a 18,90 con projection 0,35. Un solo controllo di fascia per confine.
6. Nella variante, rustication bossed da 6,55 a 11,20, course_height=0,42, block_widths=[1.21], projection=0,09, joint=0,025 e color=[0.86, 0.79, 0.67]. La mesh di rilievo occupa Z 6,5625–11,205 m, includendo i bordi dei giunti.

Una prova temporanea separata ha usato transition double al primo confine, none al secondo e cornice simple al terzo. I sei componenti trim del fronte sono stati compilati con esito positivo. La ricetta simple include dentils, come original. Nessuna vista della prova temporanea è stata usata per il confronto.

## Misure prima e dopo

Le misure sono in metri nello spazio locale della radice. I valori iniziali sono quelli misurati nel 007. Per le fasce si considerano gli spigoli frontali orizzontali lunghi oltre 4 m. Le quote elencate sono estremi dei profili rilevati.

| Elemento | Condiviso iniziale | Candidato e variante |
| --- | --- | --- |
| Basamento | plinto 1,65, sporgenza 0,12, corsi sfalsati fino a 6,55 | pannello frontale Z 0–6,5399, sporgenza 0,036; legacy zoccolo Z 0–0,24 con sporgenza 0,065 |
| Aperture basse | assenti | assenti, tentativo respinto |
| Portale | 2,22 × 4,35, sill 0,10 | 2,22 × 4,35, sill 0 |
| Fascia 6,55 | 6,43–6,55, sporgenza 0,22 | 6,43–6,55, sporgenza 0,16 |
| Fascia 11,20 | 11,08–11,20, sporgenza 0,22 | 11,08–11,20, sporgenza 0,16 |
| Cornice 15,25 | fascia 15,13–15,25, sporgenza 0,22 | profili 15,08 / 15,10 / 15,25 con sporgenze 0,53 / 0,68 / 0,68; legacy ha anche il profilo 0,19 |
| Bordo 18,90 | 18,64–18,95, sporgenza 0,53 / 0,68 | 18,78–18,90, sporgenza 0,35 |
| Ingombro con dettagli | X ±7,43, Y −0,68–10,88, Z −0,09–18,95 | uguale; legacy X ±6,768, Y −0,68–10,20, Z 0–18,975 |

Le aperture superiori hanno ora le dimensioni nominali legacy, con centri Z 8,968 / 13,306 / 17,0385. Il rilievo bossed usa il colore lineare importato [0,7106, 0,5870, 0,4064], uguale alla pietra del plinto e distinto dall’intonaco [0,5225, 0,1549, 0,0684]. Nella variante le due mesh relief hanno entrambe il colore della pietra. Le pareti degli altri piani mantengono il colore dell’intonaco. Il colore richiesto è espresso nella zona del JSON.

## Verifiche delle mesh

[Misure e campioni](misure-mesh.json) contengono bounds, colori lineari, sezioni, raggi, distanze ai quattro angoli e facce coincidenti. I dati sono stati letti dopo l’importazione dei GLB.

- Aperture. Tre raggi frontali per ciascuna delle 12 aperture configurate, a centro e ±30% della larghezza, non incontrano parete, rilievo o cornice fino a Y=0,44. Sono esclusi vetri, legno e ringhiere. Questo controllo campionato non copre l’intera superficie. Le due aperture basse e le grate legacy restano assenti.
- Angoli. Distanza dal punto nominale alla superficie più vicina pari a 0,0000 m alla precisione riportata per i quattro angoli, a Z 1 / 6,50 / 11,15 / 15,20 / 18,85. Le viste mostrano continuità delle fasce. Il controllo non certifica una mesh saldata.
- Giunti. Otto facce triangolari coincidono in entrambe le versioni, due per quota a 6,55 / 11,20 / 15,25 / 18,90, nei gruppi wall. Le coordinate dei vertici sono state arrotondate a 5 decimali e confrontate indipendentemente dall’orientamento. Le facce di chiusura dei muri per piano restano sovrapposte ai confini. Nessuna mesh è stata ritoccata.
- Tetto. Cinque raggi verticali sul piano interno incontrano il deck a Z 18,90. Le immagini mostrano la terrazza chiusa. La sporgenza dei fianchi supera il volume legacy.
- Fasce. Le sezioni rilevate mostrano una fascia ai primi due confini e una cornice composta al terzo. La cornice original emette ancora dentelli con brackets=false. Il bordo superiore è singolo. Il campionamento non dimostra l’assenza di ogni possibile compenetrazione.
- Vista. Entrambe le immagini di ciascuna variante sono state esaminate. Il bugnato è visibile sul fronte del solo floor-2. Il balcone centrale e le lesene sono visibili. Il portale e i profili dei timpani conservano differenze geometriche rispetto al legacy.

## Limiti riproducibili per il 009

| Limite | Origine verificata |
| --- | --- |
| Pelle liscia con zoccolo distinto | plinth genera pannelli con fuga; la configurazione usa un pannello quasi continuo. Il muro rimane visibile sopra 6,54 e nelle fughe. Contratto e ricetta plinth_panels |
| Aperture sovrapposte in pianta a quote diverse | translate rifiuta gli intervalli X sovrapposti nello stesso piano. basement aggiunge geometria sotto Z del piano. Le grate sono emesse per basement, non per openings generiche |
| Cornice senza dentelli e sezioni esatte | original_cornice e classic_cornice includono dentelli. Disattivare brackets non elimina i dentelli. Transition single non riproduce i profili multipli legacy |
| Timpani, lesene e balcone | forme disponibili nel JSON e nella ricetta, con sezioni diverse da frame, pilasters e small balcony legacy. Le lesene condivise sono più aggettanti |
| Fianchi e giunti | il modello chiuso genera fasce sui quattro lati; il legacy attached_volume ha fianchi diversi. Le chiusure wall per piano producono le otto facce coincidenti rilevate |
| Colore delle pareti | il generatore accetta wall_color e trim_color, ma translate non inoltra questi campi dalla facciata. Il colore indipendente di rustication funziona |
| Editor | non è stato modificato né usato per questa prova. Il modello è stato validato e compilato direttamente. Sincronizzazione e rigenerazione nell’editor restano fuori da questa verifica |

## Ambiente e ripetizione

Python 3, Node.js 26.13.1, Sculta 0.4.7 e Blender 5.3.1. Il comando CLI per ogni sorgente è `node sculta.mjs eval --strict --scene --out componente.glb componente.sculta`. Sono stati generati 47 componenti per il candidato e 48 per la variante. Tutti i 95 comandi sono terminati con codice zero e GLB presenti.

Dalla radice del progetto, generare le sorgenti in una directory temporanea con il seguente comando. Non occorre installare l’add-on.

```bash
python3 - <<'PY'
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'sculta_building'))
from parametric_model import translate,generate_recipes
out=Path('/tmp/sculta008-ripeti')
for name in ('candidato','variante-bugnato'):
    model=json.loads(Path('docs/reviews/008',name+'.json').read_text())
    translate(model,complete=True)
    parts=generate_recipes(model,complete=True)
    folder=out/name
    folder.mkdir(parents=True,exist_ok=True)
    for facade,components in parts.items():
        for component,source in components.items():
            (folder/(facade+'-'+component+'.sculta')).write_text(source)
PY
cli=$(find "$HOME/.npm/_npx" -path '*/sculta-3d/bin/sculta.mjs' -print -quit)
node "$cli" version
find /tmp/sculta008-ripeti -name '*.sculta' -print0 |
while IFS= read -r -d '' source; do
  node "$cli" eval --strict --scene --out "${source%.sculta}.glb" "$source" || break
done
```

Per le viste è stata aperta una copia di palazzo-confronto-sculta-shared.blend in /tmp con Blender background. I GLB sono stati importati sotto una radice temporanea alla posizione (0, −30,4, 0), nascondendo gli altri oggetti dal render. Nessuna scena è stata salvata sopra l’originale. Le camere seguono il 007 con centro (0, −27,08, 9,45), scala ortografica 25 m, offset (0, −40, 0) e (−24, −40, 15). Workbench, paint.sl, materiale, ombre, cavity BOTH, specular, Standard, 900 × 900. Le misure usano inverse(root.matrix_world) @ object.matrix_world sui vertici importati. I raggi strutturali usano una BVH delle mesh wall, relief, trim e terrace.

La prova termina qui. Nessuna modifica a codice del generatore, ricette, editor, JSON iniziale o scena originale.
