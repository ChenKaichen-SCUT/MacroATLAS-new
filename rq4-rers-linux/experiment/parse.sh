set -eu
# Keep the parse-only portion of the previous Java reader.
sed -e 's/class ReadTask/class ReadColumns/' -e '/String model=t.buildLearner/d' -e 's/+" "+hash(model)//' upstream/rq4-diagnosis/reproduce/ReadTask.java >/tmp/ReadColumns.java
javac -cp A/bin/Atlas.jar -d /tmp /tmp/ReadColumns.java
python3 -I -B experiment/native_input.py
