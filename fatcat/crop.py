from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QImageReader, QPixmap, QTransform
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)


def load_image(path):
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid():
        reader.setScaledSize(
            size.scaled(QSize(2000, 2000), Qt.AspectRatioMode.KeepAspectRatio)
        )
    return reader.read()


def crop_image(image, zoom=100, x=50, y=50, w=480, h=720):
    if image.isNull():
        return QImage()
    factor = max(w / image.width(), h / image.height()) * zoom / 100
    source_width = max(1, min(image.width(), round(w / factor)))
    source_height = max(1, min(image.height(), round(h / factor)))
    left = round((image.width() - source_width) * x / 100)
    top = round((image.height() - source_height) * y / 100)
    return image.copy(left, top, source_width, source_height).scaled(
        w,
        h,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


class CropDialog(QDialog):
    def __init__(self, image, t, parent=None):
        super().__init__(parent)
        self.image = image
        self.t = t
        self.setWindowTitle(t("crop"))
        self.resize(480, 640)
        layout = QVBoxLayout(self)
        self.preview = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(240, 360)
        layout.addWidget(self.preview, 1)
        form = QFormLayout()
        self.zoom = QSlider(Qt.Orientation.Horizontal)
        self.zoom.setRange(100, 250)
        self.zoom.setValue(100)
        self.x = QSlider(Qt.Orientation.Horizontal)
        self.y = QSlider(Qt.Orientation.Horizontal)
        for slider in (self.x, self.y):
            slider.setRange(0, 100)
            slider.setValue(50)
        for label, slider in ((t("zoom"), self.zoom), ("↔", self.x), ("↕", self.y)):
            form.addRow(label, slider)
            slider.valueChanged.connect(self.refresh)
        layout.addLayout(form)
        rotate = QPushButton(t("rotate"))
        rotate.clicked.connect(self.rotate)
        layout.addWidget(rotate)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(t("save"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(t("cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.refresh()

    def rotate(self):
        self.image = self.image.transformed(QTransform().rotate(90))
        self.refresh()

    def result_image(self):
        return crop_image(self.image, self.zoom.value(), self.x.value(), self.y.value())

    def refresh(self):
        self.preview.setPixmap(
            QPixmap.fromImage(self.result_image()).scaled(
                240,
                360,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
