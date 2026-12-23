import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from fatcat import __version__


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
        package = Path(shutil.make_archive(str(stage / name), "zip", stage, app.name))
        with package.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        package.rename(archive)
        digest.write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
        print(archive)


if __name__ == "__main__":
    build()
