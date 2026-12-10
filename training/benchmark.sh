#!/bin/sh
set -eu
export LC_ALL=C
source_dir=$1
output_dir=/var/lib/robot-training
install -d -m 0700 "$output_dir"
log="$output_dir/training.log"
trap 'status=$?; if [ "$status" -ne 0 ]; then printf "ROBOT_CPU_FAILED=%s\n" "$status"; tail -c 2500 "$log" | tr "\r" "\n" | tail -n 12; fi' EXIT
threads=$(getconf _NPROCESSORS_ONLN)
awk '/^MemTotal:/{print "ROBOT_CPU_RAM_KIB=" $2}' /proc/meminfo
printf 'ROBOT_CPU_THREADS=%s\n' "$threads"
cp "$source_dir/llama-finetune" "$output_dir/"
chmod 0700 "$output_dir/llama-finetune"
corpus="$output_dir/training-text.txt"
for copy in $(seq 1 64); do
    cat "$source_dir/corpus.txt"
done > "$corpus"
measure=$(python3 - "$output_dir" "$source_dir/model.gguf" "$corpus" "$threads" "$log" <<'PY'
from pathlib import Path
import resource
import subprocess
import sys
from time import monotonic_ns

directory, model, corpus, threads, log = sys.argv[1:]
with open(log, "w") as output:
    start = monotonic_ns()
    subprocess.run([str(Path(directory, "llama-finetune")), "-m", model, "--file", corpus,
                    "--output", str(Path(directory, "trained.gguf")), "--epochs", "2",
                    "-ngl", "0", "-c", "256", "-b", "256", "-ub", "256", "-t", threads],
                   check=True, stdout=output, stderr=output)
    elapsed = (monotonic_ns() - start) // 1000000
print(elapsed, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
PY
)
test -s "$output_dir/trained.gguf"
test "$(head -c 4 "$output_dir/trained.gguf")" = GGUF
source_sha=$(sha256sum "$source_dir/model.gguf" | cut -d ' ' -f 1)
result_sha=$(sha256sum "$output_dir/trained.gguf" | cut -d ' ' -f 1)
test "$source_sha" != "$result_sha"
elapsed=${measure% *}
peak_rss=${measure#* }
printf 'ROBOT_CPU_RESULT elapsed_ms=%s input_sha256=%s output_sha256=%s peak_rss_kib=%s\n' \
    "$elapsed" "$source_sha" "$result_sha" "$peak_rss"
