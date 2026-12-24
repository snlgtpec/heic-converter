# exe の作成設定。 uv run pyinstaller HEIC-Converter.spec で dist/HEIC-Converter.exe ができる
a = Analysis(["heic_converter.py"], datas=[("icon.ico", ".")])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="HEIC-Converter", icon="icon.ico", console=False, upx=False)
