"""Path-related deterministic corrections."""
from __future__ import annotations

import os

from ..parser import LineEditor, shell_quote
from ..risk import Risk
from .base import AnalysisContext, Correction, Rule, register

_FILE_COMMANDS = {
    "cat", "ls", "cp", "mv", "rm", "ln", "mkdir", "rmdir", "touch",
    "chmod", "chown", "tar", "unzip", "gzip", "gunzip", "bzip2", "xz",
    "head", "tail", "less", "more", "file", "stat", "du", "cd", "source",
    ".", "pushd", "popd", "grep", "sed", "awk", "diff", "cmp", "md5sum",
    "sha256sum", "wc", "sort", "uniq", "cut", "tr", "tee", "install",
    "dpkg", "apt", "apt-get", "snap", "flatpak", "python3", "python",
    "node", "npm", "npx", "git", "ssh", "scp", "rsync", "curl", "wget",
    "make", "cmake", "gcc", "g++", "javac", "java", "go", "cargo",
}


def _first_segment(ac: AnalysisContext):
    return ac.parsed.first


@register
class DebLocalPath(Rule):
    id = "deb-local-path"
    category = "package"
    modes = ("pre", "post")

    def find(self, ac):
        seg = _first_segment(ac)
        if seg is None:
            return None
        cmd = seg.command
        if cmd not in ("apt", "apt-get", "dpkg"):
            return None
        if ac.ctx.package_manager() != "apt":
            return None
        editor = LineEditor(ac.parsed)
        changed = False
        for tok in seg.args:
            val = tok.value
            if val.startswith("-"):
                continue
            if val.endswith(".deb") and not val.startswith(("./", "/", "~")):
                if ac.ctx.is_file(val):
                    editor.replace(tok, "./" + shell_quote(val)
                                   if " " in val else "./" + val)
                    changed = True
        if not changed:
            return None
        return Correction(
            corrected=editor.build(),
            explanation="Local package detected.",
            confidence=0.98, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)


@register
class MissingDotSlash(Rule):
    id = "missing-dot-slash"
    category = "path"
    modes = ("pre",)

    def find(self, ac):
        seg = _first_segment(ac)
        if seg is None:
            return None
        tok = seg.command_token
        if tok is None:
            return None
        name = tok.value
        if "/" in name or name.startswith("."):
            return None
        if ac.ctx.command_exists(name):
            return None
        # must look like a script/executable file in cwd
        if not ac.ctx.is_file(name):
            return None
        low = name.lower()
        if not (low.endswith((".sh", ".bash", ".zsh", ".py", ".pl", ".rb",
                               ".js", ".ts", ".php", ".exe", ".run",
                               ".AppImage", ".jar"))
                or ac.ctx.is_executable(name)):
            return None
        editor = LineEditor(ac.parsed)
        editor.replace(tok, "./" + name)
        return Correction(
            corrected=editor.build(),
            explanation=f"'{name}' is in the current directory but not in PATH.",
            confidence=0.95, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)


@register
class CaseMismatch(Rule):
    id = "case-mismatch"
    category = "path"
    modes = ("pre",)

    def find(self, ac):
        seg = _first_segment(ac)
        if seg is None:
            return None
        files = ac.ctx.cwd_files()
        lower_map = {}
        for f in files:
            lower_map.setdefault(f.lower(), []).append(f)
        editor = LineEditor(ac.parsed)
        changed = False
        for tok in seg.args:
            val = tok.value
            if val.startswith("-") or "/" in val or val.startswith("~"):
                continue
            if ac.ctx.exists(val):
                continue
            matches = lower_map.get(val.lower())
            if matches and len(matches) == 1:
                editor.replace(tok, shell_quote(matches[0]))
                changed = True
        if not changed:
            return None
        return Correction(
            corrected=editor.build(),
            explanation="Filename differs only by case from an existing file.",
            confidence=0.97, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)


@register
class SpacesInPath(Rule):
    id = "spaces-in-path"
    category = "path"
    modes = ("pre",)

    def find(self, ac):
        seg = _first_segment(ac)
        if seg is None:
            return None
        args = seg.args
        editor = LineEditor(ac.parsed)
        changed = False
        i = 0
        while i < len(args) - 1:
            a, b = args[i], args[i + 1]
            if a.quoted or b.quoted:
                i += 1
                continue
            if a.value.startswith("-") or b.value.startswith("-"):
                i += 1
                continue
            joined = a.value + " " + b.value
            if not ac.ctx.exists(a.value) and ac.ctx.exists(joined):
                editor.replace(a, shell_quote(joined))
                # remove b by replacing with empty and collapsing spaces
                editor.replace(b, "")
                changed = True
                i += 2
                continue
            i += 1
        if not changed:
            return None
        corrected = editor.build()
        # collapse double spaces left by removed token
        while "  " in corrected:
            corrected = corrected.replace("  ", " ")
        return Correction(
            corrected=corrected,
            explanation="Path contains spaces and needs quoting.",
            confidence=0.92, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)


@register
class FilenameTypo(Rule):
    id = "filename-typo"
    category = "path"
    modes = ("pre",)

    def find(self, ac):
        seg = _first_segment(ac)
        if seg is None:
            return None
        cmd = seg.command
        editor = LineEditor(ac.parsed)
        changed = False
        for tok in seg.args:
            val = tok.value
            if val.startswith("-") or val.startswith("~") or "=" in val:
                continue
            if ac.ctx.exists(val):
                continue
            # Only consider file-looking args, or args to file commands.
            from ..context import looks_like_file
            if not (looks_like_file(val) or cmd in _FILE_COMMANDS):
                continue
            # Skip free-text positions for grep/sed/awk (first non-flag arg
            # is a pattern, not a file).
            if cmd in ("grep", "sed", "awk", "find"):
                continue
            similar = ac.ctx.find_similar_file(val)
            if similar:
                editor.replace(tok, shell_quote(similar))
                changed = True
        if not changed:
            return None
        return Correction(
            corrected=editor.build(),
            explanation="Filename looks like a typo of an existing file.",
            confidence=0.88, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)


@register
class WrongDirectory(Rule):
    id = "wrong-directory"
    category = "path"
    modes = ("pre", "post")

    def find(self, ac):
        seg = _first_segment(ac)
        if seg is None:
            return None
        cmd = seg.command
        if cmd not in _FILE_COMMANDS:
            return None
        editor = LineEditor(ac.parsed)
        changed = False
        for tok in seg.args:
            val = tok.value
            if val.startswith("-") or val.startswith("~") or "/" in val:
                continue
            if ac.ctx.exists(val):
                continue
            from ..context import looks_like_file
            if not looks_like_file(val):
                continue
            found = ac.ctx.find_file_in_subdirs(val)
            if found:
                editor.replace(tok, shell_quote(found))
                changed = True
        if not changed:
            return None
        return Correction(
            corrected=editor.build(),
            explanation="File not in current directory; found in a subdirectory.",
            confidence=0.78, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)


@register
class MissingParentDir(Rule):
    id = "missing-parent-dir"
    category = "path"
    modes = ("pre",)

    def find(self, ac):
        seg = _first_segment(ac)
        if seg is None:
            return None
        cmd = seg.command
        editor = LineEditor(ac.parsed)
        mkdirs: list[str] = []
        changed = False
        if cmd == "mkdir":
            for tok in seg.args:
                val = tok.value
                if val.startswith("-"):
                    continue
                parent = os.path.dirname(val)
                if parent and not ac.ctx.exists(parent):
                    mkdirs.append(parent)
                    changed = True
            if not changed:
                return None
            corrected = editor.build()
            prefix = " && ".join(
                f"mkdir -p {shell_quote(d)}" for d in dict.fromkeys(mkdirs))
            return Correction(
                corrected=f"{prefix} && {corrected}",
                explanation="Parent directory does not exist.",
                confidence=0.85, risk=Risk.LOW,
                category=self.category, rule_id=self.id)
        if cmd in ("touch", "cp", "mv", "install"):
            # last non-flag arg is the destination for cp/mv/install
            file_args = [t for t in seg.args if not t.value.startswith("-")]
            targets = file_args[-1:] if cmd in ("cp", "mv", "install") else file_args
            for tok in targets:
                val = tok.value
                parent = os.path.dirname(val)
                if parent and not ac.ctx.exists(parent):
                    mkdirs.append(parent)
                    changed = True
            if not changed:
                return None
            corrected = editor.build()
            prefix = " && ".join(
                f"mkdir -p {shell_quote(d)}" for d in dict.fromkeys(mkdirs))
            return Correction(
                corrected=f"{prefix} && {corrected}",
                explanation="Parent directory does not exist.",
                confidence=0.82, risk=Risk.LOW,
                category=self.category, rule_id=self.id)
        return None
