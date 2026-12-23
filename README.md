# FatCat Library

Una biblioteca para tus PDF, atendida por un gato que preferiría estar durmiendo.

[English](#english)

![Biblioteca con portadas ilustradas](preview.png)

Guarda libros, apuntes y manga en PDF, los ordena en colecciones y recuerda en qué página ibas. Todo queda en tu PC: sin cuentas, sin publicidad y sin enviar datos a ninguna parte.

- Colecciones, favoritos, estados de lectura y orden manual
- Importación de carpetas completas, sin duplicados
- Portadas ilustradas con 11 poses de El gerente, el gato de la casa
- Papelera, deshacer y copias de seguridad
- Tema claro y oscuro, en español e inglés

![Selector de portadas](covers.png)

## Cómo usarla

Necesitas Windows 11 de 64 bits. No hace falta instalar nada más.

1. Descarga el ZIP desde [Releases](https://github.com/xytsource/FatCat-Library/releases) y extráelo completo.
2. Abre `FatCatLibrary.exe`.
3. Arrastra tus PDF a la ventana.

Windows puede mostrar un aviso de SmartScreen porque la app no está firmada. El código está aquí para que lo revises, y cada versión incluye un archivo SHA-256 para comprobar la descarga.

Funciona sin conexión. Los originales no se tocan: la app trabaja con una copia.

| Atajo | Acción |
|---|---|
| Ctrl+O | Añadir PDF |
| Ctrl+Mayús+O | Importar una carpeta |
| Ctrl+F | Buscar |
| Ctrl+Z | Deshacer |
| Ctrl+Mayús+T | Papelera |
| Ctrl+D | Guardar la página, en el lector |
| F11 | Pantalla completa, en el lector |

![Lector de PDF](reader.png)

## Tus libros

Están en `%LOCALAPPDATA%\XYTSOURCE\FatCat Library`. Puedes abrir esa carpeta desde el menú **•••**. Borrar el programa no borra la biblioteca.

Si vienes de la 0.6.0 o anterior, copia tu carpeta `Data` junto a `FatCatLibrary.exe` antes de abrir esta versión por primera vez. La biblioteca se copia sola y la original queda intacta.

Las copias de seguridad automáticas vienen apagadas y se activan en el mismo menú. Ni la biblioteca ni las copias están cifradas.

## Limitaciones conocidas

- La ventana no se acopla al arrastrarla a los bordes de la pantalla.
- La página actual se reconoce a partir del número que muestra el visor. Si alguna vez no coincide, guárdala con Ctrl+D.
- No abre PDF con contraseña.

---

## English

A library for your PDFs, run by a cat who would rather be asleep.

It stores books, notes and manga as PDF, sorts them into collections and remembers your page. Everything stays on your PC: no accounts, no ads, no data sent anywhere.

- Collections, favorites, reading status and manual order
- Whole-folder import that skips duplicates
- Illustrated covers with 11 poses of the Manager, the resident cat
- Trash, undo and backups
- Light and dark themes, in Spanish and English

### Getting started

You need 64-bit Windows 11. Nothing else to install.

1. Download the ZIP from [Releases](https://github.com/xytsource/FatCat-Library/releases) and extract all of it.
2. Open `FatCatLibrary.exe`.
3. Drop your PDFs onto the window.

Windows may show a SmartScreen warning because the app is not signed. The code is here for you to review, and each release includes a SHA-256 file to check the download.

It works offline. Your original files are left alone: the app keeps its own copy.

Shortcuts: Ctrl+O adds PDFs, Ctrl+Shift+O imports a folder, Ctrl+F searches, Ctrl+Z undoes and Ctrl+Shift+T opens the trash. In the reader, Ctrl+D saves the page and F11 goes full screen.

### Your books

They live in `%LOCALAPPDATA%\XYTSOURCE\FatCat Library`, which you can open from the **•••** menu. Deleting the program does not delete the library.

Coming from 0.6.0 or earlier? Copy your `Data` folder next to `FatCatLibrary.exe` before opening this version for the first time. The library is copied for you and the original is left untouched.

Automatic backups are off by default and can be enabled in the same menu. Neither the library nor the backups are encrypted.

### Known limitations

- The window does not snap when dragged to the screen edges.
- The current page is recognized from the number shown by the viewer. If it is ever wrong, save it with Ctrl+D.
- Password-protected PDFs are not supported.

---

## Código / Code

Con [Python 3.14](https://www.python.org/downloads/), `Start.bat` abre la app desde el código y `build_windows.bat` crea el ejecutable. / With Python 3.14, `Start.bat` runs the app from source and `build_windows.bat` builds the executable.

Pruebas / Tests: `python -m unittest discover -s tests`

[Cambios / Changelog](CHANGELOG.md) · [Licencia MIT / MIT license](LICENSE) · [Componentes de terceros / Third-party components](THIRD_PARTY_NOTICES.md)

**@xytsource**
