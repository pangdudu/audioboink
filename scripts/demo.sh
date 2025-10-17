#!/usr/bin/env bash
set -euo pipefail
source .venv/bin/activate
audiobook probe epub --epub "$1"
audiobook from-epub --epub "$1" --out-dir out --m4b --voices config/voices.yaml --settings config/settings.yaml
