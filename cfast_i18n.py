"""Use the extension catalogue selected by Inkscape, also when running standalone."""

import os
from gettext import translation
from pathlib import Path

# Inkscape sets LANGUAGE and the catalogue directory before starting Python.
# Initialise before importing the property labels, which are also used outside inkex.run().
locale_dir = os.environ.get("INKEX_GETTEXT_DIRECTORY") or Path(__file__).resolve().parent / "locale"
_ = translation("cfast-inkex", localedir=locale_dir, fallback=True).gettext
