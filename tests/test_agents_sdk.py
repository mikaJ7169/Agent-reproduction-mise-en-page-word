import asyncio
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

os.environ["AGENTS_SDK_TELEMETRY_ENABLED"] = "0"
os.environ["AGENTS_SDK_STUDIO_TRACING_ENABLED"] = "0"

from mistralai import agents

import main


class LocalSandbox:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.workspace = str(root)

    async def read_file(self, path: str, *, max_bytes: int = 1024 * 1024) -> bytes:
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        data = candidate.read_bytes()
        if len(data) > max_bytes:
            raise ValueError("Fichier trop volumineux")
        return data

    async def execute(
        self,
        command: str,
        *,
        cwd: str | None = None,
        timeout_seconds: int | None = None,
        env: dict[str, str] | None = None,
    ) -> agents.SandboxExecutionResult:
        process = await asyncio.create_subprocess_shell(
            command,
            cwd=cwd or self.root,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout_seconds or 60)
        return agents.SandboxExecutionResult(
            process.returncode,
            stdout.decode("utf-8"),
            stderr.decode("utf-8"),
        )


def local_context(root: Path) -> agents.ToolCallbackContext:
    return agents.ToolCallbackContext(
        session=agents.CallbackSession(id="test-session", turn_id="test-turn"),
        sandbox=LocalSandbox(root),
        tool_call_id="test-call",
    )


class RoutingModel:
    def __init__(self, config_name: str) -> None:
        self.root = agents.testing.ScriptedModel(
            [
                agents.testing.run_typescript(
                    "return await tools.agents.spawn({"
                    "name: 'mission-test', "
                    f"config_name: '{config_name}', "
                    "message: 'Mission fictionnelle de test'});"
                ),
                agents.testing.reply("Réponse racine intermédiaire."),
                agents.testing.reply("Délégation confirmée."),
            ]
        )
        self.child = agents.testing.ScriptedModel([agents.testing.reply("Réponse du sous-agent.")])
        self.child_calls = 0

    def __deepcopy__(self, memo: dict[int, object]) -> "RoutingModel":
        memo[id(self)] = self
        return self

    def complete(self, request: object) -> object:
        if any(tool.function.name == "run_typescript" for tool in request.tools):
            return self.root.complete(request)
        self.child_calls += 1
        return self.child.complete(request)


class ConfigurationTests(unittest.TestCase):
    def test_managed_configuration_and_subagents(self) -> None:
        agent = main.build_agent()
        harness = agent._resolve_harness(None)
        self.assertEqual(agent.name, "orchestrateur-style")
        self.assertIsInstance(harness.sandbox, agents.MistralSandbox)
        self.assertEqual(harness.sandbox.access, "none")
        self.assertEqual(harness.sandbox.network.mode, "none")
        self.assertTrue(harness.file_uploads)
        self.assertEqual(harness.connectors, ())
        self.assertEqual(harness.mcps, {})
        self.assertEqual(
            {tool.name for tool in harness.tools},
            {"list_documents", "read_document", "extract_docx", "write_output"},
        )
        self.assertEqual(agent.permission_mode, "auto")
        self.assertEqual(agent.permission_policy.default, "deny")
        self.assertEqual(
            [subagent.name for subagent in agent.subagents],
            [
                "analyste-consignes",
                "analyste-editorial",
                "redacteur-style",
                "controle-qualite",
                "mise-en-page-word",
            ],
        )
        for subagent in agent.subagents:
            with self.subTest(subagent=subagent.name):
                self.assertEqual(subagent.tools, ())
                self.assertEqual(subagent.sandbox_access, "none")
                self.assertEqual(subagent.connectors, ())
                self.assertEqual(subagent.mcps, {})
                self.assertEqual(subagent.subagents, ())
                self.assertFalse(subagent.builtins.subagents)
                self.assertFalse(subagent.builtins.programmatic_tool_calling)
                self.assertIn("Adaptation obligatoire à l’exécution Agents SDK", subagent.instructions)


class DocumentToolTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_list_and_scoped_write(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "sources").mkdir()
            (root / "sources" / "consignes.md").write_text("Consigne accentuée\nDeuxième ligne\n", encoding="utf-8")
            ctx = local_context(root)

            read = await main.read_document(ctx, path="sources/consignes.md", offset=9, limit=20)
            self.assertIn("accentuée", read.content)
            self.assertEqual(read.offset, 9)

            content = "é\n" * 40000
            written = await main.write_output(ctx, path="sortie/rapport/document-final.md", content=content)
            self.assertEqual(written.bytes_written, len(content.encode("utf-8")))
            self.assertGreaterEqual(written.chunks, 2)
            target = root / "sortie" / "rapport" / "document-final.md"
            self.assertEqual(target.read_text(encoding="utf-8"), content)

            listed = await main.list_documents(ctx, path="sortie")
            self.assertEqual(listed.files, ["sortie/rapport/document-final.md"])
            self.assertFalse(listed.truncated)

            for path in ("/etc/passwd", "sources/../main.py", "sortie/../../etc/passwd", "main.py"):
                with self.subTest(read_path=path), self.assertRaises(agents.ToolError):
                    await main.read_document(ctx, path=path)
            for path in ("sources/interdit.md", "/workspace/sortie/interdit.md", "sortie/../sources/interdit.md", "sortie/"):
                with self.subTest(write_path=path), self.assertRaises(agents.ToolError):
                    await main.write_output(ctx, path=path, content="interdit")
            self.assertFalse((root / "sources" / "interdit.md").exists())

    async def test_docx_text_and_layout_xml_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "sources").mkdir()
            document_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>
<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr><w:r><w:t>Titre du rapport</w:t></w:r></w:p>
<w:p><w:r><w:t>Texte accentué</w:t></w:r></w:p>
</w:body></w:document>"""
            styles_xml = """<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:style w:styleId="Title"><w:name w:val="Title"/></w:style></w:styles>"""
            path = root / "sources" / "reference.docx"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", document_xml)
                archive.writestr("word/styles.xml", styles_xml)
                archive.writestr("word/header1.xml", "<w:hdr xmlns:w=\"http://schemas.openxmlformats.org/wordprocessingml/2006/main\"/>")
            ctx = local_context(root)

            text = await main.extract_docx(ctx, path="sources/reference.docx", part="text")
            self.assertEqual(text.content, "Titre du rapport\nTexte accentué")
            styles = await main.extract_docx(ctx, path="sources/reference.docx", part="styles_xml")
            self.assertIn('w:styleId="Title"', styles.content)
            headers = await main.extract_docx(ctx, path="sources/reference.docx", part="headers_footers")
            self.assertIn("word/header1.xml", headers.content)

            (root / "sources" / "invalide.docx").write_text("pas un DOCX", encoding="utf-8")
            with self.assertRaises(agents.ToolError):
                await main.extract_docx(ctx, path="sources/invalide.docx")


class ScriptedModelTests(unittest.IsolatedAsyncioTestCase):
    async def test_agent_loop_without_external_model(self) -> None:
        scripted = agents.testing.ScriptedModel(
            [agents.testing.reply("Test OK : boucle Agents SDK fonctionnelle.")]
        )
        agent = main.build_agent(
            environment=agents.NoSandbox(),
            enable_file_uploads=False,
        ).override(model=scripted)
        state = await agent.run("Test interne, réponds simplement.")
        self.assertIsInstance(state, agents.Completed, state)
        self.assertIn("OK", state.text)
        scripted.assert_consumed()

    async def test_every_subagent_can_be_spawned_without_external_model(self) -> None:
        for config_name in main.SUBAGENT_DESCRIPTIONS:
            with self.subTest(subagent=config_name):
                model = RoutingModel(config_name)
                agent = main.build_agent(
                    environment=agents.NoSandbox(),
                    enable_file_uploads=False,
                ).override(model=model)
                state = await agent.run("Exécute la mission fictionnelle déléguée.")
                self.assertIsInstance(state, agents.Completed, state)
                self.assertEqual(state.text, "Délégation confirmée.")
                session = agent.session(state.session_id)
                children = await session.subagents()
                self.assertEqual(len(children), 1)
                self.assertEqual(model.child_calls, 1)
                model.root.assert_consumed()
                model.child.assert_consumed()
                await session.cancel()


if __name__ == "__main__":
    unittest.main()
