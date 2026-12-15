#!/usr/bin/env bash
# Mostra o fim de um registro como anotação do GitHub (aparece no resumo da execução).
# Uso: anotar.sh <arquivo> <título> [error|notice] [linhas]
arq="$1"; titulo="$2"; tipo="${3:-error}"; n="${4:-60}"
[ -f "$arq" ] || { echo "::$tipo title=$titulo::(sem registro: $arq)"; exit 0; }
texto=$(tail -n "$n" "$arq" | cut -c1-300 | sed -e 's/%/%25/g' -e 's/\r/%0D/g' | awk 'BEGIN{ORS="%0A"} {print}')
echo "::$tipo title=$titulo::$texto"
