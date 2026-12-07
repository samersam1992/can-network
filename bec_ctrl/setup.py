# import sys
# from cx_Freeze import setup, Executable

# build_exe_options = {
#     "packages": [
#         "tkinter", "serial", "threading", "logging", "json", 
#         "datetime", "PIL", "dronecan", "pydsdl"
#     ],
#     "include_files": [
#         # Add path to dronecan dsdl files
#     ],
#     "excludes": ["test", "unittest", "email"],
# }

# base = None
# if sys.platform == "win32":
#     base = "Win32GUI"

# setup(
#     name="DroneCAN GUI",
#     version="1.0",
#     description="DroneCAN GUI Application",
#     options={"build_exe": build_exe_options},
#     executables=[Executable("dronecan_gui.py", base=base)]
# )
# # setup.py
# from distutils.core import setup
# import py2exe

# setup(
#     # We are building a GUI application
#     windows=[{
#         'script': 'dronecan_gui.py',
#         'icon_resources': [(0, 'icon.ico')]  # Set the icon here
#     }],

#     # Include our data file in the root of the output directory
#     data_files=[('', ['data.txt'])],

#     # A name for the application
#     name="My Tkinter App",
#     version="0.1",
#     description="A simple app built with py2exe"
# )

# Updated setup.py using py2exe's modern 'freeze' API for Python 3.12+
# This avoids deprecation and compatibility issues.
# Install py2exe if needed: pip install py2exe

import sys
from py2exe import freeze

freeze(
    console=None,  # No console scripts
    windows=[{
        "script": "dronecan_gui.py",  # Main GUI script
        "icon_resources": [(1, "icon.ico")],  # Icon for the EXE
        "dest_base": "DroneCAN"  # Name of the output EXE
    }],
    options={
        "py2exe": {
            # Include all key packages and modules from your project
            "packages": [
                "serial", 
                "dronecan", 
                "tkinter", 
                "threading", 
                "logging", 
                "dronecan_comm_module", 
                "dronecan_logger", 
                "dronecan_message_handler", 
                "status_monitor", 
                "serial.tools",  # For port listing
                "collections", 
                "datetime", 
                "json", 
                "parsimonious"  # If used in dronecan
            ],
            "includes": [],  # Add extra modules if needed (e.g., "win32event")
            "excludes": ["tkinter.test", "unittest", "distutils", "pydoc"],  # Exclude to reduce size
            "dll_excludes": ["w9xpopen.exe"],  # Common Windows excludes
            "compressed": True,  # Compress for smaller size
            "optimize": 2,  # Optimize bytecode
            "bundle_files": 3  # Required for Python 3.12+ (folder-based, not single EXE)
        }
    },
    zipfile="library.zip"  # Bundles libraries into a ZIP for easier distribution
)