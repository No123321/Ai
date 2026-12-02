
import sys

from PySide6.QtWidgets import QApplication
from interface.window import MainWindow


def main():

    # Initialize the application
    app = QApplication(sys.argv)
    app.setApplicationName("NOX")

    # Create the NOX window
    window = MainWindow()
    window.show()

    # Start the application
    print("NOX AI Assistant is running...")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
