"""Build one Finder application for Apple Silicon and Intel."""
from pathlib import Path

from PyInstaller.utils.hooks import collect_dynamic_libs
from vortexmedia import __version__
from vortexmedia.media import LISTS, VIDEO

root = Path(SPECPATH).parent
build = root / "build" / "macos"
analysis = Analysis(
    [str(root / "ci" / "entry.py")],
    pathex=[str(root), str(root / "src")],
    binaries=collect_dynamic_libs("pymediainfo") + [
        (str(build / "fpcalc"), "."), (str(build / "vortexeq.dylib"), ".")
    ],
    datas=[(str(build / "licenses"), "licenses")],
)
exe = EXE(
    PYZ(analysis.pure), analysis.scripts, [], exclude_binaries=True,
    name="VortexMedia", console=False, target_arch="universal2",
)
bundle = COLLECT(exe, analysis.binaries, analysis.datas, name="VortexMedia")
app = BUNDLE(
    bundle, name="VortexMedia.app", version=__version__,
    icon=str(build / "VortexMedia.icns"),
    bundle_identifier="io.github.TedMKR.VortexMedia",
    info_plist={
        "CFBundleVersion": __version__,
        "LSMinimumSystemVersion": "12.0",
        "CFBundleDocumentTypes": [{
            "CFBundleTypeName": "Video or playlist",
            "CFBundleTypeExtensions": [ext[1:] for ext in VIDEO + LISTS],
            "CFBundleTypeRole": "Viewer",
            "LSHandlerRank": "Alternate",
        }],
    },
)
