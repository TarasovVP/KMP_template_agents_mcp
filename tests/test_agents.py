"""The agent files, skills and client config must match what the server serves (policy.py), so they cannot drift."""
import json
import re
from pathlib import Path

import pytest

from kmp_mcp import policy
from kmp_mcp.core import TIMEOUT_S

REPO = Path(__file__).resolve().parent.parent
AGENTS = REPO / ".claude" / "agents"
SKILLS = REPO / ".claude" / "skills"
MODELS = {"orchestrator": "opus", "shared": "opus", "android": "sonnet", "ios": "sonnet", "desktop": "haiku",
          "web": "haiku"}
EXECUTORS = [role for role in policy.ROLES if role != "orchestrator"]
EVERY_TOOL = set(policy.tools_for("all"))


def agent_file(role):
    return AGENTS / (f"{role}.md" if role == "orchestrator" else f"{role}-agent.md")


def parts(role):
    """(frontmatter, body) of an agent file."""
    _, front, body = agent_file(role).read_text().split("---\n", 2)
    return front, body


def field(front, name):
    found = re.search(rf"^{name}: (.*)$", front, re.M)
    return found[1] if found else None


def tool_list(front):
    """The entries of 'tools:', split at commas outside parentheses."""
    return [t.strip() for t in re.split(r",(?![^()]*\))", field(front, "tools"))]


def mentioned_tools(text):
    """Server tools a text calls by name: `tool(...)` or mcp__kmp__tool."""
    called = {name for name in re.findall(r"`([a-z_]+)\(", text) if name in EVERY_TOOL | {"getPlatform"}}
    return (called - {"getPlatform"}) | set(re.findall(r"mcp__kmp__([a-z_]+)", text))


def test_there_are_exactly_the_six_agents():
    assert sorted(p.name for p in AGENTS.glob("*.md")) == sorted(agent_file(r).name for r in policy.ROLES)


@pytest.mark.parametrize("role", policy.ROLES)
def test_tools_are_exactly_the_policy(role):
    front, _ = parts(role)
    tools = tool_list(front)
    mcp = [t for t in tools if t.startswith("mcp__")]
    assert sorted(mcp) == sorted(f"mcp__kmp__{t}" for t in policy.tools_for(role))
    builtin = [t for t in tools if t not in mcp]
    if role == "orchestrator":
        assert builtin == ["Agent(" + ", ".join(f"{r}-agent" for r in
                                                 ("shared", "ios", "android", "desktop", "web")) + ")", "Read"]
    else:
        assert builtin == ["Read", "Edit", "Write"]
    assert len(tools) == len(set(tools))


@pytest.mark.parametrize("role", policy.ROLES)
def test_no_shell_and_no_builtin_search(role):
    front, _ = parts(role)
    assert not {"Bash", "Grep", "Glob", "NotebookEdit"} & set(tool_list(front))
    assert "guard-bash" not in front


@pytest.mark.parametrize("role", policy.ROLES)
def test_name_model_and_turns_are_those_of_v1(role):
    front, _ = parts(role)
    assert field(front, "name") == agent_file(role).stem
    assert field(front, "model") == MODELS[role]
    assert field(front, "maxTurns") == (None if role == "orchestrator" else "40")


@pytest.mark.parametrize("role", EXECUTORS)
def test_executors_keep_the_path_guard_and_their_skill(role):
    front, _ = parts(role)
    assert re.findall(r'command: "(.*)"', front) == [
        f"$CLAUDE_PROJECT_DIR/scripts/hooks/guard-paths.sh {policy.REPO_DIRS[role]}"]
    assert 'matcher: "Edit|Write|NotebookEdit"' in front
    assert f"  - kmp-{role}-rules\n" in front


def test_orchestrator_has_no_hooks():
    front, _ = parts("orchestrator")
    assert "hooks:" not in front


@pytest.mark.parametrize("role", EXECUTORS)
def test_report_format_is_unchanged(role):
    _, body = parts(role)
    fields = re.findall(r"^([A-Z_]+):", body, re.M)
    assert fields == ["STATUS", "FILES_CHANGED", "VERIFIED_BY", "CONTRACT", "RISKS", "NOT_DONE"]


@pytest.mark.parametrize("role", EXECUTORS)
def test_agent_and_skill_name_only_tools_the_role_has(role):
    skill = (SKILLS / f"kmp-{role}-rules" / "SKILL.md").read_text()
    text = parts(role)[1] + skill
    # propagate() and build_all() are named to say that they belong to the orchestrator
    assert mentioned_tools(text) - {"propagate", "build_all", "commit"} <= set(policy.tools_for(role))
    assert re.search(rf"^Skill-canary: SKILL-{role.upper()}-MCP-[A-Z0-9]{{6}}$", skill, re.M)


@pytest.mark.parametrize("role", policy.ROLES)
def test_no_text_asks_for_a_shell(role):
    texts = [parts(role)[1]]
    if role != "orchestrator":
        texts.append((SKILLS / f"kmp-{role}-rules" / "SKILL.md").read_text())
    for text in texts:
        for command in ("Bash", "gradlew", "xcodebuild -", "mvn -", "npm --prefix", "git -C", "grep -", "find ."):
            assert command not in text, command


def test_orchestrator_text_names_only_its_tools():
    assert mentioned_tools(parts("orchestrator")[1]) <= set(policy.tools_for("orchestrator"))


def test_orchestrator_reports_build_file_changes_separately():
    body = parts("orchestrator")[1]
    for name in ("Gradle", "package.json", "pom.xml", "Xcode build phases"):
        assert name in body
    assert "Build files changed for human review" in body.split("## Final answer")[1]


def test_readme_says_the_tool_boundary_is_not_a_sandbox():
    limitations = (REPO / "README.md").read_text().split("## Limitations")[1].split("## Shared machine state")[0]
    assert "not a sandbox" in limitations
    for name in ("Gradle", "package.json", "pom.xml", "Xcode"):
        assert name in limitations


def test_every_canary_is_different():
    canaries = [re.search(r"SKILL-\S+", p.read_text())[0] for p in SKILLS.glob("*/SKILL.md")]
    assert len(set(canaries)) == len(canaries) == 5


def test_mcp_config():
    servers = json.loads((REPO / ".mcp.json").read_text())["mcpServers"]
    assert list(servers) == ["kmp"]
    kmp = servers["kmp"]
    root = "${CLAUDE_PROJECT_DIR:-.}"
    assert kmp["command"] == f"{root}/.venv/bin/kmp-mcp"
    assert kmp["args"] == ["serve", "--role", "all", "--root", root]
    assert kmp["alwaysLoad"] is True                       # the agents have no ToolSearch to load deferred tools
    assert kmp["timeout"] >= 2 * TIMEOUT_S * 1000          # one call may run several commands of TIMEOUT_S each


def test_long_calls_are_not_moved_to_the_background():
    settings = json.loads((REPO / ".claude" / "settings.json").read_text())
    assert settings["env"]["CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS"] == "0"
