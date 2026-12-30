# Orchestrateur de style et de mise en page Word

## Agent managé pour Contexte → Agents

Le point d’entrée `main.py` définit l’agent Agents SDK `orchestrateur-style`, décrit comme **Orchestrateur de style rédactionnel**. C’est cette version managée — et non les seuls profils TOML — qui permet de l’afficher dans le catalogue **Vibe Desktop → Contexte → Agents**, comme `verification-site`.

L’orchestrateur est le seul agent principal du catalogue. Ses cinq spécialistes sont déclarés comme sous-agents de délégation, pas comme cinq cartes supplémentaires :

- `analyste-consignes` ;
- `analyste-editorial` ;
- `redacteur-style` ;
- `controle-qualite` ;
- `mise-en-page-word`.

Après confirmation du déploiement par l’assistant, la procédure utilisateur est uniquement graphique :

1. Ouvrir ou redémarrer Vibe Desktop et utiliser le même workspace Mistral que celui du déploiement.
2. Ouvrir **Contexte → Agents**.
3. Sélectionner la carte **`orchestrateur-style`** et démarrer une session.
4. Joindre les documents de consignes, l’ancien rapport, le nouveau document et, si souhaité, la référence Word. Indiquer le nom du sous-dossier de sortie souhaité.

Aucune commande `/agent`, aucun script PowerShell et aucune copie de profil ne sont nécessaires pour cette version managée. La présence effective de la carte doit être confirmée visuellement dans Vibe Desktop ; un chargement local ou une commande de déploiement ne suffit pas à le prouver.

### Périmètre d’exécution managé

- sandbox Mistral sans réseau, sans connecteur et sans outils shell ou fichiers génériques ;
- pièces jointes copiées en lecture seule par `materialize_resource` sous `/session-uploads/` ;
- outils dédiés `list_documents`, `read_document`, `extract_docx` et `write_output` ;
- lectures limitées à `/session-uploads/`, `sources/` et `sortie/` ;
- écritures UTF-8 limitées aux fichiers relatifs sous `sortie/`, avec refus des chemins absolus et des segments `..` ;
- aucune suppression ;
- sous-agents sans outil, sans accès au sandbox, sans shell, sans réseau et sans délégation : l’orchestrateur leur transmet le contenu nécessaire dans chaque mission ;
- extraction DOCX réelle en texte et XML (`document.xml`, styles, numérotation, en-têtes et pieds de page).

Cette version produit du Markdown, un rapport, une spécification de mise en page et éventuellement du RTF compatible Word. Elle ne contient pas de convertisseur DOCX : elle ne doit jamais renommer un Markdown ou un RTF en DOCX.

Fichiers de déploiement : `main.py`, `pyproject.toml`, `uv.lock`, `Dockerfile`, `.python-version` et `src/orchestrateur_style/`. Le déploiement managé construit le commit Git poussé, pas la copie de travail locale.

## Contenu du dépôt

- `main.py` : agent principal managé Agents SDK et outils de documents à périmètre contrôlé.
- `.vibe/agents/orchestrateur-style.toml` : agent principal utilisateur pour les sessions Vibe Code locales.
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

## Vérifications de la version Agents SDK

Commandes de maintenance, à exécuter depuis la racine du dépôt :

```bash
uv run agents info
uv run python -m unittest -v tests.test_agents_sdk
```

Résultats effectivement obtenus avec `mistralai-agents` 1.2.1 :

- `agents info` charge `orchestrateur-style`, ses quatre outils de documents, `materialize_resource` pour le déploiement et les cinq sous-agents sans outil ;
- cinq tests `unittest` passent ;
- la boucle de l’agent et la délégation de **chacun des cinq sous-agents** sont exercées avec `ScriptedModel`, sans appel à un modèle externe et avec télémétrie de test désactivée ;
- les refus de lecture hors périmètre, d’écriture hors `sortie/` et de traversée `..` sont testés ;
- une écriture de plus de 48 Kio est vérifiée après réassemblage, accents compris ;
- l’extraction du texte, des styles et des en-têtes d’un DOCX fictionnel est testée avec une vraie archive ZIP Open XML.

Ces tests ne prouvent ni le déploiement managé, ni l’affichage graphique dans Vibe Desktop, ni le déroulement complet d’une vraie mission avec appels payants au modèle. Ces vérifications sont distinctes.
