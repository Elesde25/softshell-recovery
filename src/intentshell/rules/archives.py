"""Archive extraction command corrections."""
from __future__ import annotations

from ..parser import LineEditor, shell_quote
from ..risk import Risk
from .base import AnalysisContext, Correction, Rule, register

_TAR_EXTS = (".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz",
             ".tar", ".tar.zst", ".tzst")
_ZIP_EXTS = (".zip",)


def _ext_kind(name: str) -> str | None:
    low = name.lower()
    if any(low.endswith(e) for e in _TAR_EXTS):
        return "tar"
    if any(low.endswith(e) for e in _ZIP_EXTS):
        return "zip"
    if low.endswith((".gz", ".bz2", ".xz")) and not low.endswith(_TAR_EXTS):
        return "single"
    return None


def _tar_flags(args: list[str]) -> tuple[bool, bool, bool]:
    """Return (has_x, has_f, has_compression_flag) from tar args."""
    has_x = has_f = has_z = False
    for a in args:
        if a.startswith("-") and len(a) > 1:
            if "x" in a:
                has_x = True
            if "f" in a:
                has_f = True
            if "z" in a or "j" in a or "J" in a:
                has_z = True
        elif a and not a.startswith("-") and a[0].isalpha() and len(a) <= 6 \
                and all(c in "xcvfztjJ" for c in a):
            # old-style flag bundle: tar xzf file
            if "x" in a:
                has_x = True
            if "f" in a:
                has_f = True
            if "z" in a or "j" in a or "J" in a:
                has_z = True
    return has_x, has_f, has_z


@register
class ArchiveExtract(Rule):
    id = "archive-extract"
    category = "archive"
    modes = ("pre",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None:
            return None
        cmd = seg.command
        args = seg.arg_values
        if cmd == "tar":
            has_x, has_f, has_z = _tar_flags(args)
            if not (has_x and has_f):
                return None
            # find the archive operand (token after -f, or last file-looking arg)
            archive_tok = None
            for i, tok in enumerate(seg.args):
                v = tok.value
                if v.startswith("-"):
                    continue
                if _ext_kind(v):
                    archive_tok = tok
                    break
            if archive_tok is None:
                return None
            kind = _ext_kind(archive_tok.value)
            low = archive_tok.value.lower()
            if kind == "zip":
                editor = LineEditor(ac.parsed)
                # replace whole segment command with unzip <archive>
                # (keep other args like -C dir? unzip has -d; keep simple:
                # only rewrite when no extra flags beyond x/f/z present)
                extra = [a for a in args if a.startswith("-")
                         and not set(a.lstrip("-")) <= set("xcvfztjJ")]
                if extra:
                    return None
                editor.replace(seg.command_token, "unzip")
                # drop tar flag tokens
                for tok in seg.args:
                    if tok is archive_tok:
                        continue
                    if tok.value.startswith("-") or (
                            tok.value and tok.value[0].isalpha()
                            and len(tok.value) <= 6
                            and all(c in "xcvfztjJ" for c in tok.value)):
                        editor.replace(tok, "")
                corrected = editor.build()
                while "  " in corrected:
                    corrected = corrected.replace("  ", " ")
                return Correction(
                    corrected=corrected,
                    explanation=f"'{archive_tok.value}' is a ZIP file; use unzip.",
                    confidence=0.92, risk=Risk.SAFE,
                    category=self.category, rule_id=self.id)
            if kind == "tar" and not has_z and (
                    low.endswith((".tar.gz", ".tgz", ".tar.bz2", ".tbz2",
                                  ".tar.xz", ".txz"))):
                # missing compression flag
                editor = LineEditor(ac.parsed)
                comp = "z" if low.endswith((".tar.gz", ".tgz")) else (
                    "j" if low.endswith((".tar.bz2", ".tbz2")) else "J")
                # Canonical tar flag order is -xzf / -xjf / -xJf (x then compression then f)
                # Build canonical rather than appending to preserve tar's expected order.
                for tok in seg.args:
                    v = tok.value
                    if v.startswith("-") and "x" in v and "f" in v:
                        # Rebuild as -x{comp}f with original verbosity preserved
                        verbose = "v" if "v" in v else ""
                        editor.replace(tok, f"-x{verbose}{comp}f")
                        break
                    if v and v[0].isalpha() and len(v) <= 6 and "x" in v and "f" in v \
                            and all(c in "xcvfztjJ" for c in v):
                        verbose = "v" if "v" in v else ""
                        editor.replace(tok, f"x{verbose}{comp}f")
                        break
                corrected = editor.build()
                if corrected != ac.parsed.original:
                    return Correction(
                        corrected=corrected,
                        explanation=(f"'{archive_tok.value}' is compressed; "
                                     f"tar needs the {comp} flag."),
                        confidence=0.9, risk=Risk.SAFE,
                        category=self.category, rule_id=self.id)
            return None
        if cmd == "unzip":
            for tok in seg.args:
                v = tok.value
                if v.startswith("-"):
                    continue
                if _ext_kind(v) == "tar":
                    editor = LineEditor(ac.parsed)
                    low = v.lower()
                    comp = ""
                    if low.endswith((".tar.gz", ".tgz")):
                        comp = "z"
                    elif low.endswith((".tar.bz2", ".tbz2")):
                        comp = "j"
                    elif low.endswith((".tar.xz", ".txz")):
                        comp = "J"
                    editor.replace(seg.command_token,
                                   f"tar -x{comp}f {shell_quote(v)}")
                    for t2 in seg.args:
                        if t2 is not tok:
                            editor.replace(t2, "")
                    corrected = editor.build()
                    while "  " in corrected:
                        corrected = corrected.replace("  ", " ")
                    return Correction(
                        corrected=corrected,
                        explanation=f"'{v}' is a tar archive; use tar.",
                        confidence=0.92, risk=Risk.SAFE,
                        category=self.category, rule_id=self.id)
            return None
        return None
