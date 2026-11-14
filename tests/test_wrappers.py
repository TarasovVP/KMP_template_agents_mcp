"""The shell side: wrappers under scripts/ find the packaged scripts and pass them the harness root."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PACKAGED = REPO / "kmp_tools" / "scripts"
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
        stub = root / "kmp_tools" / "scripts" / name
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
