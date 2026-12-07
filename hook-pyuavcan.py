# hook-pyuavcan.py
from PyInstaller.utils.hooks import collect_data_files

# Collect all data files from pyuavcan
datas = collect_data_files('pyuavcan')

# Also ensure VERSION file is included
import os
import pyuavcan
pyuavcan_dir = os.path.dirname(pyuavcan.__file__)
version_file = os.path.join(pyuavcan_dir, 'VERSION')
if os.path.exists(version_file):
    datas.append((version_file, 'pyuavcan'))