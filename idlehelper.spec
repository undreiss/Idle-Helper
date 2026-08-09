# -*- mode: python ; coding: utf-8 -*-
"""Receita do PyInstaller — gera IdleHelper.exe.

Rode pelo BUILD_EXE.bat, não direto: ele instala o PyInstaller e chama isto.

Duas coisas que este arquivo resolve e que quebram um build ingênuo:

  1. collect_all('undetected_chromedriver') — o pacote carrega arquivos que ele
     lê em tempo de execução pra remendar o chromedriver. Sem os dados juntos, o
     .exe abre e morre no primeiro launch().

  2. console=False — o app tem janela própria; sem isso o Windows abre um
     terminal preto atrás dela.

O .exe NÃO embute o Chrome nem o chromedriver. O Chrome é o que a pessoa já tem
instalado, e o chromedriver o undetected-chromedriver baixa sozinho na primeira
execução.
"""

from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], []

for package in ("undetected_chromedriver", "selenium"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

hiddenimports += ["requests", "tkinter", "tkinter.ttk", "tkinter.messagebox"]

# O ícone tem que viajar junto: config.asset() o procura em sys._MEIPASS quando
# roda empacotado. O `icon=` lá embaixo é outra coisa — aquele é o ícone do
# arquivo .exe no Explorer; este é o da janela.
datas += [("assets/icon.png", "assets"), ("assets/icon.ico", "assets")]


a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["pytest", "numpy", "PIL", "matplotlib"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="IdleHelper",
    icon="assets/icon.ico",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX comprime, e antivírus odeia executável comprimido
    runtime_tmpdir=None,
    console=False,      # janela própria; nada de terminal atrás
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
