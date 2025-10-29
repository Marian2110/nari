import os
import sys

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import main


def test_import_main_smoke():
    assert hasattr(main, "app")


import os
import sys

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# Smoke import of main to remove coverage warning
import importlib


def test_main_import_smoke():
    m = importlib.import_module('main')
    assert hasattr(m, 'app')
