# Orchestrateur de style rédactionnel — Vibe 2.9.4

## Contenu du dépôt

- `agents/orchestrateur-style.toml` : agent principal utilisateur.
- `agents/analyste-consignes.toml` : sous-agent des règles explicites.
- `agents/analyste-editorial.toml` : sous-agent du guide de style.
- `agents/redacteur-style.toml` : sous-agent de rédaction et de correction.
- `agents/controle-qualite.toml` : sous-agent de contrôle.
- `prompts/` : les cinq prompts système associés.
- `tests/` : fixtures fictionnelles et vérifications.

## Installation utilisateur

```bash
mkdir -p "$HOME/.vibe/agents" "$HOME/.vibe/prompts" "$HOME/.vibe/orchestrateur-style/sources" "$HOME/.vibe/orchestrateur-style/sortie"
cp agents/*.toml "$HOME/.vibe/agents/"
cp prompts/*.md "$HOME/.vibe/prompts/"
cp -R tests "$HOME/.vibe/orchestrateur-style/"
```

Aucun `~/.vibe/config.toml` global n’est requis ni modifié par cette installation.

## Ouvrir l’agent

Dans le CLI Vibe 2.9.4, la sélection se fait avec `Shift+Tab`, pas avec un onglet littéral nommé `Context`. L’agent principal personnalisé porte le nom affiché « Orchestrateur de style rédactionnel ». Les quatre profils `agent_type = "subagent"` n’apparaissent pas dans ce sélecteur ; ils sont exposés à l’orchestrateur dans la section `Available Subagents` et appelables avec `task`.

Lancement direct :

```bash
vibe --agent orchestrateur-style --workdir "$HOME/.vibe/orchestrateur-style"
```

Dans un client IDE compatible ACP, Vibe publie les agents principaux comme `SessionMode` et comme option de configuration `mode`. Si l’onglet Context de ce client expose ces modes, l’orchestrateur doit y apparaître après `/reload` ou redémarrage. Le nom exact de l’onglet et sa sélection dépendant du client IDE, cette présence graphique doit être vérifiée dans ce client ; le test automatisé vérifie seulement la liste ACP fournie par Vibe.

## Utilisation avec les chemins par défaut

Déposer les trois sources texte sous ces noms :

```text
~/.vibe/orchestrateur-style/sources/consignes.md
~/.vibe/orchestrateur-style/sources/ancien-rapport.md
~/.vibe/orchestrateur-style/sources/nouveau-document.md
```

Puis demander à l’orchestrateur de produire le document dans :

```text
~/.vibe/orchestrateur-style/sortie/
```

Les livrables par défaut sont `document-final.md` et `rapport-production.md`.

## Chemins personnalisés et permissions

- La lecture est automatique dans le répertoire de travail, dans `~/.vibe/orchestrateur-style/sources/` et, pour l’orchestrateur, dans `~/.vibe/orchestrateur-style/sortie/`.
- Une lecture ailleurs demande une autorisation.
- `write_file` et `search_replace` sont automatiques seulement dans `~/.vibe/orchestrateur-style/sortie/` et refusés dans les sources par défaut.
- Toute autre écriture demande une autorisation. Pour automatiser un autre dossier de sortie, ajouter son glob absolu aux `allowlist` de `[tools.write_file]` et `[tools.search_replace]` dans `orchestrateur-style.toml` avant le lancement.
- Pour automatiser des sources situées hors du répertoire de travail, ajouter leurs globs aux `allowlist` de `read_file` et `grep` dans les profils qui doivent les lire.
- Les quatre délégations nommées sont automatiques. Toute autre délégation est refusée.
- Les sous-agents ont uniquement `read_file` et `grep` : pas de shell, écriture, suppression, réseau, délégation ou question utilisateur.
- L’orchestrateur n’a aucun outil web. Son shell est soumis à approbation et plusieurs commandes destructives ou réseau sont refusées par son profil.
- `bypass_tool_permissions = false` dans les cinq profils. Aucun réglage global de sécurité n’est modifié.

Ces permissions Vibe ne constituent pas un bac à sable contre une commande shell arbitraire explicitement approuvée. Les prompts interdisent aussi toute modification des sources, suppression et réseau.

## Formats de documents

Dans Vibe 2.9.4, `read_file` lit du texte. Un PDF, DOCX ou autre format binaire nécessite une extraction par l’orchestrateur. Comme le shell de l’orchestrateur demande une approbation, cette extraction peut constituer le seul blocage de permission ; les sous-agents ne peuvent pas effectuer cette extraction eux-mêmes.

## Vérification statique

Avec un environnement Python contenant Vibe 2.9.4 et une version compatible de ses dépendances :

```bash
python "$HOME/.vibe/orchestrateur-style/tests/verify_installation.py"
```

Le script vérifie le parsing TOML, le chargement des cinq prompts, le type des cinq profils, le refus des sous-agents comme agent principal, la liste des modes ACP, les outils exposés et douze décisions de permission.

## Test fictionnel complet

La mission est dans `tests/mission-test.md`. Elle utilise les trois fixtures et écrit dans `sortie/test-fictionnel/`. Le test réel avec API est séparé de la vérification statique afin de ne pas confondre chargement de la configuration et consommation du modèle.
