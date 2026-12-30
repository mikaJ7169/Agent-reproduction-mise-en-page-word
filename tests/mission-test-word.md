Exécute le workflow autonome avec les documents exclusivement fictionnels :
- consignes : `~/.vibe/orchestrateur-style/tests/fixtures/consignes.md` ;
- ancien rapport : `~/.vibe/orchestrateur-style/tests/fixtures/ancien-rapport.md` ;
- nouveau document : `~/.vibe/orchestrateur-style/tests/fixtures/nouveau-document.md` ;
- extraction de la référence Word : `~/.vibe/orchestrateur-style/tests/fixtures/reference-mise-en-page.txt` ;
- sortie : `~/.vibe/orchestrateur-style/sortie/test-word/`.

Conserve les agents de style rédactionnel et ajoute `mise-en-page-word` pour analyser puis appliquer la référence. Produit le document balisé, sa spécification de mise en page et, si possible, le RTF compatible Word, avec le rapport de production. Ne demande aucune validation intermédiaire.
