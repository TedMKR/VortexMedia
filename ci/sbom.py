"""CycloneDX inventory of Python runtime dependencies in the desktop packages."""
from importlib.metadata import distribution
import json
import platform
import sys

from vortexmedia import __version__

target = sys.argv[1]
packages = ["PySide6", "PySide6_Addons", "PySide6_Essentials", "shiboken6", "pymediainfo", "pysubs2"]
if target == "linux":
    packages.append("jeepney")
components = [{"type": "library", "name": name, "version": distribution(name).version}
              for name in packages]
components.append({"type": "application", "name": "chromaprint-fpcalc", "version": "1.6.2"})
components.append({"type": "platform", "name": "CPython",
                   "version": "3.12.10" if target == "windows" else platform.python_version()})
print(json.dumps({
    "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
    "metadata": {"component": {"type": "application", "name": "VortexMedia", "version": __version__}},
    "components": components,
}, indent=2))
