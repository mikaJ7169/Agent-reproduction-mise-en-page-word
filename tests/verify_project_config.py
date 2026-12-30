import asyncio
import importlib.metadata
import json
import os
from pathlib import Path
import tempfile

CUSTOM = {
    "orchestrateur-style",
    "analyste-consignes",
    "analyste-editorial",
    "redacteur-style",
    "controle-qualite",
    "mise-en-page-word",
}
SUBAGENTS = CUSTOM - {"orchestrateur-style"}


def verify_v2(repo):
    from vibe.acp.utils import build_mode_state
    from vibe.core.agents.manager import AgentManager
    from vibe.core.agents.models import AgentType
    from vibe.core.config import VibeConfig
    from vibe.core.config.harness_files import init_harness_files_manager
    from vibe.core.trusted_folders import trusted_folders_manager

    trusted_folders_manager.trust_for_session(repo)
    init_harness_files_manager("user", "project")
    config = VibeConfig.load()
    manager = AgentManager(lambda: config, initial_agent="orchestrateur-style")
    available = manager.available_agents
    assert CUSTOM <= available.keys(), sorted(available)
    assert manager.active_profile.agent_type == AgentType.AGENT
    assert manager.active_profile.display_name == "Orchestrateur de style rédactionnel"
    assert "Workflow obligatoire" in manager.config.system_prompt
    assert "mise-en-page-word" in manager.config.system_prompt

    project_agents = (repo / ".vibe" / "agents").resolve()
    search_paths = [path.resolve() for path in manager._search_paths]
    assert project_agents in search_paths, search_paths

    primary = sorted(
        name for name in CUSTOM
        if available[name].agent_type == AgentType.AGENT
    )
    subagents = sorted(
        name for name in CUSTOM
        if available[name].agent_type == AgentType.SUBAGENT
    )
    assert primary == ["orchestrateur-style"]
    assert subagents == sorted(SUBAGENTS)

    modes, _ = build_mode_state(list(available.values()), "orchestrateur-style")
    mode_ids = {mode.id for mode in modes.available_modes}
    assert "orchestrateur-style" in mode_ids
    assert not SUBAGENTS.intersection(mode_ids)

    for name in sorted(SUBAGENTS):
        submanager = AgentManager(
            lambda: config,
            initial_agent=name,
            allow_subagent=True,
        )
        prompt = submanager.config.system_prompt
        assert "## Objectif" in prompt, name
        assert "## Sources autorisées" in prompt, name

    return {
        "status": "OK",
        "version": importlib.metadata.version("mistral-vibe"),
        "discovery": "project",
        "project_agents": str(project_agents),
        "search_paths": [str(path) for path in search_paths],
        "custom_primary": primary,
        "custom_subagents": subagents,
        "agent_picker": sorted(mode_ids),
        "prompts_loaded": sorted(CUSTOM),
        "config_issue_count": 0,
        "user_profiles_required": False,
    }


async def verify_v3(repo):
    from vibe.acp.utils import build_agent_config
    from vibe.app_server.models import AgentSummary
    from vibe.core.agents.manager import AgentManager
    from vibe.core.agents.models import AgentType
    from vibe.core.config.default_orchestrator import build_default_orchestrator
    from vibe.core.config.harness_files import init_harness_files_manager
    from vibe.core.prompts import load_system_prompt
    from vibe.core.trusted_folders import trusted_folders_manager

    trusted_folders_manager.trust_for_session(repo)
    init_harness_files_manager("user", "project")
    orchestrator = await build_default_orchestrator()
    manager = AgentManager(orchestrator, initial_agent="orchestrateur-style")
    available = manager.available_agents
    assert CUSTOM <= available.keys(), sorted(available)
    assert not manager.load_failures, manager.load_failures
    assert manager.active_agent.name == "orchestrateur-style"
    assert manager.active_agent.agent_type == AgentType.AGENT
    assert manager.active_agent.display_name == "Orchestrateur de style rédactionnel"
    assert "Workflow obligatoire" in manager.config.system_prompt
    assert "mise-en-page-word" in manager.config.system_prompt

    project_agents = (repo / ".vibe" / "agents").resolve()
    search_paths = [path.resolve() for path in manager._registry.search_paths]
    assert project_agents in search_paths, search_paths

    primary = sorted(
        profile.name for profile in manager.primary_agents()
        if profile.name in CUSTOM
    )
    subagents = sorted(
        profile.name for profile in manager.get_subagents()
        if profile.name in CUSTOM
    )
    assert primary == ["orchestrateur-style"]
    assert subagents == sorted(SUBAGENTS)

    summaries = [
        AgentSummary(
            name=profile.name,
            display_name=profile.display_name,
            description=profile.description,
            agent_type=profile.agent_type,
        )
        for profile in available.values()
    ]
    active = next(summary for summary in summaries if summary.name == "orchestrateur-style")
    picker = build_agent_config(summaries, active)
    assert picker is not None
    picker_ids = {option.value for option in picker.options}
    assert "orchestrateur-style" in picker_ids
    assert not SUBAGENTS.intersection(picker_ids)

    for name in sorted(CUSTOM):
        profile = available[name]
        assert profile.config_error is None, (name, profile.config_error)
        prompt = load_system_prompt(profile.overrides["system_prompt_id"])
        assert "## Objectif" in prompt, name
        if name in SUBAGENTS:
            assert "## Sources autorisées" in prompt, name

    issues = [issue.message for issue in manager.agent_file_issues]
    return {
        "status": "OK",
        "version": importlib.metadata.version("mistral-vibe"),
        "discovery": "project",
        "project_agents": str(project_agents),
        "search_paths": [str(path) for path in search_paths],
        "custom_primary": primary,
        "custom_subagents": subagents,
        "agent_picker": sorted(picker_ids),
        "prompts_loaded": sorted(CUSTOM),
        "config_issue_count": len(issues),
        "config_issues": issues,
        "user_profiles_required": False,
    }


def main():
    repo = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="vibe-project-config-") as temporary:
        home = Path(temporary)
        os.environ["HOME"] = str(home)
        os.environ["USERPROFILE"] = str(home)
        os.environ["VIBE_HOME"] = str(home / ".vibe")
        os.chdir(repo)
        major = int(importlib.metadata.version("mistral-vibe").split(".")[0])
        result = asyncio.run(verify_v3(repo)) if major >= 3 else verify_v2(repo)
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
