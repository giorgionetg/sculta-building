# 010 — Verifica dell’editor condiviso

## Risultato

L’editor crea i due confronti del 009 e modifica finiture e cornici nella bozza del modello condiviso. I preset sono modificabili prima dell’applicazione. La scelta dell’ambito mostra facciata, piani e sezioni interessate.

La sezione modifica le sole zone di quella sezione. Il piano modifica tutte le sezioni della facciata selezionata. L’intera facciata comprende i suoi piani. Le cornici appartengono al confine del piano e sono disponibili negli ultimi due ambiti. La sostituzione delle zone e della cornice richiede controlli espliciti. Una transizione preesistente blocca la sostituzione della cornice fino alla sua modifica manuale.

I controlli espongono profilo, colore, quota locale, altezza opzionale, estremi orizzontali, proiezione, corsi, fughe, larghezze e zone aggiuntive. Per le cornici espongono profili, tipo, dentelli, modiglioni e colore opzionale. Il flusso è descritto nel [tutorial](../../tutorial.md).

## Verifiche automatiche

La suite completa con Sculta 0.4.7 ha superato 65 test in 98,247 s, senza test saltati.

I preset di confronto coincidono con i JSON del [009](../009/esito.md), escluso il nuovo ID assegnato alla creazione in Blender. Schema, origine, perimetro, piani, angoli e terrazza coincidono con il 008 ([confronto dei valori](confronto-valori.json)). Le differenze rispetto al [008](../008/confronto.md) sono quelle introdotte e documentate nel 009. I test verificano inoltre i tre ambiti, la copia indipendente dei valori e la conservazione dei campi estranei.

La prova [Blender](../../../tests/blender_shared_presets_check.py) usa Blender 5.3.1 in background con configurazione temporanea. Ha registrato il pacchetto del ramo dalla directory di lavoro, versione 0.6.9. [Esito macchina](blender-check.json) riporta il percorso effettivamente caricato. Nessun add-on è stato installato.

Sono stati eseguiti gli operatori di creazione, caricamento e applicazione dei valori, rigenerazione, modifica dell’altezza condivisa, salvataggio con altro nome, riapertura e nuova rigenerazione. Il cambio colore riguarda la prima sezione del primo piano della facciata 1. I valori estranei e le coordinate delle altre tre facciate sono rimasti invariati. È stato confrontato il numero di oggetti generati per evitare accumuli.

Il confronto del colore usa l’uguaglianza esatta dei valori serializzati estranei al colore. Il caricamento conserva i campi originali dei singoli profili finché i relativi controlli non cambiano.

Un intervallo fuori sezione ha fermato la rigenerazione. Un errore di compilazione simulato ha conservato una bozza valida modificata e la geometria precedente. In entrambi i casi sono stati verificati il modello confermato e l’identità degli oggetti precedenti. Il ripristino della bozza è stato verificato separatamente.

## Viste e mesh

Le viste Workbench sono state prodotte dalle geometrie generate tramite gli operatori, a camera ortografica e scala uguali a quelle del 009.

| Modello | Frontale | Obliqua |
| --- | --- | --- |
| Pietra liscia | [PNG](pietra-liscia-frontale.png) | [PNG](pietra-liscia-obliqua.png) |
| Bugnato | [PNG](bugnato-frontale.png) | [PNG](bugnato-obliqua.png) |
| Colore modificato e piano +0,40 m | [PNG](modificato-frontale.png) | [PNG](modificato-obliqua.png) |

Il confronto frontale conserva la composizione del 009. Le viste oblique mantengono sagoma, fasce e posizione del bugnato, con differenze di ombreggiatura tra le scene Workbench. Il conteggio delle facce coincidenti usa vertici mondiali arrotondati a cinque decimali. Le chiusure wall/wall già rilevate nel 009 restano presenti. Per ciascuna variante sono state rilevate 8 facce wall/wall coincidenti, come nel 009. Nessuna nuova categoria di duplicati è emersa dopo il cambio colore. Il conteggio non certifica l’assenza di compenetrazioni. [Confronto pixel](confronto-viste.json) e [modello salvato](modello-modificato.json) conservano le misure e i valori.

## Ripetizione

Dalla radice del progetto, con Blender e Sculta CLI disponibili:

```bash
export SCULTA_CLI="$(find "$HOME/.npm/_npx" -path '*/sculta-3d/bin/sculta.mjs' -print -quit)"
node "$SCULTA_CLI" version
python3 -B -m unittest discover -s tests -v
mkdir -p /tmp/sculta010/config /tmp/sculta010/scripts
BLENDER_USER_CONFIG=/tmp/sculta010/config \
BLENDER_USER_SCRIPTS=/tmp/sculta010/scripts \
SCULTA_NODE="$(command -v node)" \
blender --factory-startup -b -t 2 --python-exit-code 1 \
  -P tests/blender_shared_presets_check.py
```

La prova salva il .blend di lavoro e le immagini in `/tmp/sculta010`. La scena originale, il riferimento legacy e la distribuzione esistente sono rimasti intatti. Il file di build include i due nuovi file del pacchetto. Una build in directory temporanea ha verificato la presenza dei file nello ZIP.

## Limiti aperti

La prova degli operatori è stata eseguita in background. Restano aperti il controllo interattivo della sidebar, della leggibilità dei campi e della selezione nel viewport. Non sono stati verificati clic o ridisegno del pannello. Il [004](../../tasks/004-blender-building-editor-sync.md) resta indipendente e aperto per la sua revisione visiva. Nessun lavoro sui LOD.
