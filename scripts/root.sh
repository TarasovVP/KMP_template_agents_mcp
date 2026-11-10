# Sets HARNESS_ROOT, the physical path of the harness root (sourced, bash 3.2 compatible).
# It is derived only from the real location of this file (<root>/scripts/root.sh), never from the environment
# or the current directory: the hooks use it as the write boundary of the agents.
HARNESS_ROOT="$(unset CDPATH; cd -P -- "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)" || exit 2
