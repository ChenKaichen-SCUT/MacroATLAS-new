#!/bin/sh
# Opt in via BUILD_THEORY=1. A separate output directory preserves previous supplements.
set -eu
cd "$(dirname "$0")/.."
case "${1:-current}" in
    current) cd theory
             dest=../target/theory ;;
    round2) cd theory/round2
            dest=../../target/round2-theory ;;
    *) exit 2 ;;
esac
mkdir -p "$dest"
for pass in 1 2; do
    "${PDFLATEX:-pdflatex}" -interaction=nonstopmode -halt-on-error \
        -output-directory="$dest" extensions.tex
done
test -s "$dest"/extensions.pdf
if grep -E 'Overfull|There were undefined references|Label\(s\) may have changed' "$dest"/extensions.log; then
    exit 1
fi
