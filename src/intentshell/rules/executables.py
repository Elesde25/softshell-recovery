"""Executable / interpreter / environment corrections."""
from __future__ import annotations

import os

from ..parser import LineEditor, shell_quote
from ..risk import Risk
from .base import AnalysisContext, Correction, Rule, register

_SCRIPT_EXTS = {
    ".sh": "bash", ".bash": "bash", ".zsh": "zsh",
    ".py": "python3", ".pl": "perl", ".rb": "ruby", ".php": "php",
    ".js": "node", ".ts": "node", ".lua": "lua",
}


def _shebang_interpreter(path: str) -> str | None:
    try:
        with open(path, "rb") as f:
            first = f.readline(256)
        if first.startswith(b"#!"):
            parts = first[2:].decode(errors="replace").split()
            if parts:
                interp = os.path.basename(parts[0])
                if interp == "env" and len(parts) > 1:
                    interp = os.path.basename(parts[1])
                return interp
    except OSError:
        pass
    return None


@register
class ChmodExecutable(Rule):
    id = "chmod-executable"
    category = "permissions"
    modes = ("pre", "post")

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None:
            return None
        tok = seg.command_token
        if tok is None:
            return None
        name = tok.value
        if "/" not in name:
            return None  # bare names are handled by missing-dot-slash
        if not ac.ctx.is_file(name) or ac.ctx.is_executable(name):
            return None
        if not ac.ctx.owned_by_user(name):
            return None
        if ac.ctx.is_noexec_mount(name):
            return None  # chmod cannot help; interpreter rule will fire
        editor = LineEditor(ac.parsed)
        corrected = editor.build()
        return Correction(
            corrected=f"chmod u+x {shell_quote(name)} && {corrected}",
            explanation=f"'{name}' is not executable.",
            confidence=0.95, risk=Risk.LOW,
            category=self.category, rule_id=self.id)


@register
class MissingInterpreter(Rule):
    id = "missing-interpreter"
    category = "interpreter"
    modes = ("pre",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None:
            return None
        tok = seg.command_token
        if tok is None:
            return None
        name = tok.value
        if "/" not in name:
            return None
        if not ac.ctx.is_file(name):
            return None
        # Only when the file cannot be executed directly.
        if ac.ctx.is_executable(name) and not ac.ctx.is_noexec_mount(name):
            return None
        interp = _shebang_interpreter(
            name if os.path.isabs(name) else os.path.join(ac.ctx.cwd, name))
        if interp:
            if not ac.ctx.command_exists(interp):
                return None  # interpreter itself missing; cannot fix safely
            interp_cmd = interp
        else:
            low = name.lower()
            interp_cmd = None
            for ext, candidate in _SCRIPT_EXTS.items():
                if low.endswith(ext):
                    interp_cmd = candidate
                    break
            if interp_cmd is None:
                return None
            if not ac.ctx.command_exists(interp_cmd):
                return None
        editor = LineEditor(ac.parsed)
        editor.insert_before(tok, interp_cmd + " ")
        return Correction(
            corrected=editor.build(),
            explanation=(f"Running '{name}' via {interp_cmd} "
                         f"(not executable / no usable shebang)."),
            confidence=0.85, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)


@register
class PythonVsPython3(Rule):
    id = "python-vs-python3"
    category = "interpreter"
    modes = ("pre",)

    _PAIRS = (("python", "python3"), ("pip", "pip3"),
              ("node", "nodejs"), ("nodejs", "node"))

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None:
            return None
        tok = seg.command_token
        if tok is None:
            return None
        name = tok.value
        for missing, present in self._PAIRS:
            if name == missing and not ac.ctx.command_exists(missing) \
                    and ac.ctx.command_exists(present):
                editor = LineEditor(ac.parsed)
                editor.replace(tok, present)
                return Correction(
                    corrected=editor.build(),
                    explanation=f"'{missing}' not found; '{present}' is installed.",
                    confidence=0.96, risk=Risk.SAFE,
                    category=self.category, rule_id=self.id)
        return None


@register
class NpmLocalBin(Rule):
    id = "npm-local-bin"
    category = "node"
    modes = ("pre",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None:
            return None
        tok = seg.command_token
        if tok is None:
            return None
        name = tok.value
        if "/" in name or not name or name.startswith("-"):
            return None
        if ac.ctx.command_exists(name):
            return None
        # look for ./node_modules/.bin/<name> in cwd and ancestors
        cwd = ac.ctx.cwd
        for _ in range(5):
            candidate = os.path.join(cwd, "node_modules", ".bin", name)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                editor = LineEditor(ac.parsed)
                editor.replace(tok, shell_quote(candidate))
                return Correction(
                    corrected=editor.build(),
                    explanation=(f"'{name}' is installed locally in "
                                 f"node_modules/.bin."),
                    confidence=0.95, risk=Risk.SAFE,
                    category=self.category, rule_id=self.id)
            parent = os.path.dirname(cwd)
            if parent == cwd:
                break
            cwd = parent
        return None


@register
class VenvActivate(Rule):
    id = "venv-activate"
    category = "env"
    modes = ("pre",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None:
            return None
        cmd = seg.command
        if cmd not in ("source", "."):
            return None
        args = seg.arg_values
        if not args:
            return None
        target = args[0]
        editor = LineEditor(ac.parsed)
        # source venv/bin/activate -> .venv/bin/activate
        if target in ("venv/bin/activate", "venv/bin/activate.fish",
                      "./venv/bin/activate"):
            alt = target.replace("venv/bin", ".venv/bin", 1)
            if not ac.ctx.exists(target) and ac.ctx.exists(alt):
                tok = seg.args[0]
                editor.replace(tok, alt)
                return Correction(
                    corrected=editor.build(),
                    explanation="Virtualenv found at .venv instead of venv.",
                    confidence=0.92, risk=Risk.SAFE,
                    category=self.category, rule_id=self.id)
        # bare `activate` / `source activate` with .venv present
        if target == "activate" and ac.ctx.exists(".venv/bin/activate"):
            tok = seg.args[0]
            editor.replace(tok, ".venv/bin/activate")
            return Correction(
                corrected=editor.build(),
                explanation="Activating the project virtualenv (.venv).",
                confidence=0.85, risk=Risk.SAFE,
                category=self.category, rule_id=self.id)
        # source .venv/bin/activate when only venv exists
        if target in (".venv/bin/activate", "./.venv/bin/activate"):
            alt = target.replace(".venv/bin", "venv/bin", 1)
            if not ac.ctx.exists(target) and ac.ctx.exists(alt):
                tok = seg.args[0]
                editor.replace(tok, alt)
                return Correction(
                    corrected=editor.build(),
                    explanation="Virtualenv found at venv instead of .venv.",
                    confidence=0.92, risk=Risk.SAFE,
                    category=self.category, rule_id=self.id)
        return None
