import hashlib
import importlib.metadata
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from fatcat import __version__

PACKAGES = (
    "PySide6-Essentials",
    "PySide6-Addons",
    "PySide6-Pdf",
    "PySide6-WebEngine",
    "shiboken6",
)
VERSION_INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[
    StringFileInfo([StringTable("040904B0", [
      StringStruct("CompanyName", "XYTSOURCE"),
      StringStruct("FileDescription", "FatCat Library"),
      StringStruct("FileVersion", "{version}"),
      StringStruct("LegalCopyright", "XYTSOURCE, MIT"),
      StringStruct("OriginalFilename", "FatCatLibrary.exe"),
      StringStruct("ProductName", "FatCat Library"),
      StringStruct("ProductVersion", "{version}"),
    ])]),
    VarFileInfo([VarStruct("Translation", [1033, 1200])]),
  ],
)
"""


def write_version(path):
    numbers = (*(int(n) for n in __version__.split(".")), 0)
    path.write_text(
        VERSION_INFO.format(numbers=numbers, version=__version__), encoding="utf-8"
    )


def copy_licenses(root, target):
    shutil.copytree(root / "licenses", target)
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", target / "Python.txt")
    for name in PACKAGES:
        for file in importlib.metadata.files(name) or ():
            if file.name.endswith(".spdx") and "tools" not in file.name:
                shutil.copy2(file.locate(), target / file.name)


def build():
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise SystemExit("Windows x64 required")
    root = Path(__file__).resolve().parent
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    name = f"FatCat_Library_v{__version__}_Windows_x64"
    archive = dist / (name + ".zip")
    digest = dist / (archive.name + ".sha256")
    if archive.exists() or digest.exists():
        raise SystemExit("Move the existing package to a safe location first.")
    with tempfile.TemporaryDirectory(dir=dist) as tmp:
        stage = Path(tmp)
        write_version(stage / "version.txt")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "PyInstaller",
                "--onedir",
                "--windowed",
                "--name",
                "FatCatLibrary",
                "--icon",
                str(root / "fatcat" / "assets" / "FatCat.ico"),
                "--version-file",
                str(stage / "version.txt"),
                "--noupx",
                "--add-data",
                str(root / "fatcat" / "assets") + ":fatcat/assets",
                "--distpath",
                str(stage),
                "--workpath",
                str(stage / "work"),
                "--specpath",
                str(stage),
                str(root / "main.py"),
            ],
            cwd=root,
            check=True,
        )
        app = stage / "FatCatLibrary"
        for file in (
            "FatCatLibrary.exe",
            "QtWebEngineProcess.exe",
            "qtwebengine_resources.pak",
            "Qt6Pdf.dll",
        ):
            if not any(app.rglob(file)):
                raise SystemExit("Missing component: " + file)
        for file in (
            "LICENSE",
            "THIRD_PARTY_NOTICES.md",
            "README.md",
            "preview.png",
            "covers.png",
            "reader.png",
            "CHANGELOG.md",
        ):
            shutil.copy2(root / file, app / file)
        copy_licenses(root, app / "licenses")
        package = Path(shutil.make_archive(str(stage / name), "zip", stage, app.name))
        with package.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        package.rename(archive)
        digest.write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
        print(archive)


if __name__ == "__main__":
    build()
