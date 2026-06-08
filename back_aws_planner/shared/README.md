# shared/ — Shared Python modules (development mount)

This directory mirrors the contents of `layer/python/` and is used during local
development and testing. When running tests or building Docker images locally,
the modules here are mounted (or copied) into each Lambda container so that
imports resolve correctly without having to build the full layer ZIP.

The canonical source of truth for production is `layer/python/`. The `shared/`
directory is kept in sync manually or via a build script.

## Contents (populated as tasks are completed)

- `database.py` — task 1.2
- `models.py` — task 1.2
- `security.py` — tasks 1.3, 3.1
- `agent.py` — task 1.3
- `shared_init.py` — task 1.4
- `lambda_utils.py` — tasks 2.1, 8.1
