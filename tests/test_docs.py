"""Documentation that has to stay in step with the code: docstrings, the stub, README examples."""

import ast
import doctest
import inspect
import re
from importlib import resources
from pathlib import Path

import pytest

import pyquickxorhash
from pyquickxorhash import pyquickxorhash_core, quickxorhash

MEMBERS = ["name", "digest_size", "block_size", "update", "digest", "hexdigest", "copy"]
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def stub_docstrings():
    """Return the docstrings written in the type stub that ships with the package."""
    stub = resources.files("pyquickxorhash").joinpath("pyquickxorhash_core.pyi")
    module = ast.parse(stub.read_text(encoding="utf-8"))
    cls = next(node for node in module.body if isinstance(node, ast.ClassDef))
    functions = [node for node in cls.body if isinstance(node, ast.FunctionDef)]
    docs = {node.name: ast.get_docstring(node) for node in functions}
    docs["<module>"] = ast.get_docstring(module)
    docs["<class>"] = ast.get_docstring(cls)
    return docs


def test_stub_docstrings_match_the_extension_module():
    # Editors show the stub's docstrings and help() shows the module's, so keep them identical.
    stub = stub_docstrings()
    assert inspect.getdoc(pyquickxorhash_core) == stub["<module>"]
    assert inspect.getdoc(quickxorhash) == stub["<class>"]
    for member in MEMBERS:
        assert inspect.getdoc(getattr(quickxorhash, member)) == stub[member], member


def test_package_docstring_example():
    results = doctest.testmod(pyquickxorhash)
    assert results.attempted > 0
    assert results.failed == 0


@pytest.mark.parametrize("readme", ["README.md", "README.zh-TW.md"])
def test_readme_examples(readme):
    path = PROJECT_ROOT / readme
    if not path.exists():
        pytest.skip(f"{readme} is not available")
    text = path.read_text(encoding="utf-8")
    # Take the interactive examples out of their code fences first; otherwise doctest
    # reads the closing fence as part of the expected output.
    blocks = re.findall(r"```python\n(.*?)```", text, flags=re.DOTALL)
    examples = [block for block in blocks if ">>>" in block]
    assert examples, "no interactive examples found"

    test = doctest.DocTestParser().get_doctest("\n".join(examples), {}, readme, str(path), 0)
    runner = doctest.DocTestRunner()
    runner.run(test)
    assert runner.summarize().failed == 0
