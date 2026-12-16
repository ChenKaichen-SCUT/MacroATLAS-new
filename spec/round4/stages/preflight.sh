( cd artifacts/round3;sha256sum -c SHA256SUMS; python3 -m zipfile -e MacroATLAS-round3-evidence.zip "$E/unpack" )
OLD="$E/unpack/round3-evidence"
for dir in "$OLD/baseline/archive/extension-evidence/kit" "$OLD/kit/MacroATLAS-round2-kit" "$OLD/kit/MacroATLAS-round3-kit" "$KIT"; do
(cd "$dir" && sha256sum --quiet -c SHA256SUMS)
done
cd "$KIT"; python3 -B reference.py --jar "$JAR" --out "$E/source-truth";cmp truth/rows.json "$E/source-truth/rows.json";cmp truth/table.json "$E/source-truth/table.json";date -u
