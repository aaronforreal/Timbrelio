#!/bin/sh
set -eu
: "${TIMBRELIO_BUNDLE:?Set TIMBRELIO_BUNDLE to the generated browser artifact directory}"
: "${TIMBRELIO_AUDIO_ROOT:?Set TIMBRELIO_AUDIO_ROOT to extracted fma_small}"
export TIMBRELIO_COORDINATES_PATH="$TIMBRELIO_BUNDLE/coordinates.csv"
export TIMBRELIO_NEIGHBOURS_PATH="$TIMBRELIO_BUNDLE/neighbours.csv"
exec python -m streamlit run app.py "$@"
