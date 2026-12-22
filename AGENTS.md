# AGENTS.md

> Purpose: This file provides context, conventions, and setup instructions for AI agents working on this repository.

## 1. Project Overview
- Description: Generates Phi Beta Kappa (PBK) student screening HTML and CSV reports from CSV exports using Jinja2 templates.
- Language: Python 3.15+
- Package Manager: `uv` (Do not use pip or poetry directly)

## 2. Directory Structure

```text
.
├── AGENTS.md
├── README.md
├── pyproject.toml
├── uv.lock
├── data/
│   ├── input/
│   │   ├── pbk_screening.csv
│   │   ├── pbk_screening_apclasses.csv
│   │   ├── pbk_screening_classes.csv
│   │   ├── pbk_screening_ibclasses.csv
│   │   └── pbk_screening_transferclasses.csv
│   └── reference/
│       ├── colleges.csv
│       ├── country_codes.csv
│       └── coursecrit.csv
├── src/
│   └── pbk_report/
│       ├── __init__.py
│       ├── check_pids.py
│       ├── classifier.py
│       ├── cli.py
│       ├── loaders.py
│       ├── models.py
│       ├── render.py
│       └── templates/
│           └── pbk_styling.j2
└── tests/
    ├── fixtures/
    │   └── expected_report.csv
    ├── test_check_pids.py
    ├── test_classifier.py
    ├── test_cli.py
    ├── test_loaders.py
    └── test_render.py
```

## 3. Development Workflow & Commands
Always use `uv` for package management and script execution.

### Setup
- First time setup / sync: `uv sync`

### Dependency Management
- Add production dependency: `uv add <package_name>`
- Add dev/test dependency: `uv add <package_name> --group test`
- Remove dependency: `uv remove <package_name>`

### Running Code
- Generate HTML report: `uv run pbk-report --html -o output.html`
- Generate CSV report: `uv run pbk-report --csv -o output.csv`
- Compare PIDs across CSVs: `uv run pbk-check-pids <file1.csv> <file2.csv>`

### Testing & Quality Checks
- Run all tests: `uv run pytest`
- Run tests with coverage: `uv run pytest --cov --cov-report=term-missing`
- Lint: `uv run ruff check .`
- Type check: `uv run mypy src tests`
- Format: `uv run black .`

## 4. Coding Conventions & Style
- Formatter: Black (`uv run black .`) — always run before declaring a task complete.
- Linter: Ruff (`uv run ruff check .`)
- Type checker: Mypy (`uv run mypy src tests`)
- Use modern Python 3.15+ type hints (`dict`, `list`, `set`, `tuple`, `X | None`) and `pathlib.Path`.
- Write docstrings for public functions and classes.
- Write idiomatic `pytest` tests using `tmp_path` and fixtures rather than `unittest.TestCase`.

## 5. Critical Rules for Agents
- Do not update `uv.lock` manually. Use `uv add` or `uv sync`.
- Check `pyproject.toml` to see existing dependencies before adding new ones.
- Run tests, linter, type checker, and Black after every significant code change.
- Preserve existing report logic and verify against `tests/fixtures/expected_report.csv`.
