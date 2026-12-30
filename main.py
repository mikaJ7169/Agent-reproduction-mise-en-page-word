import asyncio
import base64
import io
import json
import shlex
import zipfile
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal
from xml.etree import ElementTree

from pydantic import BaseModel, Field
from mistralai import agents

PROJECT_DIR = Path(__file__).resolve().parent
MAX_SOURCE_BYTES = 100 * 1024 * 1024
WRITE_CHUNK_BYTES = 48 * 1024

SDK_ROOT_INSTRUCTIONS = """

## Adaptation obligatoire à l’exécution Agents SDK managée

Cette annexe remplace toute mention contradictoire des sections précédentes pour cette exécution.

- Les chemins `~/.vibe/...` décrivent uniquement les profils Vibe Code locaux. Dans cette session managée, utilise les chemins des pièces jointes matérialisées avec `materialize_resource`, généralement sous `/session-uploads/`, ou les fichiers locaux explicitement désignés sous `sources/`.
- Le dossier de sortie est toujours `sortie/` dans l’espace de travail. Pour respecter un dossier demandé par l’utilisateur, utilise un sous-dossier réversible comme `sortie/mon-document/` et consigne ce choix.
- Tes seuls outils de documents sont `list_documents`, `read_document`, `extract_docx`, `write_output` et `materialize_resource`. N’essaie pas d’appeler `read_file`, `write_file`, `edit`, `bash` ou un outil réseau : ils ne sont pas disponibles.
- `read_document` et `extract_docx` lisent sans modifier. `write_output` accepte uniquement un chemin relatif commençant par `sortie/`. Il crée les dossiers nécessaires, écrit en UTF-8 et ne supprime rien.
- Pour un DOCX, appelle `extract_docx` avec successivement les parties `text`, `document_xml`, `styles_xml`, `numbering_xml` et `headers_footers` nécessaires. Transmets les extraits utiles dans la mission du sous-agent Word. L’offset et la limite permettent de lire une longue extraction par morceaux.
- Remplace tout appel `task` par `agents.spawn` avec `config_name` égal au nom exact du sous-agent et un `name` unique. Attends le résultat de chaque délégation nécessaire avant de passer à l’étape suivante. Lance les analyses indépendantes dans le même tour pour les exécuter en parallèle.
- Les sous-agents n’ont aucun outil, aucun accès au sandbox et aucun shell. Ils ne peuvent donc pas lire un chemin eux-mêmes : copie dans leur message de mission tout le contenu source nécessaire, ou des extraits suffisants et localisés. Leur retour texte structuré est ta seule source de leur travail.
- N’invente pas l’existence d’un fichier. Si une source indispensable ne peut pas être matérialisée ou lue, applique la règle de blocage groupé.
- Cette version ne fournit pas de convertisseur DOCX. Produis `document-final.md`, `rapport-production.md` et, lorsque demandé, `specification-mise-en-page-word.md` et `document-final.rtf`. Ne déclare jamais qu’un DOCX a été produit. Indique clairement cette limite dans le rapport si un DOCX était attendu.
- Relis chaque livrable avec `read_document` après `write_output`. Termine avec les chemins relatifs dans `sortie/`, le nombre de boucles et le verdict du contrôle final.
"""

SDK_SUBAGENT_INSTRUCTIONS = """

## Adaptation obligatoire à l’exécution Agents SDK managée

Cette annexe remplace toute mention contradictoire des sections précédentes pour cette exécution.

- Tu n’as aucun outil, aucun accès au sandbox, aucun shell, aucun réseau et aucune délégation. N’essaie pas d’appeler `read_file`, `grep`, `bash` ou `agents.spawn`.
- L’orchestrateur copie dans ta mission tout le contenu nécessaire. Travaille uniquement à partir de ce message et des éléments qu’il désigne comme inclus. Ne prétends jamais avoir lu un fichier toi-même.
- Si le contenu indispensable n’est pas inclus, retourne un blocage structuré à l’orchestrateur ; ne contacte pas l’utilisateur.
- Retourne uniquement ton livrable texte structuré à l’orchestrateur. Lui seul écrit les fichiers dans `sortie/`.
"""

SUBAGENT_DESCRIPTIONS = {
    "analyste-consignes": "Extrait uniquement les règles explicites du document de consignes, avec catégorie, caractère, preuve et critère de vérification.",
    "analyste-editorial": "Analyse l’ancien rapport et construit un guide de style étayé, nuancé par certitude et récurrence.",
    "redacteur-style": "Propose le plan puis rédige ou corrige le document complet, fidèlement aux sources et au style validé.",
    "controle-qualite": "Contrôle le fond, les consignes, le style et la présentation ; classe les गैर-conformités sans réécrire le document.",
    "mise-en-page-word": "Analyse une extraction Word et applique sa mise en page au brouillon sans modifier le fond ni le style rédactionnel.",
}


class DocumentListResult(BaseModel):
    path: str
    files: list[str]
    truncated: bool


class DocumentReadResult(BaseModel):
    path: str
    offset: int
    limit: int
    total_characters: int
    truncated: bool
    content: str


class DocxExtractionResult(BaseModel):
    path: str
    part: str
    offset: int
    limit: int
    total_characters: int
    truncated: bool
    content: str


class OutputWriteResult(BaseModel):
    path: str
    bytes_written: int
    chunks: int


def load_prompt(name: str) -> str:
    return (PROJECT_DIR / ".vibe" / "prompts" / f"{name}.md").read_text(encoding="utf-8")


def _path_parts(path: str) -> tuple[str, PurePosixPath]:
    cleaned = path.strip()
    if not cleaned or "\x00" in cleaned or "\\" in cleaned:
        raise agents.ToolError("Chemin invalide : utilise un chemin POSIX non vide, sans barre oblique inverse.")
    parsed = PurePosixPath(cleaned)
    if ".." in parsed.parts:
        raise agents.ToolError("Chemin refusé : les segments `..` sont interdits.")
    return cleaned, parsed


def _validate_read_path(path: str, *, directory: bool = False) -> str:
    cleaned, parsed = _path_parts(path)
    relative_roots = {"sources", "sortie"} if directory else set()
    absolute_roots = {"/session-uploads", "/workspace/sources", "/workspace/sortie"} if directory else set()
    relative_ok = cleaned in relative_roots or cleaned.startswith(("sources/", "sortie/"))
    absolute_ok = cleaned in absolute_roots or cleaned.startswith(
        ("/session-uploads/", "/workspace/sources/", "/workspace/sortie/")
    )
    if parsed.is_absolute():
        if not absolute_ok:
            raise agents.ToolError(
                "Lecture refusée : utilise une pièce jointe sous `/session-uploads/`, une source sous `sources/` "
                "ou un livrable sous `sortie/`."
            )
    elif not relative_ok:
        raise agents.ToolError("Lecture refusée : seuls `sources/` et `sortie/` sont accessibles en chemin relatif.")
    return cleaned


def _validate_output_path(path: str) -> str:
    cleaned, parsed = _path_parts(path)
    if parsed.is_absolute() or not cleaned.startswith("sortie/") or cleaned == "sortie/":
        raise agents.ToolError("Écriture refusée : donne un chemin relatif de fichier commençant par `sortie/`.")
    return cleaned


async def _execute_python(ctx: agents.ToolCallbackContext, script: str, arguments: list[str]) -> str:
    command = " ".join(["python", "-c", shlex.quote(script), *(shlex.quote(arg) for arg in arguments)])
    result = await ctx.sandbox.execute(command, timeout_seconds=60)
    if result.exit_code != 0:
        detail = result.stderr.strip() or result.stdout.strip() or f"code {result.exit_code}"
        raise agents.ToolError(f"Opération de document refusée ou impossible : {detail[:4000]}")
    return result.stdout


@agents.tool(model_access="direct")
async def list_documents(
    ctx: agents.ToolCallbackContext,
    /,
    path: Annotated[str, Field(description="Dossier `sources`, `sortie` ou `/session-uploads` à inventorier.")] = "sources",
) -> DocumentListResult:
    """Liste en lecture seule les fichiers d’un dossier de sources, de sorties ou de pièces jointes."""
    cleaned = _validate_read_path(path, directory=True)
    script = """import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
if not root.is_absolute():
    root = pathlib.Path.cwd() / root
if not root.is_dir():
    raise SystemExit(f\"Dossier absent ou illisible : {sys.argv[1]}\")
files = sorted(p for p in root.rglob(\"*\") if p.is_file())
display = [str(pathlib.Path(sys.argv[1]) / p.relative_to(root)) for p in files[:201]]
print(json.dumps({\"files\": display, \"truncated\": len(files) > 200}, ensure_ascii=False))
"""
    output = await _execute_python(ctx, script, [cleaned])
    try:
        payload = json.loads(output)
        return DocumentListResult(path=cleaned, files=payload["files"], truncated=payload["truncated"])
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise agents.ToolError("L’inventaire du dossier a produit un résultat illisible.") from error


@agents.tool(model_access="direct")
async def read_document(
    ctx: agents.ToolCallbackContext,
    /,
    path: Annotated[str, Field(description="Chemin d’une source ou d’un livrable autorisé.")],
    offset: Annotated[int, Field(ge=0, description="Caractère de début, indexé à zéro.")] = 0,
    limit: Annotated[int, Field(ge=1, le=200000, description="Nombre maximal de caractères.")] = 50000,
) -> DocumentReadResult:
    """Lit un document texte UTF-8 sans le modifier, par plage de caractères."""
    cleaned = _validate_read_path(path)
    try:
        data = await ctx.sandbox.read_file(cleaned, max_bytes=MAX_SOURCE_BYTES)
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise agents.ToolError("Ce fichier n’est pas du texte UTF-8. Pour un DOCX, utilise `extract_docx`.") from error
    except FileNotFoundError as error:
        raise agents.ToolError(f"Document absent ou illisible : {cleaned}") from error
    content = text[offset : offset + limit]
    return DocumentReadResult(
        path=cleaned,
        offset=offset,
        limit=limit,
        total_characters=len(text),
        truncated=offset + len(content) < len(text),
        content=content,
    )


def _extract_docx_parts(data: bytes) -> dict[str, str]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        raise agents.ToolError("Le fichier n’est pas un DOCX valide : archive ZIP illisible.") from error
    with archive:
        names = set(archive.namelist())
        if "word/document.xml" not in names:
            raise agents.ToolError("DOCX invalide : `word/document.xml` est absent.")
        xml_parts = {
            name: archive.read(name).decode("utf-8")
            for name in ("word/document.xml", "word/styles.xml", "word/numbering.xml")
            if name in names
        }
        headers = [
            f"--- {name} ---\n{archive.read(name).decode('utf-8')}"
            for name in sorted(names)
            if name.startswith("word/header") or name.startswith("word/footer")
        ]
    root = ElementTree.fromstring(xml_parts["word/document.xml"])
    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs = []
    for paragraph in root.findall(".//w:p", namespace):
        text = "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
        if text.strip():
            paragraphs.append(text)
    return {
        "text": "\n".join(paragraphs),
        "document_xml": xml_parts["word/document.xml"],
        "styles_xml": xml_parts.get("word/styles.xml", "[ABSENT]"),
        "numbering_xml": xml_parts.get("word/numbering.xml", "[ABSENT]"),
        "headers_footers": "\n".join(headers) if headers else "[ABSENT]",
    }


@agents.tool(model_access="direct")
async def extract_docx(
    ctx: agents.ToolCallbackContext,
    /,
    path: Annotated[str, Field(description="Chemin du DOCX sous `/session-uploads/` ou `sources/`.")],
    part: Annotated[
        Literal["text", "document_xml", "styles_xml", "numbering_xml", "headers_footers"],
        Field(description="Contenu à extraire du DOCX."),
    ] = "text",
    offset: Annotated[int, Field(ge=0)] = 0,
    limit: Annotated[int, Field(ge=1, le=200000)] = 50000,
) -> DocxExtractionResult:
    """Extrait en lecture seule le texte et le XML de mise en page d’un DOCX, sans conversion ni écriture."""
    cleaned = _validate_read_path(path)
    try:
        data = await ctx.sandbox.read_file(cleaned, max_bytes=MAX_SOURCE_BYTES)
    except FileNotFoundError as error:
        raise agents.ToolError(f"DOCX absent ou illisible : {cleaned}") from error
    parts = _extract_docx_parts(data)
    text = parts[part]
    content = text[offset : offset + limit]
    return DocxExtractionResult(
        path=cleaned,
        part=part,
        offset=offset,
        limit=limit,
        total_characters=len(text),
        truncated=offset + len(content) < len(text),
        content=content,
    )


@agents.tool(model_access="direct")
async def write_output(
    ctx: agents.ToolCallbackContext,
    /,
    path: Annotated[str, Field(description="Chemin relatif du livrable, obligatoirement sous `sortie/`.")],
    content: Annotated[str, Field(description="Contenu UTF-8 complet à enregistrer.")],
) -> OutputWriteResult:
    """Écrit ou remplace un livrable UTF-8 uniquement sous `sortie/`, sans suppression ni écriture source."""
    cleaned = _validate_output_path(path)
    data = content.encode("utf-8")
    chunks = [data[index : index + WRITE_CHUNK_BYTES] for index in range(0, len(data), WRITE_CHUNK_BYTES)] or [b""]
    script = """import base64, pathlib, sys
root = (pathlib.Path.cwd() / \"sortie\").resolve()
target = (pathlib.Path.cwd() / sys.argv[1]).resolve()
target.relative_to(root)
target.parent.mkdir(parents=True, exist_ok=True)
with target.open(sys.argv[2]) as stream:
    stream.write(base64.b64decode(sys.argv[3]))
"""
    for index, chunk in enumerate(chunks):
        await _execute_python(
            ctx,
            script,
            [cleaned, "wb" if index == 0 else "ab", base64.b64encode(chunk).decode("ascii")],
        )
    return OutputWriteResult(path=cleaned, bytes_written=len(data), chunks=len(chunks))


def build_subagents() -> list[agents.Subagent]:
    return [
        agents.Subagent(
            name=name,
            description=description,
            instructions=load_prompt(name) + SDK_SUBAGENT_INSTRUCTIONS,
            max_iterations=80,
            auto_compact_threshold=50000,
            tools=[],
            hooks=[],
            mcps={},
            connectors=[],
            skills=[],
            subagents=[],
            builtins=agents.Builtins.none(),
            sandbox_access="none",
        )
        for name, description in SUBAGENT_DESCRIPTIONS.items()
    ]


def build_permission_policy() -> agents.PermissionPolicy:
    return agents.PermissionPolicy(
        default="deny",
        rules=(
            agents.PermissionRule(tools=("agents.*",), decision="allow"),
            agents.PermissionRule(tools=("client.*",), decision="allow"),
        ),
    )


def build_agent(
    *,
    environment: agents.Sandbox | None = None,
    enable_file_uploads: bool = True,
) -> agents.Agent:
    if environment is None:
        environment = agents.MistralSandbox(network=agents.Network.none(), access="none")
    if enable_file_uploads and not isinstance(environment, agents.MistralSandbox):
        raise ValueError("Les pièces jointes managées nécessitent un MistralSandbox.")
    return agents.Agent(
        model="mistral-5-flash",
        name="orchestrateur-style",
        description="Orchestrateur de style rédactionnel : analyse les consignes et votre style, rédige, contrôle et reproduit la mise en page Word avec cinq sous-agents.",
        instructions=load_prompt("orchestrateur-style") + SDK_ROOT_INSTRUCTIONS,
        max_iterations=300,
        auto_compact_threshold=60000,
        tools=[list_documents, read_document, extract_docx, write_output],
        builtins=agents.Builtins(
            skills=False,
            subagents=True,
            programmatic_tool_calling=True,
            background_processes=False,
        ),
        permission_mode="auto",
        permission_policy=build_permission_policy(),
        subagents=build_subagents(),
        subagent_policy=agents.SubagentPolicy(
            concurrent_child_turn_limit=5,
            max_depth=1,
            idle_message_starts="direct_children",
        ),
        environment=environment,
        connectors=[],
        mcps={},
        skills=[],
        hooks=[],
        file_uploads=enable_file_uploads,
    )


agent = build_agent()


async def main() -> None:
    session = await agent.start_session()
    print(f"Session {session.session_id} — Orchestrateur de style rédactionnel prêt.")
    print("Fournis les documents de référence, le nouveau document et le dossier de sortie souhaité.")
    while True:
        try:
            message = input("> ")
        except (EOFError, KeyboardInterrupt):
            break
        if not message.strip():
            continue
        state = await session.run(message)
        print(state.text)
    await session.cancel()


if __name__ == "__main__":
    asyncio.run(main())
