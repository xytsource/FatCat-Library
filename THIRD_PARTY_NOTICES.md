# Componentes de terceros / Third-party components

El código de FatCat Library usa la licencia MIT. El ZIP con el ejecutable incluye además estos componentes, cada uno con su propia licencia. / FatCat Library's own code is MIT licensed. The ZIP with the executable also includes these components, each under its own license.

| Componente / Component | Versión / Version | Licencia / License |
|---|---|---|
| Qt, PySide6, shiboken6 | 6.12.1 | LGPL-3.0 |
| Qt WebEngine, Qt PDF | 6.12.1 | LGPL-3.0, con / with Chromium y / and PDFium |
| Python | 3.14 | PSF-2.0 |
| PyInstaller (bootloader) | 6.22.3 | GPL-2.0 con excepción / with exception |

Los textos de LGPL-3.0 y GPL-3.0 están en la carpeta `licenses`. La versión con ejecutable añade ahí la licencia de Python y los inventarios de componentes que publica Qt. / The LGPL-3.0 and GPL-3.0 texts are in the `licenses` folder. The executable version also adds the Python license and the component inventories published by Qt.

## Qt

FatCat usa Qt sin modificar, como bibliotecas separadas. Puedes reemplazarlas por versiones compatibles en `_internal/PySide6`, y está permitido hacer ingeniería inversa para depurar esos cambios. / FatCat uses unmodified Qt as separate libraries. You may replace them with compatible versions in `_internal/PySide6`, and reverse engineering for debugging such changes is allowed.

- Código fuente de Qt / Qt source code: https://download.qt.io/official_releases/qt/
- Código fuente de PySide6 / PySide6 source code: https://download.qt.io/official_releases/QtForPython/
- Licencias de Chromium en Qt WebEngine / Chromium licenses in Qt WebEngine: https://doc.qt.io/qt-6/qtwebengine-licensing.html
- Licencias de Qt PDF / Qt PDF licenses: https://doc.qt.io/qt-6/qtpdf-licensing.html
