#!/usr/bin/env bash
set -euo pipefail

PYTHON_VERSION="${PYTHON_VERSION:-3.11.9}"

brew install ffmpeg
brew install pyenv

if ! command -v pyenv >/dev/null 2>&1; then
	echo "pyenv installation failed or is not on PATH."
	exit 1
fi

eval "$(pyenv init -)"

if ! pyenv versions --bare | grep -qx "${PYTHON_VERSION}"; then
	pyenv install "${PYTHON_VERSION}"
fi

PYENV_PYTHON="$(pyenv root)/versions/${PYTHON_VERSION}/bin/python3"

if [ ! -x "${PYENV_PYTHON}" ]; then
	echo "Unable to locate python ${PYTHON_VERSION} under pyenv at ${PYENV_PYTHON}."
	exit 1
fi

${PYENV_PYTHON} -m venv .venv
source .venv/bin/activate
pip install -U pip uv
uv pip install -e .
cp config/settings.example.yaml config/settings.yaml
cp config/voices.example.yaml config/voices.yaml
echo "Created virtualenv with Python ${PYTHON_VERSION}."
echo "Remember to export OPENAI_API_KEY in your shell."
