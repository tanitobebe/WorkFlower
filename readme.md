# WorkFlower - Workflow Maker ETL - Advanced Edition

Sistema avanzato per la creazione e l'esecuzione di workflow ETL (Extract, Transform, Load) con interfaccia grafica e componenti generiche.

## Struttura del Progetto

```
workflow-maker/
├── main.py                 # Entry point principale
├── workflow_app.py         # Applicazione GUI principale
├── workflow_blocks.py      # Definizioni e validazione blocchi
├── workflow_canvas.py      # Canvas per visualizzazione workflow
├── workflow_runner.py      # Motore di esecuzione
├── workflow_context.py     # Contesto e gestione variabili
├── workflow_types.py       # Tipi di dati e conversioni
├── utils.py               # Utility functions
└── README.md              # Questo file
```

## Dipendenze

Installa le dipendenze richieste:

```bash
pip install pandas requests pyyaml openpyxl tkinter
```

Dipendenze opzionali (per funzionalità avanzate):
```bash
pip install beautifulsoup4 lxml jsonpath-ng fuzzywuzzy sqlalchemy
```

## Avvio dell'Applicazione

```bash
python main.py
```

## Funzionalità Principali

### 🔧 Blocchi Supportati

#### Input
- **file.csv**: Legge file CSV con opzioni avanzate
- **file.excel**: Legge file Excel
- **file.json**: Legge file JSON
- **file.text**: Legge file di testo
- **file.binary**: Legge file binari con calcolo hash

#### HTTP
- **http.get**: Richieste GET HTTP con retry e rate limiting
- **http.post**: Richieste POST HTTP con supporto JSON/form data
- **http.download**: Download file con resume e validazione
- **http.session**: Gestione sessioni HTTP persistenti

#### Parsing
- **json.parse**: Parsing JSON con supporto JSONPath
- **html.parse**: Parsing HTML con selettori CSS
- **html.table**: Estrazione tabelle da HTML
- **csv.parse**: Parsing CSV da testo

#### Transform
- **table.filter**: Filtraggio DataFrame con condizioni
- **table.sort**: Ordinamento DataFrame
- **table.join**: Join tra DataFrame
- **table.select**: Selezione colonne
- **table.rename**: Rinomina colonne

#### Output
- **file.write_csv**: Scrittura file CSV
- **file.write_json**: Scrittura file JSON
- **file.write_excel**: Scrittura file Excel

#### Control Flow
- **for.each**: Iterazione per batch/righe
- **if.condition**: Branching condizionale
- **try.catch**: Gestione errori

#### Cache & Variables
- **cache.store/get**: Sistema di cache
- **variable.set/get**: Gestione variabili workflow

### 🎯 Caratteristiche Avanzate

#### Validazione Tipi Automatica
- Controllo compatibilità tipi tra connessioni
- Suggerimento automatico di blocchi convertitore
- Validazione parametri con feedback specifico

#### Sistema di Cache Intelligente
- Cache automatica per operazioni costose
- Invalidazione basata su timestamp file
- Statistiche cache e performance

#### Gestione Variabili e Segreti
- Variabili globali del workflow
- Template rendering con `{{vars.name}}`
- Gestione sicura di API keys e password

#### Resilienza e Retry
- Retry automatico con exponential backoff
- Rate limiting per richieste HTTP
- Timeout configurabile per operazioni

#### Export e Persistenza
- Salvataggio workflow in JSON/YAML
- Export verso script Python standalone
- Auto-save periodico

## Esempi d'Uso

### Workflow Base: CSV → Filtro → Output

1. Aggiungi blocco `file.csv`
   - Imposta `file_path: data/input.csv`

2. Aggiungi blocco `table.filter`
   - Imposta `condition: value > 100`

3. Aggiungi blocco `file.write_csv`
   - Imposta `output_path: data/output.csv`

4. Connetti i blocchi trascinando dalle porte output alle porte input

5. Clicca "▶ Esegui" per eseguire il workflow

### Workflow HTTP: API → Parse → Transform

1. Aggiungi blocco `http.get`
   - Imposta `url: https://api.example.com/data`
   - Imposta `headers: {"Authorization": "Bearer {{secrets.api_key}}"}`

2. Aggiungi blocco `json.parse`
   - Connetti `text` output da http.get

3. Aggiungi blocco `json.to_df` per convertire in DataFrame

4. Aggiungi trasformazioni come `table.filter` o `table.sort`

5. Aggiungi blocco output come `file.write_csv`

## Shortcuts Tastiera

- **Ctrl+N**: Nuovo workflow
- **Ctrl+O**: Apri workflow
- **Ctrl+S**: Salva workflow  
- **F5**: Esegui workflow
- **F7**: Valida workflow
- **Ctrl+C/V**: Copia/Incolla blocchi
- **Ctrl+D**: Duplica blocco selezionato
- **Del**: Elimina elemento selezionato

## Menu Contestuale

Click destro su:
- **Blocco**: Duplica, elimina, test connessione (HTTP), reset cache
- **Connessione**: Info connessione, elimina, inserisci convertitore
- **Canvas vuoto**: Valida workflow, auto-layout, incolla

## Gestione Errori

L'applicazione fornisce:
- Validazione in tempo reale dei parametri
- Messaggi di errore dettagliati
- Tab "Validazione" con lista errori completa
- Suggerimenti per risoluzione problemi
- Log dettagliato di esecuzione

## Personalizzazione

### Aggiungere Nuovi Blocchi

1. Modifica `workflow_blocks.py` aggiungendo la definizione in `BLOCK_TYPES`
2. Implementa il metodo `_execute_<block_type>` in `workflow_runner.py`
3. Aggiungi validazioni specifiche se necessarie

### Estendere Tipi di Dati

Modifica `workflow_types.py` per:
- Aggiungere nuovi tipi in `DataType`
- Implementare regole di compatibilità
- Aggiungere convertitori automatici

## Troubleshooting

### Errori Comuni

**"Blocco non implementato"**
- Il blocco è definito ma manca l'implementazione nel runner
- Controlla che esista `_execute_<block_type>` nel runner

**"Tipi incompatibili"**
- Connessione tra porte con tipi incompatibili
- Usa il convertitore automatico suggerito o aggiungi manualmente

**"File non trovato"**
- Controlla che i percorsi file siano corretti
- Usa percorsi relativi alla directory di lavoro

### Performance

Per workflow con molti dati:
- Abilita cache sui blocchi costosi
- Usa batch processing con `for.each`
- Monitora statistiche esecuzione nel tab Console

## Limitazioni Attuali

- Interfaccia singolo-thread (UI si blocca durante esecuzione lunga)
- Gestione memoria limitata per dataset molto grandi
- Alcuni blocchi parsing richiedono librerie esterne
- Sistema di debugging limitato

## Contributi

Per estendere l'applicazione:

1. Fork del progetto
2. Crea feature branch
3. Implementa nuove funzionalità seguendo la struttura modulare
4. Aggiungi test appropriati
5. Aggiorna documentazione

## Licenza

Progetto educativo - Licenza MIT