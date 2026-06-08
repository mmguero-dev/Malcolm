"""Pytest hook scoped to the `api/` subtree.

This file lets the AI unit tests under ``api/project/ai/tests/`` collect
cleanly in environments that don't have Malcolm's Flask + OpenSearch +
dateparser + redis runtime deps installed (i.e. anywhere except the API
container). Scoping it under ``api/`` instead of the repo root keeps the
stub's blast radius narrow — only test discovery rooted at or below this
directory triggers it.

Why this is needed
------------------
``api/project/__init__.py`` is the Malcolm API's Flask bootstrap: it imports
dateparser, opensearchpy, redis, malcolm_utils, etc. and constructs the
Flask app at import time. Pytest's default "prepend" import mode walks the
``__init__.py`` chain up from every test file, which means collecting
``api/project/ai/tests/test_state_reducers.py`` would force
``import project`` and fail in any non-container env.

What this does
--------------
Pre-registers a benign empty stub module under the name ``project`` so the
walker's ``import project`` succeeds without executing the real bootstrap.
If the real package imports cleanly (i.e. you're running tests inside the
API container where all deps exist), we let it load normally.

The stub is harmless for the unit-test scope: the AI unit tests never touch
``project.app`` / ``project.databaseClient`` / etc. -- they exercise pure
in-memory schemas + reducers + YAML parsing.
"""
from __future__ import annotations

import os
import sys
import types

_API_DIR = os.path.abspath(os.path.dirname(__file__))

if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

if "project" not in sys.modules:
    try:
        import project  # noqa: F401
    except Exception:
        stub = types.ModuleType("project")
        stub.__path__ = [os.path.join(_API_DIR, "project")]  # mark as package
        sys.modules["project"] = stub
