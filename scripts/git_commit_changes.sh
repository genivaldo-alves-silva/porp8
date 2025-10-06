#!/usr/bin/env bash
# Script simples para commitar mudanças por etapa
set -euo pipefail
branch_name="refactor/porp8-step"

git checkout -b "$branch_name"

git add PorP8_authors.py requirements.txt README.md tests porp8 .github || true

git commit -m "refactor: Parametrize paths, logging, consolidate selenium, add tests & docs"

echo "Committed on branch $branch_name"
