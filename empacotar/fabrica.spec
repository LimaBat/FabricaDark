# -*- mode: python ; coding: utf-8 -*-
# 3.4 (item 6): a Fábrica num arquivo só (FabricaDark.exe), igual ao Investe.AI.
# Monta com:  python -m PyInstaller --noconfirm empacotar/fabrica.spec
# Dentro do .exe vão o código, a interface, os bonecos, as músicas, os efeitos e as fontes. Os SEUS dados
# (config.ini, roteiros, prontos, _cache…) ficam na pasta onde o FabricaDark.exe estiver, como antes.
import glob
import os

RAIZ = os.path.abspath(os.path.join(SPECPATH, ".."))
modulos = sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(RAIZ, "fabrica_*.py")))
dados = []
for pasta in ("interface", "bonecos", "efeitos", "fontes", "musicas"):
    dados.append((os.path.join(RAIZ, pasta), pasta))
for arq in ("LEIA-ME.txt", "fabrica.ico"):
    dados.append((os.path.join(RAIZ, arq), "."))
dados.append((os.path.join(RAIZ, "roteiros", "_modelo_roteiro.txt"), "roteiros"))
if os.path.exists(os.path.join(RAIZ, "google_cliente.json")):      # opcional: vem dos "secrets" do GitHub
    dados.append((os.path.join(RAIZ, "google_cliente.json"), "."))

a = Analysis(
    [os.path.join(RAIZ, "fabrica_app.pyw")],
    pathex=[RAIZ],
    datas=dados,
    hiddenimports=modulos + ["fabrica", "edge_tts", "PIL.Image", "PIL.ImageDraw", "PIL.ImageFont", "PIL.ImageFilter",
                             "certifi"],
    excludes=["customtkinter", "matplotlib", "scipy", "pandas", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="FabricaDark",
    icon=os.path.join(RAIZ, "fabrica.ico"),
    console=False,
    upx=False,
    runtime_tmpdir=None,
)
