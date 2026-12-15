#!/usr/bin/env bash
# Fábrica Dark 3.4 — põe o código da Fábrica e o FFmpeg dentro do projeto do app (roda no GitHub antes do Gradle).
# Uso: android/preparar.sh <pasta com ffmpeg-arm64-v8a/ e ffmpeg-x86_64/>
set -euo pipefail
BAIXADOS="$(realpath "$1")"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
PY="$RAIZ/android/app/src/main/python"
rm -rf "$PY" && mkdir -p "$PY/roteiros"
cp "$RAIZ"/fabrica*.py "$PY/"
cp "$RAIZ/fabrica_app.pyw" "$PY/fabrica_app.py"
for d in interface bonecos efeitos fontes musicas; do cp -r "$RAIZ/$d" "$PY/$d"; done
cp "$RAIZ/roteiros/_modelo_roteiro.txt" "$PY/roteiros/"
cp "$RAIZ/LEIA-ME.txt" "$RAIZ/fabrica.ico" "$PY/"
if [ -f "$RAIZ/google_cliente.json" ]; then cp "$RAIZ/google_cliente.json" "$PY/"; fi
for abi in arm64-v8a x86_64; do
  mkdir -p "$RAIZ/android/app/src/main/jniLibs/$abi"
  cp "$BAIXADOS/ffmpeg-$abi/libffmpeg.so" "$BAIXADOS/ffmpeg-$abi/libffprobe.so" \
     "$RAIZ/android/app/src/main/jniLibs/$abi/"
done
ls -la "$PY" | head -60
