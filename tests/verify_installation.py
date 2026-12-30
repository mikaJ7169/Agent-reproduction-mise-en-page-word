import json
import os
from pathlib import Path
import tomllib

from vibe.acp.utils import build_mode_state
from vibe.core.agents.manager import AgentManager
from vibe.core.agents.models import AgentType
from vibe.core.config import VibeConfig
from vibe.core.config.harness_files import init_harness_files_manager
from vibe.core.tools.manager import ToolManager

CUSTOM = {
    "orchestrateur-style",
    "analyste-consignes",
    "analyste-editorial",
    "redacteur-style",
    "controle-qualite",
    "mise-en-page-word",
}
SUBAGENTS = CUSTOM - {"orchestrateur-style"}
HOME = Path.home()
BASE = HOME / ".vibe" / "orchestrateur-style"


def effective(tool, raw_args):
    args_model, _ = tool._get_tool_args_results()
    args = args_model.model_validate(raw_args)
    context = tool.resolve_permission(args)
    if context is not None:
        return context.permission.value
    return tool.config.permission.value


def build_manager(config, name, allow_subagent=False):
    return AgentManager(
        lambda: config,
        initial_agent=name,
        allow_subagent=allow_subagent,
    )


def main():
    os.chdir(BASE / "tests")
    for path in sorted((HOME / ".vibe" / "agents").glob("*.toml")):
        with path.open("rb") as handle:
            tomllib.load(handle)

    init_harness_files_manager("user", "project")
    config = VibeConfig.load()
    manager = build_manager(config, "orchestrateur-style")
    available = manager.available_agents
    assert CUSTOM <= available.keys(), sorted(available)
    assert manager.active_profile.display_name == "Orchestrateur de style rédactionnel"
    assert manager.active_profile.agent_type == AgentType.AGENT
    assert config.bypass_tool_permissions is False
    assert manager.config.bypass_tool_permissions is False
    assert "Workflow obligatoire" in manager.config.system_prompt
    assert "mise-en-page-word" in manager.config.system_prompt

    custom_primary = sorted(
        name for name in CUSTOM
        if available[name].agent_type == AgentType.AGENT
    )
    custom_subagents = sorted(
        name for name in CUSTOM
        if available[name].agent_type == AgentType.SUBAGENT
    )
    assert custom_primary == ["orchestrateur-style"]
    assert custom_subagents == sorted(SUBAGENTS)
    assert "orchestrateur-style" in manager.get_agent_order()
    assert not SUBAGENTS.intersection(manager.get_agent_order())
    assert SUBAGENTS <= {agent.name for agent in manager.get_subagents()}

    for name in SUBAGENTS:
        try:
            build_manager(config, name)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{name} peut être sélectionné comme agent principal")

    modes, mode_config = build_mode_state(
        list(available.values()), "orchestrateur-style"
    )
    mode_ids = {mode.id for mode in modes.available_modes}
    assert "orchestrateur-style" in mode_ids
    assert not SUBAGENTS.intersection(mode_ids)
    assert mode_config.current_value == "orchestrateur-style"

    main_tools = ToolManager(lambda: manager.config, defer_mcp=True)
    main_tool_names = set(main_tools.available_tools)
    expected_main = {
        "read_file", "grep", "write_file", "search_replace",
        "task", "todo", "ask_user_question", "bash",
    }
    assert main_tool_names == expected_main, sorted(main_tool_names)
    assert not {"webfetch", "websearch"}.intersection(main_tool_names)

    read_file = main_tools.get("read_file")
    write_file = main_tools.get("write_file")
    search_replace = main_tools.get("search_replace")
    task = main_tools.get("task")
    bash = main_tools.get("bash")
    default_source = str(BASE / "sources" / "consignes.md")
    default_output = str(BASE / "sortie" / "document-final.md")
    fixture = str(BASE / "tests" / "fixtures" / "consignes.md")
    permission_results = {
        "lecture_source_defaut": effective(read_file, {"path": default_source}),
        "lecture_dans_workdir": effective(read_file, {"path": fixture}),
        "lecture_sortie": effective(read_file, {"path": default_output}),
        "lecture_hors_perimetre": effective(read_file, {"path": "/tmp/hors-perimetre.md"}),
        "ecriture_sortie": effective(write_file, {"path": default_output, "content": "test"}),
        "ecriture_source": effective(write_file, {"path": default_source, "content": "test"}),
        "ecriture_autre": effective(write_file, {"path": str(BASE / "tests" / "interdit.md"), "content": "test"}),
        "remplacement_sortie": effective(search_replace, {"file_path": default_output, "content": "test"}),
        "delegation_autorisee": effective(task, {"agent": "analyste-consignes", "task": "test"}),
        "delegation_word": effective(task, {"agent": "mise-en-page-word", "task": "test"}),
        "delegation_interdite": effective(task, {"agent": "explore", "task": "test"}),
        "shell_courant": effective(bash, {"command": "ls"}),
        "suppression": effective(bash, {"command": "rm /tmp/interdit"}),
    }
    assert permission_results == {
        "lecture_source_defaut": "always",
        "lecture_dans_workdir": "always",
        "lecture_sortie": "always",
        "lecture_hors_perimetre": "ask",
        "ecriture_sortie": "always",
        "ecriture_source": "never",
        "ecriture_autre": "ask",
        "remplacement_sortie": "always",
        "delegation_autorisee": "always",
        "delegation_word": "always",
        "delegation_interdite": "never",
        "shell_courant": "ask",
        "suppression": "never",
    }, permission_results

    subagent_tools = {}
    for name in sorted(SUBAGENTS):
        submanager = build_manager(config, name, allow_subagent=True)
        assert submanager.config.bypass_tool_permissions is False
        prompt = submanager.config.system_prompt
        assert "## Objectif" in prompt
        assert "## Sources autorisées" in prompt
        assert "## Limites" in prompt
        if name == "mise-en-page-word":
            assert "mode application" in prompt
            assert "RTF" in prompt
        tools = ToolManager(lambda: submanager.config, defer_mcp=True)
        names = set(tools.available_tools)
        assert names == {"read_file", "grep"}, (name, sorted(names))
        subagent_tools[name] = sorted(names)

    result = {
        "status": "OK",
        "custom_primary": custom_primary,
        "custom_subagents": custom_subagents,
        "acp_mode_ids": sorted(mode_ids),
        "main_tools": sorted(main_tool_names),
        "subagent_tools": subagent_tools,
        "permissions": permission_results,
        "prompts_loaded": sorted(CUSTOM),
        "global_config_required": False,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
