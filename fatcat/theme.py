from PySide6.QtGui import QColor


def palette(light=False, accent="#BDA5F1"):
    return {
        "ink": "#171921" if QColor(accent).lightnessF() > 0.56 else "#ffffff",
        "bg": "#F3F2F6" if light else "#151720",
        "side": "#E6E5ED" if light else "#222533",
        "panel": "#FFFFFF" if light else "#252936",
        "text": "#22232B" if light else "#F0EFF5",
        "muted": "#686A77" if light else "#9C9FAC",
        "line": "#D2D1DD" if light else "#393D4B",
        "accent": accent,
    }


def stylesheet(p):
    return """
    QWidget {{font-family: 'Segoe UI', 'Arial'; font-size: 14px; color: {text}; background: {bg};}}
    QFrame#sidebar, QWidget#sidebar {{background: {side};}}
    QFrame#titlebar {{background: {side};}}
    QFrame#titlebar QPushButton {{background: transparent;border:0;border-radius:0;padding:0;}}
    QFrame#titlebar QPushButton:hover {{background: {line};}}
    QFrame#titlebar QPushButton#danger:hover {{background:#D84C55;}}
    QLabel {{background: transparent;}}
    QPushButton:focus {{border-color: {accent};}}
    QPushButton#primary:hover {{background: {accent}; border:1px solid {text};}}
    QPushButton, QToolButton {{background: {panel}; border: 1px solid {line}; border-radius: 7px; padding: 7px 12px; color: {text};}}
    QPushButton:hover, QToolButton:hover {{border-color: {accent};}}
    QPushButton:pressed, QToolButton:pressed {{background: {line};}}
    QPushButton:disabled {{color: {muted};}}
    QPushButton#primary, QPushButton[active="true"] {{background: {accent}; color: {ink}; border: 0; font-weight: 600;}}
    QPushButton#nav {{text-align: left; border: 0; padding: 6px 12px;font-size:15px; background: transparent;}}
    QPushButton#nav:hover {{background: {panel};}}
    QPushButton#nav[active="true"] {{background: {accent}; color: {ink}; font-weight: 600;}}
    QPushButton#window {{border: 0; padding: 4px; border-radius: 0;}}
    QPushButton#danger:hover {{background: #D84C55; color: white;}}
    QLineEdit {{background: {panel}; border: 1px solid {line}; border-radius: 7px; padding: 8px; selection-background-color: {accent};}}
    QLineEdit:focus {{border-color: {accent};}}
    QScrollArea,QListWidget {{background: {bg}; border: 0;}}
    QListWidget::item {{border-radius: 8px; padding: 0px;}}
    QListWidget::item:selected {{background: {panel}; border: 1px solid {accent};}}
    QMenu {{background: {panel}; border: 1px solid {line}; padding: 4px;}}
    QMenu::item {{padding: 8px 25px 8px 18px; border-radius: 5px;}}
    QMenu::separator {{height:1px; background:{line};margin:4px 9px;}}
    QMenu::item:selected {{background: {accent}; color: {ink};}}
    QScrollBar:vertical {{background: transparent; width: 10px; margin: 2px;}}
    QScrollBar::handle:vertical {{background: {line}; border-radius: 4px; min-height: 25px;}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height: 0;}}
    QSlider::groove:horizontal {{height: 4px; background: {line}; border-radius: 2px;}}
    QSlider::handle:horizontal {{background: {accent}; width: 14px; margin: -5px 0; border-radius: 7px;}}
    QProgressBar {{border: 0; background: {line}; border-radius: 3px; text-align: center;}}
    QProgressBar::chunk {{background: {accent}; border-radius: 3px;}}
    """.format(**p)
