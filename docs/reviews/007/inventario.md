# Inventario del confronto Sculta

## Riferimento verificato

Scena aperta da una copia in /tmp con Blender 5.3.1 in background. Le radici sono «Building Sculta» a (0, −30,4, 0) e «Shared Building · confronto Sculta» a (26, −30,4, 0). «Sculta shared building» e tutti gli altri oggetti sono esclusi dalle viste. Nessun salvataggio della scena.

La radice legacy ha seed 42 e sculta_parameters con base_type=0, stone_base=1, first_floor_pediment_type=1, first_floor_balcony_type=0, first_floor_iron_railing=0, top_floor_arches=2, first_floor_shutter_angle=−1, entrance_arch=0, entrance_arch_stones=1, cornice_dentils=0, attached_volume=1, left_side_visible=0 e corner_terrace=0. Larghezza 13,5, profondità 10,2 e scala verticale 1. I parametri salvati prevalgono sui default.

Il modello sculta_building_model della seconda radice coincide integralmente con docs/examples/building-sculta-comparison.json. Ha quattro piani di 6,55 / 4,65 / 4,05 / 3,65 m, quattro lati e terrazza. Non è presente un seed sulla radice condivisa. La radice condivisa non rappresenta una rigenerazione effettuata durante questa verifica.

Il codice place_single usa variation(seed) e panel_shape, poi set_parameters su recipe_text. Quest’ultima legge sculta_building/building-block.sculta. Il confronto byte per byte con pipe/building-block.sculta non ha trovato differenze. La ricetta legacy e il ponte condiviso restano separati. translate risolve il modello condiviso, generate_recipes produce sorgenti per facciata. Il pannello building_editor modifica la bozza del modello e richiede rigenerazione per aggiornare le mesh.

## Viste

| Edificio | Frontale | Obliqua |
| --- | --- | --- |
| Legacy | [PNG](legacy-frontale.png) | [PNG](legacy-obliqua.png) |
| Condiviso | [PNG](shared-frontale.png) | [PNG](shared-obliqua.png) |

Render Workbench, luce studio paint.sl, colore materiale, ombre e cavity BOTH, specular attivo, sfondo WORLD, Standard, 900 × 900. Camera ortografica con scala 25 m. Il centro è il centro X dell’ingombro locale, Y minimo + 4 m, Z 9,45 m. Offset frontale (0, −40, 0), obliquo (−24, −40, 15). Le stesse impostazioni sono applicate a entrambi. La scena originale usa Eevee, AgX e 1920 × 1080; queste viste di controllo usano l’illuminazione studio indicata.

## Quote e ingombri delle mesh

Coordinate in metri nello spazio locale della rispettiva radice, trasformando ogni vertice con inverse(root.matrix_world) @ object.matrix_world. Le quote sono nominali dei livelli; gli estremi sono vertici effettivi. Le fasce sono rilevate sugli spigoli orizzontali frontali lunghi oltre 4 m. La sporgenza è misurata dal piano Y=0 verso −Y. Le sezioni riportano quote e sporgenze degli spigoli rilevati entro 0,30 m dalla quota indicata, senza ricostruire una sezione continua.

| Quota | Legacy | Condiviso |
| --- | --- | --- |
| 0 | Z 0; zoccolo fino a 0,24, sporgenza 0,065 | plinto con estremi −0,09 / 0,009 e 1,641 / 1,6625; sporgenza 0,12 |
| 1,65 | nessuna fascia continua rilevata; pelle lapidea continua fino a 6,55 | fine plinto a 1,65, poi rilievo a corsi fino a 6,55 |
| 6,55 | profili (Z, sporgenza) (6,34; 0,093), (6,48; 0,16), (6,62; 0,16) | fascia 6,43–6,55, sporgenza 0,22 |
| 11,20 | (10,99; 0,093), (11,13; 0,16), (11,27; 0,16) | fascia 11,08–11,20, sporgenza 0,22 |
| 15,25 | modanatura con sporgenze 0,19 / 0,53 / 0,68; spigoli rilevati da 14,995 a 15,515 | fascia 15,13–15,25, sporgenza 0,22 |
| 18,90 | (18,72; 0,25), (18,825; 0,35), (18,975; 0,35) | cornice 18,64–18,95, sporgenze 0,53 / 0,68 |

Ingombro totale legacy X [−6,768; 6,768], Y [−0,68; 10,2], Z [0; 18,975]. Condiviso X [−7,43; 7,43], Y [−0,68; 10,88], Z [−0,09; 18,95]. Le estensioni includono le decorazioni. Il fronte nominale è X [−6,75; 6,75], Y=0 in entrambi.

### Colori

Valori RGB lineari di Blender, letti dal Base Color del Principled BSDF e verificati contro diffuse_color. Le ricette usano valori RGB propri che attraversano l’importazione glTF. Il confronto qui è fra materiali importati nello stesso spazio, senza dedurre il colore dal PNG.

| Superficie | Legacy RGB lineare | Condiviso RGB lineare |
| --- | --- | --- |
| Intonaco | 0,5225 / 0,1549 / 0,0684 | uguale |
| Pietra delle modanature | 0,7106 / 0,5870 / 0,4064 | uguale |
| Basamento | pietra 0,7106 / 0,5870 / 0,4064 | plinto 0,6038 / 0,5071 / 0,3672; rilievo 0,3641 / 0,1100 / 0,0495 |
| Vetro | 0,0220 / 0,0593 / 0,1065 | uguale |

## Differenze ordinate per impatto

Stati riferiti alla configurazione della scena. «Configurabile» indica un controllo individuato nel contratto o nella ricetta, ancora da provare nel 008. Modello, ricetta, mesh ed editor sono livelli distinti.

| Elemento | Originale | Condiviso attuale | Corrispondenza e stato |
| --- | --- | --- | --- |
| Basamento e pietra liscia | pelle stone_base fino a 6,55; base_type=0 disabilita joints | plinth 1,65 più rustication a corsi sfalsati fino a 6,55, intonaco scoperto nei giunti | Modello plinth e section.rustication; ricetta plinth_panels/rust_zone. Mesh diversa. Assente una pelle liscia indipendente per quota. Editor modifica la bozza |
| Aperture basse e grate | aperture 1,13 × 0,99 centrate a zc0=0,8085, grate grille | nessuna apertura bassa separata; due finestre rialzate 1,4 × 2,6 a davanzale 2,7 | Modello openings configurabile. Grata dedicata da verificare nel contratto condiviso. Mesh legacy visibile |
| Portale | rettangolare 2,22 × 4,35, portal(), entrance_arch=0; arch_stones=1 non produce conci d’arco senza entrance_arch | porta rettangolare 2,22 × 4,35, sill 0,1; soglia visibile | kind door e shape configurabili; mesh del telaio e quota da verificare. Ricetta legacy taglia fino al suolo |
| Fasce e cornici | profili multipli a 6,55, 11,20, 15,25 e 18,90 | fasce semplici ai primi tre confini, cornice superiore sporgente e dentellata | transition e classic_cornice configurabili; cornice simple disponibile. Sezioni identiche assenti dal controllo osservato. Evitare doppie fasce |
| Coronamento | cornice a 15,25 distinta dal bordo a 18,90; cornice_dentils=0 | dentelli visibili sul bordo superiore; classic_cornice sul piano 4 | Ricetta classic_cornice include dentils. cornice e dentelli indipendenti da verificare tramite configurazione |
| Fianchi e tetto | attached_volume=1, fianco visibile senza fasce frontali; copertura del volume visibile | quattro pareti da 0,45, fasce su tutti i lati, roof_terrace con deck a 18,70–18,90 | Modello corners e roof_terrace, traduttore e ricetta terrazza. Copertura configurabile, trattamento del fianco diverso |
| Timpani | triangolari su tre finestre del primo piano; zc2=8,968 | tre timpani triangolari, apertura 1,5 × 2,5 a z=7,35 | decoration triangular_pediment riprodotta nella forma generale; misure e profilo da verificare |
| Archi e balcone | arco centrale ultimo piano, piccolo balcone con ringhiera; nessun balcone al primo piano | arco centrale presente, piccolo balcone assente | shape round_arch riprodotta nella forma generale; balcone da verificare con opening e parapet |
| Lesene | ordine superiore con elementi verticali e basi/capitelli | quattro lesene al piano superiore | section.pilasters e pilaster_width configurabili; sezioni della ricetta diverse |
| Bugnato e cantonali | nessun bugnato sul basamento con stone_base=1 e base_type=0; nessun concio d’angolo sul fronte senza ritorno | corsi alternati sul fronte, pannelli del plinto e spigoli marcati | rustication, profile flat/bossed e corner_quoins configurabili. Verificare assenza e giunti su quattro angoli nel 008 |
| Persiane | first_floor_shutter_angle=−1; le persiane del piano rialzato legacy usano il default raised_floor_shutter_angle=−2 | nessuna persiana evidente sulle finestre superiori; finestre rialzate senza le lamelle legacy | Ricetta shutters e shutter_angles nel contratto. Mesh condivisa equivalente da verificare |
| Cornici delle finestre | misure distinte per ordine, frame, sill e arch_frame | telai presenti, quote approssimate | openings e decoration configurabili; profili di mesh da verificare |
| Editor | parametri salvati sulla radice legacy | bozza e modello condiviso sulla radice, nessuna rigenerazione eseguita | building_editor gestisce il modello; la presenza del campo non dimostra equivalenza delle mesh |

## Aperture per ordine

Misure nominali della ricetta legacy e del JSON incorporato. Le quote sono assolute rispetto alla radice. Le aperture basse legacy sono distinte da quelle del rialzato, pur ricadendo nel primo livello del modello condiviso.

| Ordine | Legacy | Condiviso |
| --- | --- | --- |
| Basso | 1,13 × 0,99, centro Z 0,8085, vetro e grata | assente |
| Rialzato | 1,35 × 2,52, centro Z 4,443, due finestre | 1,4 × 2,6, davanzale Z 2,70 |
| Portale | 2,22 × 4,35, rettangolare fino a Z 0 | 2,22 × 4,35, soglia Z 0,10 |
| Primo | 1,42 × 2,55, centro Z 8,968 | 1,5 × 2,5, davanzale Z 7,35 |
| Secondo | 1,21 × 2,05, centro Z 13,306 | 1,5 × 2,5, davanzale Z 12,00 |
| Ultimo | 1,2 × 2,16, centro Z 17,0385, arco centrale | 1,4 × 2,1, davanzale Z 15,90, arco centrale |

Le dimensioni legacy provengono da openings e dalle funzioni di taglio della ricetta. Il vetro condiviso misurato nelle mesh occupa Z 2,70–5,30 / 7,35–9,85 / 12,00–14,50 / 15,90–18,00. I telai, i davanzali e i vetri hanno ingombri diversi dalle aperture. Le misure di equivalenza dei dettagli restano da verificare dopo una nuova compilazione.

La cornice superiore legacy a Z 15,25 usa cornice_profiles con cornice_projection=0,68. Il bordo a 18,90 usa band_profiles. La ricetta condivisa classic_cornice include dentils. I colori osservati sul basamento condiviso sono associati a relief e relief.002, mentre le pareti sono wall.025 e successive. Il controllo dell’editor riguarda la bozza e la rigenerazione del modello intero. Nessuna modifica o compilazione è stata eseguita.

## Ripetizione

Dalla radice del progetto, copiare il file in /tmp/sculta007/compare.blend e salvare il blocco Python seguente in /tmp/sculta007/measure.py. Eseguire `/snap/blender/current/blender -b /tmp/sculta007/compare.blend -t 4 --python /tmp/sculta007/measure.py`. Il blocco scrive misure e quattro PNG solo in /tmp/sculta007. Il percorso dell’eseguibile dipende dall’installazione. Blender ha emesso avvisi di accesso al log BGIS e audio nell’ambiente isolato; le quattro immagini e le misure sono state prodotte.

```python
import bpy,json,math,collections
from mathutils import Vector
from pathlib import Path
out=Path('/tmp/sculta007')
roots=[bpy.data.objects['Building Sculta'],bpy.data.objects['Shared Building · confronto Sculta']]
report={}
for root in roots:
 inv=root.matrix_world.inverted()
 meshes=[o for o in root.children_recursive if o.type=='MESH']
 pts=[inv @ o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
 bounds=lambda p:[[round(min(v[i] for v in p),4),round(max(v[i] for v in p),4)] for i in range(3)] if p else []
 mats={}
 components=[]
 for o in meshes:
  vs=[inv @ o.matrix_world @ v.co for v in o.data.vertices]
  ms=[m for m in o.data.materials if m]
  for m in ms:
   bs=m.node_tree.nodes.get('Principled BSDF') if m.use_nodes else None
   mats[m.name]={'diffuse_linear':list(m.diffuse_color),'base_linear':list(bs.inputs['Base Color'].default_value) if bs else None}
  components.append({'name':o.name,'vertices':len(vs),'bounds':bounds(vs),'materials':[m.name for m in ms]})
 # front facade vertical bands local relative to min X,Y; derive approximate projection from front y=min
 b=bounds(pts); xmin,xmax=b[0]; ymin=b[1][0]
 slices=[]
 for z in [0,1.65,6.55,11.20,15.25,18.90]:
  near=[v for v in pts if abs(v.z-z)<=.12 and ymin-.9<=v.y<=ymin+.65]
  slices.append({'nominal_z':z,'vertices_within_0.12':len(near),'bounds':bounds(near),'projection_from_y0':round(max(0,-min(v.y for v in near)),4) if near else None})
 report[root.name]={'location':list(root.location),'properties':{k:root[k] for k in ('seed','sculta_parameters','sculta_building_model') if k in root},'bounds':b,'materials':mats,'components':components,'slices':slices}
(out/'measurements.json').write_text(json.dumps(report,indent=2))
# render only root descendants, same relative front envelope and scale
s=bpy.context.scene
for o in bpy.data.objects:
 o.hide_render=True
s.render.engine='BLENDER_WORKBENCH'
s.display.shading.light='STUDIO'
s.display.shading.studio_light='paint.sl'
s.display.shading.color_type='MATERIAL'
s.display.shading.show_shadows=True
s.display.shading.show_cavity=True
s.display.shading.cavity_type='BOTH'
s.display.shading.show_specular_highlight=True
s.display.shading.background_type='WORLD'
s.view_settings.view_transform='Standard'
s.render.resolution_x=900;s.render.resolution_y=900;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
cam=bpy.data.objects.new('Review camera',bpy.data.cameras.new('Review camera'))
s.collection.objects.link(cam);s.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=25
for idx,root in enumerate(roots):
 objs=[o for o in root.children_recursive if o.type=='MESH']
 inv=root.matrix_world.inverted()
 pts=[inv @ o.matrix_world @ v.co for o in objs for v in o.data.vertices]
 xmin=min(v.x for v in pts);xmax=max(v.x for v in pts)
 # comparison reference front is negative Y, using nominal facade dimensions
 ymin=min(v.y for v in pts)
 center=root.matrix_world @ Vector(((xmin+xmax)/2,ymin+4.0,9.45))
 for o in objs: o.hide_render=False
 for label,offset in [('front',(0,-40,0)),('oblique',(-24,-40,15))]:
  cam.location=center+Vector(offset)
  cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
  s.render.filepath=str(out/f'{idx+1}-{label}.png')
  bpy.ops.render.render(write_still=True)
 for o in objs: o.hide_render=True

```
