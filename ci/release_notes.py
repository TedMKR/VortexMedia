"""Render version-specific download links before publishing a GitHub release."""
from pathlib import Path
import sys


def render(repository, tag, assets, notes):
    base = f"https://github.com/{repository}/releases/download/{tag}"

    def link(label, name):
        if not (assets / name).is_file():
            raise FileNotFoundError(name)
        return f"[{label}]({base}/{name})"

    installer = link("Installer", "VortexMedia-Setup-x64.exe")
    archive = link("Installer ZIP", f"VortexMedia-{tag.removeprefix('v')}-Windows-x64.zip")
    image = link("AppImage", "VortexMedia-x86_64.AppImage")
    flatpak = link("Flatpak", "VortexMedia.flatpak")
    mac = link("Universal ZIP", "VortexMedia-macOS-universal.zip")
    return f"""## Downloads

| Platform | Package | Checksums |
| --- | --- | --- |
| Windows x64 | {installer} · {archive} | {link("SHA-256", "SHA256SUMS")} |
| Linux x86-64 | {image} · {flatpak} | {link("SHA-256", "SHA256SUMS-Linux")} |
| macOS · Apple Silicon & Intel | {mac} | {link("SHA-256", "SHA256SUMS-macOS")} |

{notes.strip()}"""


if __name__ == "__main__":
    repository, tag, assets, notes = sys.argv[1:]
    print(render(repository, tag, Path(assets), Path(notes).read_text(encoding="utf-8")))
