"""The shell side: wrappers under scripts/ find the packaged scripts and pass them the harness root."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PACKAGED = REPO / "kmp_mcp" / "scripts"
WRAPPERS = ["propagate.sh", "check-propagation.sh", "smoke/desktop-smoke.sh", "smoke/web-smoke.sh"]


def run(argv, env=None, drop=("KMP_AGENTS_ROOT",)):
    base = {k: v for k, v in os.environ.items() if k not in drop}
    return subprocess.run(argv, capture_output=True, text=True, timeout=60, env=base | (env or {}))


@pytest.fixture
def copy(tmp_path):
    """A harness copy whose packaged scripts are stubs that report what they were given."""
    root = tmp_path.resolve() / "copy"
    shutil.copytree(REPO / "scripts", root / "scripts")
    for name in WRAPPERS:
        stub = root / "kmp_mcp" / "scripts" / name
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_text(f'echo "{name} root=$KMP_AGENTS_ROOT args=$*"\n')
    return root


@pytest.mark.parametrize("name", WRAPPERS)
def test_wrapper_passes_its_own_root_and_the_arguments(copy, name):
    done = run([str(copy / "scripts" / name), "node"])
    assert done.stdout == f"{name} root={copy} args=node\n", done.stderr


def test_environment_overrides_the_root(copy):
    done = run([str(copy / "scripts" / "propagate.sh")], {"KMP_AGENTS_ROOT": "/elsewhere"})
    assert "root=/elsewhere" in done.stdout


def test_build_all_without_the_venv_says_how_to_install(copy):
    done = run([str(copy / "scripts" / "build-all.sh")])
    assert done.returncode == 2 and "uv sync" in done.stderr


@pytest.mark.parametrize("name", WRAPPERS)
def test_packaged_script_needs_the_root(name):
    done = run(["bash", str(PACKAGED / name), "node"])
    assert done.returncode != 0 and "KMP_AGENTS_ROOT" in done.stderr


def test_web_smoke_uses_its_sibling_module(tmp_path):
    node = tmp_path / "node"
    node.write_text('#!/bin/sh\necho "$@"\n')
    node.chmod(0o755)
    done = run(["bash", str(PACKAGED / "smoke" / "web-smoke.sh"), "node"],
               {"PATH": f"{tmp_path}:{os.environ['PATH']}", "KMP_AGENTS_ROOT": "/h"})
    assert done.stdout.split() == ["--preserve-symlinks", str(PACKAGED / "smoke" / "web-smoke.mjs"),
                                   "/h/KMP_template_web", "node"]


def test_no_packaged_script_reaches_back_into_the_repository():
    for path in PACKAGED.rglob("*.sh"):
        code = "\n".join(line for line in path.read_text().splitlines() if not line.lstrip().startswith("#"))
        assert "root.sh" not in code and "$ROOT/scripts" not in code, path


# --- check-propagation.sh: an aborted run must not leave the commit gate satisfied ---

SRC_REL = "shared/src/commonMain/kotlin/com/tarasovvp/kmptemplate/SystemInfo.kt"


@pytest.fixture
def aborted_run(tmp_path):
    """check-propagation.sh next to a propagate.sh that fails, over a fake harness with a recorded propagation."""
    root = tmp_path.resolve() / "harness"
    shared = root / "KMP_template_shared"
    (shared / SRC_REL).parent.mkdir(parents=True)
    (shared / SRC_REL).write_text('val greeting = "Hello from KMP module!"\n')
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@e.x", "commit", "-qm", "i"]):
        subprocess.run(["git", "-C", str(shared), *cmd], check=True, capture_output=True)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy(PACKAGED / "check-propagation.sh", scripts)
    (scripts / "propagate.sh").write_text("echo stub propagate failing >&2\nexit 1\n")
    state = root / "logs" / "mcp-state.json"
    state.parent.mkdir()
    state.write_text(json.dumps({"green": True, "propagated": "abc123", "repos": {}}))
    return root, scripts / "check-propagation.sh", state


@pytest.mark.skipif(sys.platform != "darwin", reason="the script uses BSD sed -i ''")
def test_aborted_propagation_check_clears_the_propagated_record(aborted_run):
    root, script, state = aborted_run
    done = run(["bash", str(script)], {"KMP_AGENTS_ROOT": str(root)})
    assert done.returncode != 0
    saved = json.loads(state.read_text())
    assert saved["propagated"] is None and saved["green"] is True   # only the record the gate checks is touched
    assert "run propagate()" in done.stderr and "marker artifacts" in done.stderr
    assert (root / "KMP_template_shared" / SRC_REL).read_text() == 'val greeting = "Hello from KMP module!"\n'


@pytest.mark.skipif(sys.platform != "darwin", reason="the script uses BSD sed -i ''")
def test_refusing_to_start_leaves_the_record_alone(aborted_run):
    root, script, state = aborted_run
    (root / "KMP_template_shared" / "dirty.txt").write_text("x\n")   # a dirty shared tree: nothing was run
    done = run(["bash", str(script)], {"KMP_AGENTS_ROOT": str(root)})
    assert done.returncode == 1 and "refusing to start" in done.stderr
    assert json.loads(state.read_text())["propagated"] == "abc123"
