# Stage 3: Integration testing and branch coverage

## Integration testing

The asynchronous HTTP API is tested using
the previously implemented APIClient.execute_async method.

Integration tests use a real HTTP server,
SQLite storage, background processing, SSE,
and GIF to PNG conversion.

Both successful and failed conversions are tested.

## Test results

- Total tests: 140
- Passed: 140
- Failed: 0
- Execution time: 54.53 seconds

## Coverage results

| Module | Statements | Missing | Branches | Coverage |
|---|---:|---:|---:|---:|
| src/__init__.py | 0 | 0 | 0 | 100.00% |
| src/api/__init__.py | 0 | 0 | 0 | 100.00% |
| src/api/auth.py | 15 | 0 | 4 | 100.00% |
| src/api/background.py | 77 | 0 | 14 | 100.00% |
| src/api/client.py | 122 | 0 | 32 | 100.00% |
| src/api/models.py | 30 | 0 | 0 | 100.00% |
| src/api/server.py | 326 | 0 | 98 | 100.00% |
| src/api/sqlite_storage.py | 118 | 0 | 24 | 100.00% |
| src/api/storage.py | 123 | 0 | 34 | 100.00% |
| src/api/worker.py | 41 | 0 | 8 | 100.00% |
| src/api/xml_utils.py | 13 | 0 | 4 | 100.00% |
| src/converter.py | 41 | 0 | 14 | 100.00% |

## Final verification

- Total statements: 906
- Covered statements: 906
- Missing statements: 0
- Total branches: 232
- Covered branches: 232
- Missing branches: 0
- Total coverage: 100.00%

## Reproducing the report

Run the following commands:

    python -m coverage erase
    python -m coverage run -m pytest -q
    python -m coverage combine
    python -m coverage report -m
    python -m coverage html

The HTML report is available at htmlcov/index.html.

The minimum required coverage is 100%.
