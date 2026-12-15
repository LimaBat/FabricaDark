# Fábrica Dark

**Vídeos curtos no automático.** A Fábrica Dark escolhe o tema, escreve o roteiro, narra, anima e monta vídeos
verticais para TikTok, Reels e Shorts — e posta no horário certo depois que você aprova. Grátis, para Windows e Android.

**Site:** https://limabat.github.io/FabricaDark

| | |
|---|---|
| 🪟 Windows 10/11 | [**Baixar o FabricaDark.exe**](https://github.com/LimaBat/FabricaDark/releases/latest/download/FabricaDark.exe) |
| 🤖 Android 7+ | [**Baixar o FabricaDark.apk**](https://github.com/LimaBat/FabricaDark/releases/latest/download/FabricaDark.apk) |

Os links baixam sempre a versão mais nova. O programa avisa quando sai uma versão nova e atualiza com um clique.

## O que ela faz

- **Quatro tipos de vídeo:** Fatos (fotos, mapas e infográficos), E se...? (partículas animadas), Ciência
  (laboratório e lousa) e Histórias (100% animadas, com narrador).
- **Tudo sozinho:** tema, roteiro com gancho, voz (Microsoft ou ElevenLabs), animação, legenda, capa e descrição.
- **Turno da madrugada**, **Vídeos de hoje** (aprovar antes de postar), **cronograma** e postagem no YouTube e no
  Instagram (com reel de teste para quem não te segue).
- **PC e celular iguais** pela sua conta do Google (só a permissão `drive.file`).
- **3D e 2,5D**, fila que nunca para, uso do PC controlado.

## Privacidade

Tudo roda no seu aparelho. As chaves que você cola (IA, vozes, imagens) ficam só no `config.ini` e os acessos às redes
só no `contas.json` — nenhum dos dois entra neste repositório nem no Google Drive.
[Política de Privacidade](https://limabat.github.io/FabricaDark/privacidade.html) ·
[Termos de Uso](https://limabat.github.io/FabricaDark/termos.html)

## Como é montada

- O programa é Python (`fabrica.py` + módulos `fabrica_*.py`) com a tela em HTML (`interface/index.html`).
- `empacotar/fabrica.spec` monta o `FabricaDark.exe` (PyInstaller) — `.github/workflows/exe.yml`, com um autoteste
  que gera um vídeo de verdade no Windows.
- `android/` é o app (WebView + Chaquopy); `android/ffmpeg/compilar.sh` compila o FFmpeg para Android —
  `.github/workflows/android.yml`, com um teste num emulador.
- `docs/` é o site (GitHub Pages) — `.github/workflows/site.yml`.
- Também roda direto pelo `Fabrica.bat` (Windows, com Python instalado).
