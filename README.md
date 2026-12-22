# pbk-report

Generate Phi Beta Kappa (PBK) student screening HTML and CSV reports from CSV exports using Jinja2 templates.

## Requirements

- Python 3.15+
- [`uv`](https://docs.astral.sh/uv/)

## Setup

```bash
uv sync
```

## Project Structure

```text
.
├── data/
│   ├── input/                  # Student screening CSV exports (pbk_screening*.csv)
│   └── reference/              # Static reference tables (colleges, country_codes, coursecrit)
├── src/pbk_report/
│   ├── cli.py                  # `pbk-report` CLI entry point
│   ├── check_pids.py           # `pbk-check-pids` CLI utility
│   ├── classifier.py           # Course mapping, filtering, sorting, and binning
│   ├── loaders.py              # CSV loading and in-memory indexing
│   ├── models.py               # TypedDict data models and constants
│   ├── render.py               # HTML and CSV rendering
│   └── templates/
│       └── pbk_styling.j2      # Jinja2 HTML5 report template
└── tests/                      # Pytest suite and golden fixtures
```

## Usage

### Generate an HTML report (default)

```bash
# Write to stdout (reads from data/input and data/reference by default)
uv run pbk-report > output.html

# Or write directly to a file
uv run pbk-report --html -o output.html
```

### Generate a CSV summary report

```bash
uv run pbk-report --csv -o output.csv
```

### Specify custom CSV directories

If your screening CSVs live outside `data/input`, pass `--data-dir` (and optionally `--reference-dir`):

```bash
uv run pbk-report --data-dir /path/to/screening_csvs -o output.html
```

Reference files (`colleges.csv`, `country_codes.csv`, `coursecrit.csv`) are read from `--reference-dir` (defaulting to `data/reference` when present) and fall back to `--data-dir`.

### Compare student IDs between two CSV files

```bash
uv run pbk-check-pids data/input/pbk_screening.csv data/input/pbk_screening_classes.csv
```

### Scan for real student data (pre-commit guard)

Scan the repository directory manually before committing:

```bash
uv run pbk-scan-data

# Skip files and directories matched by .gitignore
uv run pbk-scan-data --gitignore
```

To run the scanner automatically on staged files before every `git commit`, enable the tracked Git hook:

```bash
git config core.hooksPath .githooks
```

## Development

```bash
# Run tests with coverage
uv run pytest --cov

# Lint and type-check
uv run ruff check .
uv run mypy src tests

# Format code
uv run black .
```
