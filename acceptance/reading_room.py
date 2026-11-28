"""Synthetic clickable reading-room preview. Run normally for the interactive window."""
import json
import sys
from PyQt5 import QtCore, QtTest, QtWidgets


def main():
    app = QtWidgets.QApplication([])
    panel = QtWidgets.QWidget()
    panel.setWindowTitle("Reading room")
    layout = QtWidgets.QVBoxLayout(panel)
    layout.addWidget(QtWidgets.QLabel("Reading room sample"))
    button = QtWidgets.QPushButton("Show details")
    details = QtWidgets.QLabel("West room, shelf 4")
    layout.addWidget(button)
    layout.addWidget(details)
    details.hide()
    def toggle():
        details.setVisible(not details.isVisible())
        button.setText("Hide details" if details.isVisible() else "Show details")
    button.clicked.connect(toggle)
    panel.show()
    if "--check" not in sys.argv:
        return app.exec()
    app.processEvents()
    states = [details.isVisible()]
    for expected in ("Hide details", "Show details"):
        QtTest.QTest.mouseClick(button, QtCore.Qt.LeftButton)
        app.processEvents()
        assert button.text() == expected
        states.append(details.isVisible())
    assert states == [False, True, False] and details.text() == "West room, shelf 4"
    print(json.dumps({"qt":QtCore.QT_VERSION_STR,"platform":app.platformName(),"visible":states}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
