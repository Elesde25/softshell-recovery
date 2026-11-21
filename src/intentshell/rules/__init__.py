"""Import all rule modules so they self-register."""

from . import archives  # noqa: F401
from . import compat  # noqa: F401
from . import executables  # noqa: F401
from . import git_rules  # noqa: F401
from . import packages  # noqa: F401
from . import paths  # noqa: F401
from . import posterror  # noqa: F401
from . import typos  # noqa: F401
from .base import RULES, Correction, Rule, iter_rules  # noqa: F401

__all__ = ["RULES", "Correction", "Rule", "iter_rules"]
