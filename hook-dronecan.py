# hook-dronecan.py
from PyInstaller.utils.hooks import collect_all, collect_submodules

# Collect all dronecan modules
datas, binaries, hiddenimports = collect_all('dronecan')

# Also include pydronecan
try:
    pydronecan_data = collect_all('pydronecan')
    datas += pydronecan_data[0]
    binaries += pydronecan_data[1]
    hiddenimports += pydronecan_data[2]
except:
    pass

# Add all submodules
hiddenimports += collect_submodules('dronecan')