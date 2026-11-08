"""User configuration, stored as TOML in the OS-appropriate config directory."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from paperwatch.naming import DEFAULT_SPACE, DEFAULT_TEMPLATE

APP = "paperwatch"


def config_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / APP


def config_path() -> Path:
    return config_dir() / "config.toml"


def log_path() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Logs" / APP / "paperwatch.log"
    if sys.platform == "win32":
        return config_dir() / "paperwatch.log"
    base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    return base / APP / "paperwatch.log"


def default_downloads() -> Path:
    if sys.platform.startswith("linux"):
        # Respect localized folder names (e.g. ~/Téléchargements) from xdg-user-dirs.
        dirs_file = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "user-dirs.dirs"
        try:
            for line in dirs_file.read_text().splitlines():
                if line.startswith("XDG_DOWNLOAD_DIR="):
                    val = line.split("=", 1)[1].strip().strip('"')
                    return Path(val.replace("$HOME", str(Path.home())))
        except OSError:
            pass
    return Path.home() / "Downloads"


@dataclass
class Config:
    folders: list[Path] = field(default_factory=lambda: [default_downloads()])
    template: str = DEFAULT_TEMPLATE
    max_length: int = 150
    space: str = DEFAULT_SPACE  # replaces spaces inside author/title; " " keeps them
    ascii_only: bool = False
    email: Optional[str] = None  # sent to Crossref for its faster "polite" pool
    title_search: bool = True  # fall back to a title search when no DOI/arXiv ID is found
    move_to: Optional[Path] = None  # optionally move renamed papers into this folder
    exclude: list[str] = field(default_factory=list)  # glob patterns of paths to leave alone
    duplicates: str = "skip"  # paper already in the folder: "skip", "keep" ("name (2).pdf") or "move"
    supplement_suffix: str = "_SI"  # added to supplementary-information PDFs ("" to disable)


DEFAULT_CONFIG_TEXT = f"""\
# paperwatch configuration
# Folders to watch for new PDFs. End a folder with "/**" to also watch all its sub-folders,
# e.g. "~/Documents/Projects/**" (there, only newly created or moved-in PDFs are handled).
folders = ["{default_downloads().as_posix()}"]

# File name template. Fields: {{author}} {{authors}} {{year}} {{title}} {{journal}} {{doi}} {{arxiv}}
#   {{author}}  = first author's family name     -> "Smith"
#   {{authors}} = "Smith", "Smith & Lee" or "Smith et al."
template = "{DEFAULT_TEMPLATE}"

# What to put instead of spaces inside the title / authors:
#   " "  -> Forano_2020_Timescales of motor memory formation.pdf    (default, keep spaces)
#   "-"  -> Forano_2020_Timescales-of-motor-memory-formation.pdf
#   "_"  -> Forano_2020_Timescales_of_motor_memory_formation.pdf
space = "{DEFAULT_SPACE}"

# Maximum length of the file name (without .pdf).
max_length = 150

# Strip accents / non-ASCII characters from file names.
ascii_only = false

# Your e-mail, sent to Crossref so you get their faster "polite" API pool (optional).
# email = "you@example.org"

# If no DOI or arXiv ID is found, try a Crossref search by the paper's title.
title_search = true

# Move renamed papers into this folder (optional).
# move_to = "~/Papers"

# Never touch PDFs whose path matches one of these glob patterns. A pattern without "/"
# is matched against every folder / file name in the path, e.g. "*.Rcheck" or "_book".
# You can also protect a whole folder by putting an empty file called
# ".paperwatchignore" in it (applies to all sub-folders too).
# exclude = ["*.Rcheck", "_book", "*/generated/*"]
exclude = []

# When the same paper is already in the folder under its new name:
#   "skip" -> leave the new copy as it is and say so in the log (default)
#   "keep" -> rename it anyway as "Name (2).pdf"
#   "move" -> rename it and move it into a "duplicates" sub-folder (nothing is ever deleted)
duplicates = "skip"

# Added to the name of supplementary-information PDFs ("" to disable).
supplement_suffix = "_SI"
"""


def load(path: Optional[Path] = None) -> Config:
    path = path or config_path()
    cfg = Config()
    if not path.exists():
        return cfg
    with open(path, "rb") as f:
        data = tomllib.load(f)
    if "folders" in data:
        cfg.folders = [Path(p).expanduser() for p in data["folders"]]
    for key in ("template", "max_length", "space", "ascii_only", "email", "title_search",
                "duplicates", "supplement_suffix"):
        if key in data:
            setattr(cfg, key, data[key])
    if "exclude" in data:
        cfg.exclude = [str(x) for x in data["exclude"]]
    if cfg.duplicates not in ("skip", "keep", "move"):
        raise ValueError(f"duplicates must be skip, keep or move, not {cfg.duplicates!r}")
    if data.get("move_to"):
        cfg.move_to = Path(data["move_to"]).expanduser()
    return cfg


def write_default(path: Optional[Path] = None) -> Path:
    path = path or config_path()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(DEFAULT_CONFIG_TEXT, encoding="utf-8")
    return path
