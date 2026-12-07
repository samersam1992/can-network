# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['dronecan_gui.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('C:\\WPy64-31241\\python-3.12.4.amd64\\Lib\\site-packages\\dronecan\\dsdl_specs', 'dronecan/dsdl_specs'),
    ],
    hiddenimports=[
        'dronecan_comm_module',
        'dronecan_logger', 
        'status_monitor',
        'dronecan_message_handler',
        'beacon_dronecan_messages',
        

        # Core dependencies
        'serial',
        'serial.tools.list_ports',
        'serial.tools.list_ports_windows',
        'tkinter',
        'tkinter.ttk',
        'PIL.Image',
        'PIL.ImageTk',

        # DroneCAN critical modules
        'dronecan',
        'dronecan.drivers',
        'dronecan.drivers.serial',
        'dronecan.transport',
        'dronecan.transport.serial',
        'dronecan.transport.can',

        # PyUAVCAN I/O (required for threaded mode)
        'pyuavcan',
        'pyuavcan.transport',
        'pyuavcan.transport.serial',
        'pyuavcan.transport.can',

        # Misc
        'pkg_resources',
        'parsimonious',
        
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='DroneCAN TESTER TOOL',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 👈 No console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico', 
    company_name='RADAR MMS TOMCK',
    copyright='Copyright © 2025 Samer Abbas',

)