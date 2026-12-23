import os
import re
import shutil

RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.IGNORECASE)


def file_name(title):
    safe = "".join(c if c.isalnum() or c in " -_.,()" else "_" for c in title)
    # Windows cuenta en UTF-16 y descarta los puntos y espacios finales.
    safe = safe[:80].strip(" .")
    if not safe or RESERVED.fullmatch(safe):
        safe = "FatCat " + safe
    return safe.strip() + ".pdf"


def clear_reading(root):
    shutil.rmtree(root / "reading", ignore_errors=True)


def release_title(library, bid):
    shutil.rmtree(library.root / "reading" / bid, ignore_errors=True)


def titled_path(library, book):
    """Enlace con el nombre del libro: el visor de Chromium muestra el del archivo."""
    source = library.path(book["id"])
    folder = library.root / "reading" / book["id"]
    try:
        release_title(library, book["id"])
        folder.mkdir(parents=True, exist_ok=True)
        link = folder / file_name(book["title"])
        link.unlink(missing_ok=True)
        os.link(source, link)
        return link
    except OSError:
        # exFAT y algunas unidades de red no admiten enlaces duros.
        return source
