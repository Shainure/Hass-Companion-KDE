import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

app = QApplication(sys.argv)

window = QWidget()
window.setWindowTitle("Geometry Test")
window.resize(900, 650)

def report():
    print(f"position={window.pos().x()},{window.pos().y()} size={window.width()}x{window.height()}", flush=True)

window.moveEvent = lambda event: (QWidget.moveEvent(window, event), report())
window.resizeEvent = lambda event: (QWidget.resizeEvent(window, event), report())

window.show()

QTimer.singleShot(1000, lambda: (window.move(5120 - window.width() - 20, 20), report()))

sys.exit(app.exec())