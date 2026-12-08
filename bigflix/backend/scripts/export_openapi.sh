#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
.venv/bin/python -c 'import json; from app.main import app; print(json.dumps(app.openapi(), indent=2))' > ../openapi.json
