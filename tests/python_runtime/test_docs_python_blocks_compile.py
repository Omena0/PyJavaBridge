"""Every ``python`` block in docs/src must compile, unless it starts with ``# pseudo-code``.

Pseudo-code keeps a ``python`` fence for syntax highlighting and is marked explicitly.
"""
import ast
import pathlib
import re
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / "docs" / "src"
FENCE = re.compile(r"```python\n(.*?)```", re.DOTALL)
FLAGS = ast.PyCF_ALLOW_TOP_LEVEL_AWAIT


class DocsPythonBlocksTest(unittest.TestCase):
    def test_all_python_examples_compile(self) -> None:
        failures = []
        for page in sorted(DOCS.rglob("*.md")):
            for index, match in enumerate(FENCE.finditer(page.read_text(encoding="utf-8")), start=1):
                if match.group(1).startswith("# pseudo-code"):
                    continue
                try:
                    compile(match.group(1), f"{page}#{index}", "exec", flags=FLAGS, dont_inherit=True)
                except SyntaxError as exc:
                    failures.append(f"{page.relative_to(DOCS)}#{index}: line {exc.lineno}: {exc.msg}")
        self.assertEqual([], failures)


if __name__ == "__main__":
    unittest.main()
