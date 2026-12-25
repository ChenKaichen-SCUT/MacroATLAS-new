set -euo pipefail
bash experiment/rers.sh
python3 -B experiment/linux_review.py generate_cells
python3 -B experiment/kernel_data.py
python3 -B experiment/linux_review.py
