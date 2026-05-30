# Developer Cost & Token Reduction Guidelines

When working as an AI developer on this repository, you should strictly follow these rules to minimize token usage, speed up execution times, and reduce development costs.

## 🪙 Token Minimization Strategies

### 1. View Files by Range
- **Never read entire files** if you only need a specific section or want to see a class structure.
- Always use the `view_file` tool with precise `StartLine` and `EndLine` parameters to restrict code retrieval to the context of interest.

### 2. Keep Files Under 200–250 Lines
- In compliance with `GEMINI.md`, keep file lengths minimal.
- If a class or file starts growing past 250 lines, refactor, extract components, or split the logic into sub-modules (e.g. splitting `gui.py` into separate view files).
- Shorter files naturally keep developer prompt contexts small and clean.

### 3. Ripgrep over Directory Scans
- Do not list or print entire directories unless exploring structure for the first time.
- Use `grep_search` to find exact lines of code, function signatures, or configuration patterns.
- Specify path filter options to ignore `.venv/`, `mock_gcs/`, and node modules or build cache folders if they arise.

### 4. Rely on Mock Clients for Verification
- Real cloud testing is costly, slow, and requires setup.
- Always use the built-in `MockStorageClient` or standard `unittest.mock` for local execution and unit tests.
- Verify changes by running `./.venv/bin/python3 -m pytest` which completes execution in milliseconds.

## ⚙️ Environment Setup Rules
- **Virtual Environment**: Use `.venv/` at all times.
- **Python Executable**: Executions must use `./.venv/bin/python3`.
- **Pytest Executable**: Run unit tests via `./.venv/bin/python3 -m pytest`.
