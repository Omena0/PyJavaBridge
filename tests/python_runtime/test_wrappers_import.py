"""Smoke tests for the public bridge and wrapper package imports."""

import unittest

from bridge import *  # noqa: F403
from bridge.wrappers import *  # noqa: F403
from bridge.wrappers import __all__ as WRAPPER_EXPORTS


class WrapperImportTest(unittest.TestCase):
    def test_star_import_exposes_every_public_wrapper(self) -> None:
        namespace = globals()
        missing = [name for name in WRAPPER_EXPORTS if name not in namespace]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
