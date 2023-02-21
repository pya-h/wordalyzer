# Wordalyzer

Wordalyzer is a desktop launcher and local web dashboard for exploring word and hashtag frequencies, sentiment scores, and usage timelines from SQLite comment datasets. It supports both English and Persian text and includes a sample Instagram comments database to test with out of the box.

## How It Works

1. `controller.py` starts the Tkinter launcher (`DatasetManager` in `views/dataset_manager.py`).
2. When you pick a `.db` file, `models/manage.py` reads the `comment` table into `Comment` and `Word` objects (`models/word.py`) and tokenizes comment text by whitespace and common punctuation.
3. Each opened database starts a local Dash server (`views/dashboard.py`) on `http://127.0.0.1:<port>` using an unused port and opens it in your browser.
4. Selecting any entry in the launcher list reopens its dashboard tab in the browser.

## Features

- **Summary overview**: Displays total comments, unique authors, total/average likes, positive/neutral/negative score breakdown, like-weighted and unweighted sentiment averages, and active marker totals.
- **Top words bar chart**: Shows the most frequent words or prefixed tokens (controlled by the `Limit` dropdown from `5` to `50`).
- **Marker prefix filtering**: Filter tokens by prefix character (`#`, `$`, `@`, `!`, and more) or select `None` to analyze all words.
- **Per-word timeline**: Click any word button in the table below the charts to plot its occurrence timeline across comment timestamps.
- **Export options**: Download the word frequency table as a PNG image (`html2canvas`) or export it to an Excel file under `excels/<dataset>.xlsx`.

## Setup and Usage

### Prerequisites

- Python 3.10 or 3.11 with `tkinter` available (on Linux distros where it is packaged separately, install `python3-tk`).

### Installation

```bash
python -m venv env
source env/bin/activate
pip install -r requirements.txt
```

If your virtual environment ships with `setuptools >= 81`, pin `setuptools<81` as well because `dash==2.7.0` imports `pkg_resources`:

```bash
pip install "setuptools<81"
```

### Running

```bash
python controller.py
```

Click **Open Database** in the launcher window and choose `models/database.db` (or your own compatible SQLite database). The dashboard opens automatically in your default browser.

## Database Structure

Wordalyzer queries `SELECT * FROM comment` from the selected SQLite database. Your database must contain a `comment` table with the following columns:

| Column | SQLite Type | Required | How Wordalyzer Uses It |
| --- | --- | --- | --- |
| `id` | `VARCHAR(255)` (PK) | Yes | Attached to extracted `Word` records as the source row identifier. |
| `post_id` | `VARCHAR(255)` | Yes | Stored on `Comment` and `Word` records (supports optional `post_id` filtering). |
| `owner` | `VARCHAR(255)` | Yes | Counted for unique authors in summary stats (supports optional `owner` filtering). |
| `date` | `DATETIME` / `TEXT` | Yes | Used to sort and group occurrences on the word timeline chart. |
| `text` | `TEXT` | Yes | Split into tokens (`[\s+,.;:'"/!_]`) to compute word and marker frequencies. |
| `score` | `REAL` | Yes | Sentiment score used for weighted/unweighted averages and `+ / 0 / -` breakdown. |
| `likes` | `INTEGER` | Yes | Weight factor for the like-weighted score average and total/average likes stats. |

The bundled sample dataset (`models/database.db`, 1,476 comments across 4 posts) also defines a `post` table referenced by `comment.post_id`. The `post` table is not queried by the current dashboard, though keeping the schema consistent is recommended if you generate your own datasets.

## Project Layout

```text
wordalyzer/
├── controller.py              # entry point wiring Tkinter launcher and Dash server threads
├── shared.py                  # sorting and max-lookup helpers
├── requirements.txt           # pinned Python dependencies
├── models/
│   ├── database.db            # sample SQLite dataset (Persian & English Instagram comments)
│   ├── manage.py              # SQLite reader and word tokenizer
│   └── word.py                # Comment and Word models, aggregations, and summaries
└── views/
    ├── dashboard.py           # Dash layout, charts, table, and Excel export callbacks
    ├── dataset_manager.py     # Tkinter database picker window
    └── assets/
        ├── index.js           # client-side PNG capture handler for the word table
        ├── styles.css         # dashboard styles
        ├── font-awesome.js    # icon bundle for buttons
        └── html2canvas.min.js # DOM-to-canvas export library
```

## Limitations

- **Shared in-memory model state**: `Comment.S` and `Word.S` are class-level lists populated whenever a database is loaded. Opening a second database replaces those lists in memory, so callbacks on a previously opened dashboard tab will read from the most recently loaded dataset.
- **Local development server**: Dash runs with Werkzeug's development server bound to `127.0.0.1` and is intended for local use.
- **Excel output location**: Clicking the export button writes directly to `excels/<dataset>.xlsx` in the working directory rather than prompting for a save path in the browser.
