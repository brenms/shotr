# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Shotr.
# Build with:  venv\Scripts\pyinstaller.exe shotr.spec --noconfirm
# Output:      dist\Shotr\Shotr.exe  (a self-contained folder, no Python needed)

from PyInstaller.utils.hooks import collect_dynamic_libs

block_cipher = None

a = Analysis(
    ['src/main.py'],
    pathex=['src'],            # src modules import each other flat (import config, from tray import ...)
    binaries=[],
    datas=[
        ('src/icon.ico', '.'),  # loaded at runtime via Path(__file__).parent / "icon.ico"
        ('src/icon.png', '.'),
    ],
    hiddenimports=[
        'imageio_ffmpeg',       # lazily imported inside recorder.py; bundles the ffmpeg binary via its hook
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Drive upload is dead code; don't drag the Google client libraries in.
        'google', 'google_auth_oauthlib', 'googleapiclient',
        # A second Qt binding is installed in the venv but unused; keep it out.
        'PyQt5', 'qfluentwidgets',
        # Trim other unused heavyweight libs if present.
        'tkinter',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Shotr',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,            # GUI app, no console window
    disable_windowed_traceback=False,
    icon='src/icon.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='Shotr',
)
