#!/usr/bin/env bash
set -euo pipefail

PYTHON_VERSION="${PYTHON_VERSION:-3.11.9}"
PYENV_VENV_NAME="${PYENV_VENV_NAME:-audioboink-${PYTHON_VERSION}}"

brew install ffmpeg
brew install pyenv
brew install pyenv-virtualenv

if ! command -v pyenv >/dev/null 2>&1; then
	echo "pyenv installation failed or is not on PATH."
	exit 1
fi

eval "$(pyenv init -)"
if pyenv commands | grep -qx "virtualenv-init"; then
	eval "$(pyenv virtualenv-init -)"
fi

if ! pyenv versions --bare | grep -qx "${PYTHON_VERSION}"; then
	pyenv install "${PYTHON_VERSION}"
fi

if ! pyenv virtualenvs --bare | grep -qx "${PYENV_VENV_NAME}"; then
	pyenv virtualenv "${PYTHON_VERSION}" "${PYENV_VENV_NAME}"
fi

pyenv local "${PYENV_VENV_NAME}"
pyenv exec pip install -U pip uv
pyenv exec uv pip install -e '.[dev]'
cp -n config/settings.example.yaml config/settings.yaml || true
cp -n config/voices.example.yaml config/voices.yaml || true
echo "Configured pyenv environment ${PYENV_VENV_NAME} (Python ${PYTHON_VERSION})."
echo "Remember to export OPENAI_API_KEY in your shell."
