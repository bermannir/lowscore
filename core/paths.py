"""
Module: paths
Purpose: Where the game finds its bundled files and where it keeps files that must survive between runs.
Dependencies: pygame (font)
Used by: core.settings, core.profiles, ui.renderer, ui.effects.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pygame

RESOURCE_DIR = Path(__file__).resolve().parent.parent

# A one-file exe unpacks to a temp folder that is wiped on exit, so saves must live beside the exe.
DATA_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else RESOURCE_DIR


def hebrew_font(kind: str, size: int, bold: bool = True) -> pygame.font.Font:
    """A bundled "serif" or "sans" font: some PCs resolve a system font that has no Hebrew letters."""
    name = "LiberationSans-Bold" if kind != "serif" else "LiberationSerif-Bold" if bold else "LiberationSerif-Regular"
    return pygame.font.Font(str(RESOURCE_DIR / "assets" / "fonts" / f"{name}.ttf"), size)
