# Orchestrateur de style et de mise en page Word — Vibe 2.9.4

## Contenu du dépôt

- `agents/orchestrateur-style.toml` : agent principal utilisateur.
- `agents/analyste-consignes.toml` : extraction des règles explicites.
- `agents/analyste-editorial.toml` : analyse de votre manière d’écrire.
- `agents/redacteur-style.toml` : rédaction et correction dans ce style.
- `agents/controle-qualite.toml` : contrôle du fond, du style et de la présentation.
- `agents/mise-en-page-word.toml` : analyse et reproduction de la mise en page Word.
- `prompts/` : les six prompts système associés.
- `tests/` : fixtures fictionnelles et vérifications.

La reproduction de votre manière d’écrire et la reproduction de la mise en page sont volontairement confiées à des sous-agents distincts.

## Installation utilisateur

```bash
mkdir -p "$HOME/.vibe/agents" "$HOME/.vibe/prompts" "$HOME/.vibe/orchestrateur-style/sources" "$HOME/.vibe/orchestrateur-style/sortie"
cp agents/*.toml "$HOME/.vibe/agents/"
cp prompts/*.md "$HOME/.vibe/prompts/"
cp -R tests "$HOME/.vibe/orchestrateur-style/"
```

Aucun `~/.vibe/config.toml` global n’est requis ni modifié par cette installation.

## Ouvrir l’agent

Dans le CLI Vibe 2.9.4, la sélection se fait avec `Shift+Tab`. L’agent principal personnalisé porte le nom affiché « Orchestrateur de style rédactionnel ». Les cinq profils `agent_type = "subagent"` n’apparaissent pas dans ce sélecteur ; ils sont exposés à l’orchestrateur dans `Available Subagents` et appelables avec `task`.

```bash
vibe --agent orchestrateur-style --workdir "$HOME/.vibe/orchestrateur-style"
```

Dans un client IDE compatible ACP, Vibe publie les agents principaux comme `SessionMode` et comme option `mode`. Si l’onglet Context expose ces modes, l’orchestrateur doit y apparaître après `/reload` ou redémarrage. La présence graphique dans Context dépend du client et doit y être vérifiée.

## Sources par défaut

```text
~/.vibe/orchestrateur-style/sources/consignes.md
~/.vibe/orchestrateur-style/sources/ancien-rapport.md
~/.vibe/orchestrateur-style/sources/nouveau-document.md
~/.vibe/orchestrateur-style/sources/reference-mise-en-page.docx
```

La référence Word est facultative pour un document de style seul. Elle est indispensable lorsque l’utilisateur demande une reproduction de mise en page. Une extraction texte ou XML de la référence peut être fournie à la place du DOCX.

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

## Chemins personnalisés et permissions

- La lecture est automatique dans le répertoire de travail, dans `sources/` et, pour l’orchestrateur, dans `sortie/` sous `~/.vibe/orchestrateur-style/`.
- Une lecture ailleurs demande une autorisation.
- `write_file` et `search_replace` sont automatiques seulement dans `sortie/` et refusés dans les sources par défaut.
- Toute autre écriture demande une autorisation. Pour automatiser un autre dossier, ajouter son glob absolu aux `allowlist` concernées dans `orchestrateur-style.toml`.
- Les cinq délégations nommées sont automatiques. Toute autre délégation est refusée.
- Les sous-agents ont uniquement `read_file` et `grep` : pas de shell, écriture, suppression, réseau, délégation ou question utilisateur.
- L’orchestrateur n’a aucun outil web. Son shell est soumis à approbation et plusieurs commandes destructives ou réseau sont refusées par son profil.
- `bypass_tool_permissions = false` dans les six profils. Aucun réglage global de sécurité n’est modifié.

Ces permissions Vibe ne constituent pas un bac à sable contre une commande shell arbitraire explicitement approuvée. Les prompts interdisent aussi toute modification des sources, suppression et réseau.

## Formats Word

Dans Vibe 2.9.4, `read_file` lit du texte. L’orchestrateur doit donc extraire un DOCX binaire avant de transmettre son contenu au sous-agent Word ; cette extraction shell demande une approbation. Le sous-agent retourne une spécification mesurable, un document balisé et, si possible, du RTF texte compatible Word. Une conversion DOCX nécessite un outil local séparé et ne doit pas être simulée.

## Vérification statique

Après installation, avec un environnement Python contenant Vibe 2.9.4 et des dépendances compatibles :

```bash
python "$HOME/.vibe/orchestrateur-style/tests/verify_installation.py"
```

Le script vérifie le parsing TOML, le chargement des six prompts, le type des six profils, le refus des sous-agents comme agent principal, la liste ACP, les outils exposés et treize décisions de permission, dont la délégation Word.

## Tests fictionnels

- `tests/mission-test.md` : chaîne de style rédactionnel.
- `tests/mission-test-word.md` : chaîne de style avec analyse et application d’une référence de mise en page.
- `tests/fixtures/reference-mise-en-page.txt` : extraction Word fictionnelle utilisée par le second scénario.

Les tests avec API sont distincts de la vérification statique afin de ne pas confondre chargement de la configuration et consommation du modèle.
