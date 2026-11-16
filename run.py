"""tk-widget: i riquadri del computer sul lato dello schermo (Windows, Mac e Linux)."""
# Copyright (C) 2026 Pietro De Filippis (TecnikGeek) - AGPL-3.0-or-later, vedi COPYING
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tkwidget.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
