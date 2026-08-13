# IncubatorList Data Scraper

A Python-based data scraping pipeline for collecting incubator information in three stages:

1. **Feed crawling** - Collect all available listing URLs.
2. **Detail crawling** - Asynchronously scrape metadata from each detail page.
3. **Exporting** - Save the collected data in multiple formats (`JSON`, `CSV`, and `Parquet`).

---

# Features

* Multi-stage crawling pipeline
* Asynchronous detail-page scraping with configurable concurrency
* Checkpoint support for resuming interrupted jobs
* Temporary disk-based storage during crawling
* Multiple export formats
* Command-line interface (CLI)
* Reset functionality for restarting specific pipeline stages

---

# Project Structure

```text
project/
│
├── main.py
├── config.py
│
├── crawler/
│   ├── feed_crawler.py
│   └── detail_crawler.py
│
├── downloader/
│   ├── export.py
│   └── temp_storage.py
│
├── pipeline/
│   └── checkpoint.py
│
├── utils/
│   ├── helpers.py
│   └── logger.py
│
├── checkpoints/
├── output/
└── README.md
```

---

# Pipeline Workflow

```text
Stage 1
Collect all feed URLs
        │
        ▼
Stage 2
Asynchronously crawl detail pages
        │
        ▼
Store records in temporary JSONL storage
        │
        ▼
Stage 3
Export data to JSON, CSV, and Parquet
```

---

# Installation

## Clone the repository

```bash
git clone <repository-url>
cd <repository-name>
```

## Create a virtual environment

```bash
python -m venv venv
```

### Windows

```bash
venv\Scripts\activate
```

### Linux/macOS

```bash
source venv/bin/activate
```

## Install dependencies

```bash
pip install -r requirements.txt
```

---

# Usage

## Run with default settings

```bash
python main.py
```

---

# Command-Line Arguments

| Argument               | Description                             | Default              |
| ---------------------- | --------------------------------------- | -------------------- |
| `--output-dir`         | Directory for exported files            | `output/`            |
| `--output-file-name`   | Output filename                         | `crawled_dataset`    |
| `--checkpoint-dir`     | Checkpoint directory                    | `checkpoints/`       |
| `--limit-urls`         | Maximum number of valid items to scrape | `TOTAL_LIMITED_URLS` |
| `--workers-crawl`      | Maximum concurrent detail-page workers  | `MAX_WORKERS`        |
| `--disable-checkpoint` | Disable checkpoint loading and saving   | `False`              |
| `--reset all`          | Reset all checkpoint data               | -                    |
| `--reset crawl`        | Reset only the crawl status             | -                    |

---

# Examples

## Limit the crawler to 100 items

```bash
python main.py --limit-urls 100
```

---

## Run with 20 concurrent workers

```bash
python main.py --workers-crawl 20
```

---

## Change the output directory

```bash
python main.py --output-dir ./exports
```

---

## Change the output filename

```bash
python main.py --output-file-name incubators
```

---

## Disable checkpoints

```bash
python main.py --disable-checkpoint
```

---

## Reset all checkpoints

```bash
python main.py --reset all
```

---

## Reset only the crawling stage

```bash
python main.py --reset crawl
```

---

# Output Files

After a successful execution, the pipeline exports the dataset in multiple formats:

```text
output/
├── crawled_dataset.json
├── crawled_dataset.csv
└── crawled_dataset.parquet
```

A temporary file is also created during execution:

```text
output/
└── temp_crawled_batch.jsonl
```

The temporary file is automatically removed after the export step is completed.

---

# Checkpoint System

The checkpoint system allows the crawler to resume from a previous state instead of restarting from the beginning.

You can:

* Continue an interrupted crawl
* Reset the entire pipeline
* Reset only the crawling stage
* Completely disable checkpointing

---

# Logging

The application uses a custom logging system initialized through:

```python
setup_logger()
```

Typical log messages include:

```text
🔵 Stage 1: Collecting ALL feed links...

✔ Marked general feed crawl phase as completed.

🔵 Stage 2: Scraping detailed metadata...

Exporting newly scraped 500 items...

✅ Pipeline finished successfully.
```

---

# Configuration

The following settings are loaded from `config.py`:

```python
BASE_DIR
OUTPUT_DIR
CHECKPOINT_DIR
MAX_WORKERS
TOTAL_LIMITED_URLS
```

Modify these variables to customize the default behavior of the crawler.

---

# License

This project is released under the MIT License.
