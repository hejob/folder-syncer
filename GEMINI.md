# Codebase Guidelines for Gemini Agents

Welcome! To keep token consumption minimal, costs low, and development efficient, please follow these guidelines when modifying or analyzing this repository.

## 🏗️ Codebase Architecture

```
backupertocloud/
│
├── backupertocloud/
│   ├── __init__.py      # Package version and metadata
│   ├── config.py        # Configuration loading, validation, and saving
│   ├── storage.py       # GCS Client wrapper & Local Mock Storage Client
│   ├── engine.py        # Sync & Backup difference calculation logic
│   ├── cli.py           # Command Line Interface command routing
│   └── gui.py           # CustomTkinter modern desktop GUI app
│
├── tests/               # Offline unit tests using Mock clients
│
└── GEMINI.md            # Guidelines (This file)
```

## 🪙 Token Reduction & Agent Efficiency Rules

1. **Keep Files Short**: All core logic files should remain under 200–250 lines of code. If a file begins to grow beyond this, refactor and split it into sub-modules.
2. **Limit File Reads**: Do not read full files if you only need a specific section. Use `view_file` with precise `StartLine` and `EndLine` parameters whenever possible.
3. **Use Ripgrep Efficiently**: Use `grep_search` with specific path inclusion/exclusion lists to search for patterns rather than listing entire directories.
4. **Mock External APIs**: Never perform real network requests or cloud operations during automated verification. Use the built-in `MockStorageClient` or mock GCS calls in `pytest`.

## ⚙️ Development & Testing commands

Always run commands within the `.venv` virtual environment:

- **Run all unit tests**:
  ```bash
  ./.venv/bin/pytest
  ```

- **Run CLI app (offline mock mode)**:
  ```bash
  ./.venv/bin/python3 -m backupertocloud sync
  ```

- **Run GUI app**:
  ```bash
  ./.venv/bin/python3 -m backupertocloud gui
  ```

- **Lints and Code formatting**:
  Please follow Google Style Python docstrings and maintain comprehensive error handling (no bare `except:` clauses).
