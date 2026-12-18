Run `sh scripts/bootstrap.sh` from the repository root before testing if
`.venv/bin/python` or test dependencies are missing. It checks before installing.

Use `.venv/bin/python -m unittest discover -s tests` and
`.venv/bin/python -m scripts.evaluate`. Default to offline fixtures.
Do not load credentials, connect to a real database, run ingestion or start
model services unless explicitly requested.
