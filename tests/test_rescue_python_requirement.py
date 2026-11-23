import pytest

from intentshell.rescue.analyzer import _python_requirement_satisfied


@pytest.mark.parametrize("requirement,version,expected", [
    ("==3.11", "3.11.0", True),
    ("==3.11", "3.11.2", False),
    ("==3.11.*", "3.11.2", True),
    (">=3.11,<3.13", "3.12.4", True),
    (">=3.12,<3.13", "3.11.2", False),
    ("~=3.11.2", "3.11.9", True),
    ("~=3.11.2", "3.12.0", False),
    (">=3.9", "3.11.2", True),
])
def test_python_constraint_numeric_semantics(requirement, version, expected):
    assert _python_requirement_satisfied(requirement, version) is expected


def test_unsupported_constraint_syntax_is_unverifiable_not_guessed():
    assert _python_requirement_satisfied("this is not a specifier", "3.11.2") is None
