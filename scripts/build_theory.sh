#!/bin/sh
# Opt in via BUILD_THEORY=1. A separate output directory preserves previous supplements.
set -eu
cd "$(dirname "$0")/../theory"
mkdir -p ../target/theory
for pass in 1 2; do
    "${PDFLATEX:-pdflatex}" -interaction=nonstopmode -halt-on-error \
        -output-directory=../target/theory extensions.tex
done
test -s ../target/theory/extensions.pdf
if grep -E 'Overfull|There were undefined references|Label\(s\) may have changed' ../target/theory/extensions.log; then
    exit 1
fi
