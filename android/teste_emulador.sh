#!/usr/bin/env bash
# Fábrica Dark 3.4 — teste do app num emulador Android (no GitHub): instala, abre com "autoteste" e espera o mesmo
# autoteste do FabricaDark.exe. Fase 1 (obrigatória): o app abre, o Python liga, a página responde, o FFmpeg do app roda,
# os módulos e o edge-tts estão lá. Fase 2 (informativa): um vídeo inteiro (no emulador pode ser bem lento).
set -u
APK="$1"
PKG=com.limabat.fabricadark
adb install -r -g "$APK" || exit 1
adb shell appops set $PKG MANAGE_EXTERNAL_STORAGE allow || true
adb shell am start -n $PKG/.MainActivity --ez autoteste true
fase1=""
for i in $(seq 1 120); do          # até 20 minutos
  sleep 10
  for d in /sdcard/FabricaDark "/sdcard/Android/data/$PKG/files"; do
    if adb shell "test -f '$d/autoteste/autoteste.log'" 2>/dev/null; then
      adb shell cat "$d/autoteste/autoteste.log" > autoteste_android.log
      if [ -z "$fase1" ] && grep -q "FASE 1" autoteste_android.log; then
        fase1=$(grep "FASE 1" autoteste_android.log); echo "$fase1 ($((i * 10)) s)"
        grep -q "FASE 1: OK" autoteste_android.log || { adb logcat -d | grep -i -E "fabrica|python|chaquopy" | tail -150 > logcat.txt; exit 1; }
      fi
      if grep -q RESULTADO autoteste_android.log; then
        adb shell "ls -la '$d'/prontos/*/videos 2>/dev/null" >> autoteste_android.log || true
        adb logcat -d | grep -i -E "fabrica|python|chaquopy|AndroidRuntime" | tail -150 > logcat.txt || true
        cat autoteste_android.log
        grep -q "RESULTADO: OK" autoteste_android.log && exit 0 || exit 1
      fi
    fi
  done
  if [ $((i % 12)) -eq 0 ]; then
    adb logcat -d | grep -i -E "fabrica|python|chaquopy|AndroidRuntime" | tail -80 > logcat.txt || true
    echo "esperando… ($((i * 10)) s) ${fase1:-sem fase 1 ainda}"
  fi
done
adb logcat -d | grep -i -E "fabrica|python|chaquopy|AndroidRuntime" | tail -200 > logcat.txt || true
if [ -n "$fase1" ] && echo "$fase1" | grep -q OK; then
  echo "Fase 1 OK; o vídeo de teste não terminou em 20 minutos no emulador (lento)." >> autoteste_android.log
  exit 0
fi
echo "o autoteste não chegou na fase 1" >> autoteste_android.log
exit 1
