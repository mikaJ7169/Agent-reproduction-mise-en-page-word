# Orchestrateur de style et de mise en page Word — Vibe 2.9.4 et 3.2.9

## Contenu du dépôt

- `.vibe/agents/orchestrateur-style.toml` : agent principal utilisateur.
- `.vibe/agents/analyste-consignes.toml` : extraction des règles explicites.
- `.vibe/agents/analyste-editorial.toml` : analyse de votre manière d’écrire.
- `.vibe/agents/redacteur-style.toml` : rédaction et correction dans ce style.
- `.vibe/agents/controle-qualite.toml` : contrôle du fond, du style et de la présentation.
- `.vibe/agents/mise-en-page-word.toml` : analyse et reproduction de la mise en page Word.
- `.vibe/prompts/` : les six prompts système associés.
- `tests/` : fixtures fictionnelles et vérifications.

La reproduction de votre manière d’écrire et la reproduction de la mise en page sont confiées à des sous-agents distincts.

## Ouvrir les agents dans ce projet

1. Ouvrez ce dépôt comme projet local dans **Vibe Desktop → Code** et approuvez son dossier de confiance. Sans approbation, Vibe ne charge pas sa configuration `.vibe/`.
2. Démarrez une **nouvelle session** après avoir ajouté ou modifié les fichiers ; une session existante conserve sa configuration initiale.
3. Dans le sélecteur d’agent de la session, choisissez **Orchestrateur de style rédactionnel**.

Dans le CLI :

```bash
vibe --agent orchestrateur-style --workdir /chemin/vers/Agent-reproduction-mise-en-page-word
```

Ou, pendant une session interactive, utilisez `/agent` puis `/agent orchestrateur-style` avec les versions de Vibe qui proposent cette commande.

Les cinq autres profils sont des `subagent` : ils sont disponibles pour la délégation, mais **ne doivent pas apparaître comme agents sélectionnables**. Les fichiers de ce dépôt configurent les sessions Code ; ils ne créent pas, à eux seuls, une entrée dans un catalogue Chat ou Studio distinct tel que « Agents — Aperçu ».

## Installation au niveau utilisateur

Cette étape est facultative si vous ouvrez directement le projet approuvé. Elle rend les agents disponibles dans tous vos projets.

### Linux/macOS

```bash
mkdir -p "$HOME/.vibe/agents" "$HOME/.vibe/prompts" "$HOME/.vibe/orchestrateur-style/sources" "$HOME/.vibe/orchestrateur-style/sortie"
cp .vibe/agents/*.toml "$HOME/.vibe/agents/"
cp .vibe/prompts/*.md "$HOME/.vibe/prompts/"
cp -R tests "$HOME/.vibe/orchestrateur-style/"
```

### Windows PowerShell

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.vibe\agents", "$env:USERPROFILE\.vibe\prompts", "$env:USERPROFILE\.vibe\orchestrateur-style\sources", "$env:USERPROFILE\.vibe\orchestrateur-style\sortie"
Copy-Item .\.vibe\agents\*.toml "$env:USERPROFILE\.vibe\agents\" -Force
Copy-Item .\.vibe\prompts\*.md "$env:USERPROFILE\.vibe\prompts\" -Force
Copy-Item .\tests "$env:USERPROFILE\.vibe\orchestrateur-style\" -Recurse -Force
```

Redémarrez ensuite complètement Vibe Desktop et ouvrez une nouvelle session. Aucun `config.toml` global n’est requis ni modifié par ces copies.

## Sources par défaut

```text
~/.vibe/orchestrateur-style/sources/consignes.md
~/.vibe/orchestrateur-style/sources/ancien-rapport.md
~/.vibe/orchestrateur-style/sources/nouveau-document.md
~/.vibe/orchestrateur-style/sources/reference-mise-en-page.docx
```

La référence Word est facultative pour un document de style seul. Elle est indispensable lorsque l’utilisateur demande une reproduction de mise en page. Une extraction texte ou XML peut être fournie à la place du DOCX.

Le dossier de sortie par défaut est `~/.vibe/orchestrateur-style/sortie/`.

## Livrables

Par défaut :
- `document-final.md` ;
- `rapport-production.md`.

Lorsqu’un livrable Word est demandé :
- `specification-mise-en-page-word.md` ;
- le document balisé ou `document-final.rtf` retourné par le sous-agent Word ;
- `document-final.docx` seulement après une conversion locale réelle avec les outils disponibles et autorisés.

Un Markdown ou un RTF ne doit jamais être renommé en DOCX. Les propriétés non reproduites et les écarts de format sont consignés dans le rapport.

## Permissions

- La lecture est automatique dans le répertoire de travail, dans `sources/` et, pour l’orchestrateur, dans `sortie/` sous `~/.vibe/orchestrateur-style/`.
- Une lecture ailleurs demande une autorisation.
- `write_file` et `search_replace` sont automatiques seulement dans `sortie/` et refusés dans les sources par défaut.
- Les cinq délégations nommées sont automatiques. Toute autre délégation est refusée.
- Les sous-agents ont uniquement `read_file` et `grep` : pas de shell, écriture, suppression, réseau, délégation ou question utilisateur.
- L’orchestrateur n’a aucun outil web. Son shell est soumis à approbation.
- `bypass_tool_permissions = false` dans les six profils testés avec Vibe 2.9.4.

Les clés et permissions diffèrent dans Vibe 3.2.9. La découverte de l’orchestrateur et des cinq sous-agents y est vérifiée, mais 15 avertissements signalent que d’anciennes clés de permission 2.9.4 sont ignorées. L’automatisation fine des lectures, écritures et délégations n’est donc validée qu’avec 2.9.4 ; sous 3.2.9, des approbations supplémentaires peuvent être demandées et `task`/`search_replace` sont remplacés par les mécanismes actuels. Ne désactivez pas ces avertissements sans adapter les profils à votre version.

## Formats Word

Dans Vibe 2.9.4, `read_file` lit du texte. L’orchestrateur doit donc extraire un DOCX binaire avant de transmettre son contenu au sous-agent Word ; cette extraction shell demande une approbation. Le sous-agent retourne une spécification mesurable, un document balisé et, si possible, du RTF texte compatible Word. Une conversion DOCX nécessite un outil local séparé et ne doit pas être simulée.

## Vérifications

Après installation utilisateur, avec un environnement Python contenant Vibe 2.9.4 et des dépendances compatibles :

```bash
python "$HOME/.vibe/orchestrateur-style/tests/verify_installation.py"
```

Depuis la racine du dépôt, le test de découverte projet est :

```bash
python tests/verify_project_config.py
```

Ce second test utilise un répertoire temporaire, détecte la version installée et vérifie que les six profils sont découverts depuis `.vibe/agents/` après approbation du projet pour la session de test. Résultats effectivement obtenus :

- Vibe 2.9.4 : `status: OK`, orchestrateur dans le sélecteur, cinq sous-agents, six prompts, aucun avertissement.
- Vibe 3.2.9 : `status: OK`, sélecteur ACP contenant `default` et `orchestrateur-style`, cinq sous-agents et six prompts ; 15 avertissements de clés de permission héritées de 2.9.4 sont journalisés par le test.

Ces tests prouvent la découverte et la sélection de l’orchestrateur, pas le déroulement complet du workflow avec API sous 3.2.9.

## Tests fictionnels

- `tests/mission-test.md` : chaîne de style rédactionnel.
- `tests/mission-test-word.md` : chaîne de style avec analyse et application d’une référence de mise en page.
- `tests/fixtures/reference-mise-en-page.txt` : extraction Word fictionnelle utilisée par le second scénario.

Les tests avec API sont distincts de la vérification statique afin de ne pas confondre chargement de la configuration et consommation du modèle.
