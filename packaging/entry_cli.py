"""PyInstaller entry point for the Korugu CLI."""
import sys

from korugu.cli import main

if __name__ == "__main__":
    sys.exit(main())
