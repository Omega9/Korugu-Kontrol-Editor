"""PyInstaller entry point for the Korugu Kontrol Editor GUI."""
import sys

from korugu_gui.app import main

if __name__ == "__main__":
    sys.exit(main())
