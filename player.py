"""Source checkout and embedded Windows entry point."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from vortexmedia.main_window import main

if __name__ == "__main__":
    sys.exit(main())
