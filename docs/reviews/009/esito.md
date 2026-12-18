# 009 — Esito delle finiture e delle cornici

Implementate finiture opzionali per piano e sezione e cornici modulari sul confine condiviso. Il modello senza le nuove opzioni conserva le sorgenti generate. Non sono stati modificati editor, ricetta legacy o distribuzione. La scena originale e il riferimento sono rimasti intatti.

## Contratto

Il [contratto aggiornato](../../../pipe/FACADE-BLENDER-CONTRACT.md) descrive `finishes` e `boundary_cornice`. Le finiture accettano quota locale, altezza opzionale, estremi di sezione, colore e proiezione. I profili sono `smooth`, `courses`, `staggered` e `bossed`. La sezione può sostituire la lista del piano. Le aperture usano gli stessi ritagli della parete.

La cornice appartiene al piano inferiore. Ogni profilo specifica offset dalla sommità, altezza e proiezione. Fascia e coronamento accettano dentelli e modiglioni indipendenti. Il controllo preventivo verifica intervalli, colori, dimensioni e conflitti su tutte le facciate. I test verificano anche il caso invalido sull’ultima facciata con modello invariato e zero chiamate al generatore.

## Prove

- [Pietra liscia](pietra-liscia.json) e [bugnato](bugnato.json) derivano dal confronto 008. Entrambe conservano quattro piani, identificatori e perimetro.
- La suite mirata copre i quattro profili, aperture, validazione, raccordi anche arrotondati e ornamenti. Le sorgenti 008 sono risultate identiche ai file generati prima del 009.
- Sculta 0.4.7, Node.js 26.13.1, Python 3.12.3, Blender 5.3.1. Compilazione strict di 51 componenti lisci, 52 bugnati, 52 per la prova di altezza e 52 per il perimetro obliquo. Tutti i 207 comandi sono riusciti.
- Prima delle cornici sono state compilate le sole finiture. Il confronto delle facce importate con le versioni complete coincide per pietra liscia e bugnato. Sono state confrontate 108 facce lisce e 4420 facce bugnate.
- Le viste sono state renderizzate in Blender da una copia temporanea, con le camere e l’illuminazione del 007. Esaminate le viste [liscia frontale](pietra-liscia-frontale.png), [liscia obliqua](pietra-liscia-obliqua.png), [bugnato frontale](bugnato-frontale.png) e [bugnato obliqua](bugnato-obliqua.png).

La suite completa è terminata con 60 test superati, 0 saltati (86,327 s).

## Misure

[Misure mesh](misure-mesh.json), [superfici e vetri](superfici-e-vetri.json), [quote e angoli](quote-e-angoli.json) riportano i campioni numerici.

- La superficie frontale piana della finitura liscia misura 70,1982 m², escluse le superfici laterali. La proiezione liscia è 0,036 m e quella massima del bugnato 0,09 m. Il bugnato occupa il secondo piano.
- Tre raggi per ciascuna delle 14 aperture frontali configurate attraversano la profondità di controllo senza incontrare geometria strutturale. I raggi sono campioni, non una verifica continua dell’intero vano. I bounds dei vetri sono riportati separatamente. Cinque raggi verticali raggiungono la terrazza a quota 18,90 m.
- Le distanze campionate ai quattro angoli risultano 0,0000 m alla precisione indicata. Anche il perimetro obliquo supera i quattro controlli di raccordo della cornice.
- Le proiezioni delle fasce intermedie sono 0,093 e 0,16 m. Il coronamento a quota 15,25 m presenta proiezioni 0,19 / 0,53 / 0,68 m. Il bordo superiore raggiunge 0,35 m.
- Aumentando il secondo piano di 0,40 m, le sommità passano da 6,55 / 11,20 / 15,25 / 18,90 a 6,55 / 11,60 / 15,65 / 19,30 m. Le cornici sopra il piano modificato seguono lo spostamento. La finitura senza altezza esplicita segue la nuova sommità.
- Restano 8 triangoli coincidenti wall/wall nei due modelli e nella prova di altezza, come nel 008. Nel perimetro obliquo ne risultano 32. Non sono state rilevate facce duplicate nelle categorie finitura/cornice con il confronto dei vertici arrotondati a cinque decimali. La verifica non certifica una mesh saldata o priva di compenetrazioni.

## Limiti residui e continuità per 010

Restano le differenze di portale, timpani, lesene e balcone già documentate nel 008. Le grate delle aperture basse non sono ancora modellate per aperture generiche. Il perimetro chiuso continua a produrre cornici sui quattro lati, mentre il riferimento presenta fianchi da volume adiacente. Le chiusure delle pareti ai confini dei piani conservano le facce coincidenti. Le finiture su raccordi arrotondati richiedono liste coincidenti a tutta larghezza sulle sezioni tangenti. Il percorso dell’editor resta da verificare nei task dedicati.

Per il 010 restano stabili gli ID di piano e sezione, le quote locali delle aperture, `finishes`, `boundary_cornice` e la versione 1 dello schema. Non è stato necessario cambiare numero di livelli o migrare modelli esistenti.

## Ripetizione

Dalla radice del progetto, con Sculta CLI disponibile:

```bash
export SCULTA_CLI="$(find "$HOME/.npm/_npx" -path '*/sculta-3d/bin/sculta.mjs' -print -quit)"
node "$SCULTA_CLI" version
python3 -B -m unittest discover -s tests -v
```

Per rigenerare e compilare i due modelli senza installare l’add-on:

```bash
python3 - <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd() / 'sculta_building'))
from parametric_model import generate_recipes
for name in ('pietra-liscia', 'bugnato'):
    model = json.loads(Path('docs/reviews/009', name + '.json').read_text())
    folder = Path('/tmp/sculta009-ripeti', name)
    folder.mkdir(parents=True, exist_ok=True)
    for facade, components in generate_recipes(model).items():
        for component, source in components.items():
            (folder / (facade + '-' + component + '.sculta')).write_text(source)
PY
find /tmp/sculta009-ripeti -name '*.sculta' -print0 |
while IFS= read -r -d '' source; do
  node "$SCULTA_CLI" eval --strict --scene --out "${source%.sculta}.glb" "$source" || break
done
```

Il task termina qui, prima del 010.
