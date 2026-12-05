#!/usr/bin/env bash
# Génère le GEDCOM de votre arbre dans le fichier passé en argument (jamais committé).
# À ADAPTER avec la commande exacte de geneanet_export : vérifiez `exportgeneanet export --help`
# (options connues : --username, --scope, --individual ; nom du fichier de sortie à confirmer).
set -euo pipefail
OUT="$1"
echo "À compléter : lancer exportgeneanet pour l'arbre legnou_w et écrire le résultat dans $OUT" >&2
exit 1
