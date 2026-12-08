#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""GUI installer tests live here. Each module starts with require_gui() (from gui_requirements),
which skips the whole module (reported as skipped, not failed) when tkinter, the packages in
shared/tests/requirements-gui.txt, or a display aren't available. Use xvfb-run for a headless run.

The tests share one hidden CTk root (the root fixture empties it after each test) and keep Tk
away from the desktop's input method. Building a main window creates hundreds of widgets, and
with an input method like ibus each window gets an input context, which kept ibus-daemon busy
and made the tests slow; a new Tk root per test added its own connection and trackers on top.
"""

import os

import pytest

# must be set before Tk opens the display: no XIM connection, so no input contexts for ibus
os.environ["XMODIFIERS"] = "@im=none"


@pytest.fixture(scope="session")
def tk_root():
    from scripts.installer.ui.gui.tk_root import new_root  # the installer's own root setup

    window = new_root()
    yield window
    try:
        window.destroy()
    except Exception:
        pass


@pytest.fixture
def root(tk_root):
    """The shared hidden root, emptied (and its global key bindings dropped) after each test."""
    yield tk_root
    for child in tk_root.winfo_children():
        try:
            child.destroy()
        except Exception:
            pass
    try:
        tk_root.unbind_all("<Control-f>")
        tk_root.update_idletasks()
    except Exception:
        pass
