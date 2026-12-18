# 008 — Ricostruzione con le funzioni esistenti

## Stato
Completato con limiti documentati · Fedeltà architettonica.

## Prima di iniziare
Leggi il [piano di fedeltà](../sculta-shared-fidelity-plan.md). Verifica branch e stato Git. Lavora su feature/agnostic-face preservando le modifiche esistenti. Non sovrascrivere la scena originale, il JSON di riferimento o il generatore legacy. Usa docs/reviews/008/ per i nuovi risultati. Non installare add-on nella sessione di lavoro.

## Obiettivo
Misurare quanto del palazzo originale si può riprodurre cambiando solo la configurazione condivisa.

## Procedura
1. Leggi inventario.md del 007 e [il modello iniziale](../examples/building-sculta-comparison.json). Copialo in candidato.json. Conserva ID, ingombro, quattro piani, quote e assi di riferimento. Documenta gli scostamenti dal modello incorporato nella scena.
2. Varia un elemento per volta. Prova a eliminare il bugnato sfalsato sul basamento, coordinare zoccolo e pietra fino a 6,55 m, ripristinare aperture inferiori e grate, verificare portone, timpani, arco, balcone e lesene. Prova transition e cornici disponibili senza duplicare le fasce. Evita di spostare la quota zero per simulare il seminterrato.
3. In variante-bugnato.json separata applica rustication al solo primo piano sopra il rialzato, da 6,55 a 11,20 m. Prova profile bossed e color [0.86, 0.79, 0.67]. Controlla che il colore sia indipendente dall’intonaco e dagli altri piani.
4. Usa parametric_model.translate e generate_recipes in modalità completa, poi compila con Sculta CLI e importa in una scena di prova separata. Confronta entrambe le versioni con le camere del 007. Niente ritocchi manuali delle mesh.

## Accettazione e arresto
- [ ] Salva i due JSON, le viste frontali e oblique e confronto.md con versioni, comandi, misure prima/dopo e limiti per elemento.
- [ ] Verifica aperture libere, quattro angoli, materiali, giunti, tetto e assenza di doppie fasce. Indica per ciascun limite se dipende dal JSON, dal traduttore, dalla ricetta o dall’editor.
- [ ] Elenca solo le lacune riproducibili per il 009. Un limite documentato è un risultato valido. Fermati prima di cambiare codice, ricette o editor.

## Consegna
Aggiorna questa scheda con prove, percorsi e limiti. Spunta solo i controlli eseguiti. Distingui ricette, compilazione, mesh e verifica visiva. Se manca uno strumento completa i controlli indipendenti e segnala quelli bloccati. Fermati al termine di questa scheda.

## Esito 008

- [x] [Candidato](../reviews/008/candidato.json) e [variante bugnato](../reviews/008/variante-bugnato.json), [confronto](../reviews/008/confronto.md), [misure mesh](../reviews/008/misure-mesh.json) e quattro viste nella [cartella 008](../reviews/008/).
- [x] Verificati ID, origine, perimetro, quote e assi invariati. translate e generate_recipes completi per entrambe le versioni.
- [x] Sculta 0.4.7 ha compilato 47 + 48 componenti. Blender 5.3.1 ha importato i GLB in memoria da una copia della scena e prodotto le viste.
- [x] Controllati aperture configurate, quattro angoli, materiali, tetto, fasce e facce coincidenti. I controlli delle aperture e degli angoli sono campionati. Otto facce coincidenti ai confini dei muri e i limiti di fedeltà sono documentati nel rapporto.

Le aperture basse sovrapposte sono state rifiutate dal validatore. Grate, pelle continua e cornice senza dentelli restano lacune documentate per il 009. Nessuna modifica a codice, ricette, editor, scena originale o JSON iniziale. Il 009 non è stato avviato.
