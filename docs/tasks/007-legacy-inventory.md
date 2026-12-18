# 007 — Inventario e misure del palazzo originale

## Stato
Completato · Fedeltà architettonica. Il 004 resta aperto.

## Prima di iniziare
Leggi il [piano di fedeltà](../sculta-shared-fidelity-plan.md). Verifica branch e stato Git. Lavora su feature/agnostic-face preservando le modifiche esistenti. Non sovrascrivere la scena originale, il JSON di riferimento o il generatore legacy. Usa docs/reviews/007/ per i nuovi risultati. Non installare add-on nella sessione di lavoro.

## Obiettivo
Distinguere dettagli realmente presenti, opzioni disponibili e limiti del modello condiviso. Produrre il riferimento ripetibile per 008.

## Procedura
1. Leggi [il JSON iniziale](../examples/building-sculta-comparison.json), sculta_building/__init__.py, building-block.sculta nella cartella dell’add-on, parametric_model.py, facade.py e building_editor.py. Verifica quale ricetta carica il codice e se la copia in pipe differisce.
2. Apri una copia del [file di confronto](../../palazzo-confronto-sculta-shared.blend) in una sessione separata. Confronta «Building Sculta» e «Shared Building · confronto Sculta». Escludi «Sculta shared building». Leggi seed, sculta_parameters e sculta_building_model dalle radici. Registra eventuali divergenze dal JSON e dai default.
3. Per ogni elemento indica valore originale, valore attuale, funzione o campo corrispondente e stato (riprodotto, configurabile, assente, da verificare). Distingui modello, ricetta, mesh ed editor. Copri pietra liscia, zoccolo, fughe, bugnato e cantonali, aperture basse e grate, portale, timpani, archi, balconi, persiane, lesene, fasce, coronamento, tetto e fianchi.
4. Usa coordinate locali rispetto a ciascuna radice. Registra camera ortografica, illuminazione, gestione colore e risoluzione. Salva frontale e obliqua per ciascun edificio a pari scala e inquadratura relativa.

## Accettazione e arresto
- [ ] In inventario.md confronta misure delle mesh e quote nominali 0, 1,65, 6,55, 11,20, 15,25 e 18,90 m. Misura sporgenze, sezioni delle cornici e colori nello stesso spazio colore.
- [ ] Allega quattro viste e una tabella con le differenze ordinate per impatto. Verifica stone_base=1 e base_type=0 prima di attribuire fughe al riferimento.
- [ ] Consegna solo rapporto e immagini. Se la scena manca, completa l’inventario statico e lascia aperta la verifica visiva.

## Consegna
Aggiorna questa scheda con prove, percorsi e limiti. Spunta solo i controlli eseguiti. Distingui ricette, compilazione, mesh e verifica visiva. Se manca uno strumento completa i controlli indipendenti e segnala quelli bloccati. Fermati al termine di questa scheda.

## Esito 007

- [x] Confronto delle mesh locali e delle quote nominali in [inventario.md](../reviews/007/inventario.md), comprese sporgenze, sezioni rilevate e colori lineari.
- [x] Quattro viste ortografiche in [docs/reviews/007](../reviews/007/), con verifica di stone_base=1 e base_type=0 sulla radice legacy.
- [x] Verificati seed, parametri salvati, modello incorporato, JSON e identità delle due copie della ricetta legacy.

Blender 5.3.1 ha aperto una copia in background e prodotto le quattro immagini. Il rapporto distingue configurazione, ricetta e mesh. La compilazione di nuove ricette e la rigenerazione nell’editor restano fuori dal 007. Scena originale, JSON, generatore e add-on sono rimasti invariati. Il 004 resta aperto. Il 008 non è stato avviato.
