"""Heuristic shell command parser.

This is NOT a full bash grammar.  It tokenizes a command line respecting
quotes, escapes, command substitutions and shell operators, and splits it
into simple-command segments (pipeline / && / || / ; separated).  Every
token carries its (start, end) span in the original string so corrections
can be applied surgically via :class:`LineEditor` instead of fragile
string replacement.

Known limitations: case/for/while bodies, brace expansion, process
substitution internals and arithmetic expansion are treated as opaque
text.  That is sufficient for correction purposes.
"""
from __future__ import annotations

import shlex
from dataclasses import dataclass, field

__all__ = [
    "Token", "Redirect", "Segment", "ParsedCommand", "parse",
    "LineEditor", "shell_quote", "split_words_naive",
]

# Operators that separate segments (longest first for matching).
_SEGMENT_OPS = ("&&", "||", "|&", ";;", "|", ";", "&")
# Redirect operators.
_REDIRECT_OPS = (">>", "<<-", "<<<", "<<", ">&", "<&", ">|", "&>>", "&>", ">", "<", "2>", "2>>")


@dataclass
class Token:
    text: str          # raw text as it appears (including quotes)
    start: int
    end: int
    quoted: bool = False

    @property
    def value(self) -> str:
        """Unquoted value (quotes/escapes removed)."""
        try:
            parts = shlex.split(self.text, posix=True)
            return parts[0] if parts else self.text
        except ValueError:
            return self.text.strip("\"'")


@dataclass
class Redirect:
    op: str
    target: Token | None = None


@dataclass
class Segment:
    tokens: list[Token] = field(default_factory=list)
    redirects: list[Redirect] = field(default_factory=list)
    env: dict = field(default_factory=dict)       # leading VAR=value assignments
    sudo: bool = False
    sudo_user: str | None = None
    prefix_tokens: list[Token] = field(default_factory=list)  # sudo/env/command...

    # -- derived views ---------------------------------------------------
    @property
    def command_token(self) -> Token | None:
        """First token that is the actual command name (after prefixes)."""
        for tok in self.tokens:
            if tok in self.prefix_tokens:
                continue
            return tok
        return None

    @property
    def command(self) -> str:
        tok = self.command_token
        return tok.value if tok else ""

    @property
    def args(self) -> list[Token]:
        ct = self.command_token
        if ct is None:
            return []
        idx = self.tokens.index(ct)
        return [t for t in self.tokens[idx + 1:] if t not in self.prefix_tokens]

    @property
    def arg_values(self) -> list[str]:
        return [t.value for t in self.args]

    def __repr__(self):  # pragma: no cover - debugging aid
        return f"<Segment {self.command!r} args={self.arg_values!r} sudo={self.sudo}>"


@dataclass
class ParsedCommand:
    original: str
    segments: list[Segment] = field(default_factory=list)
    operators: list[str] = field(default_factory=list)

    @property
    def first(self) -> Segment | None:
        return self.segments[0] if self.segments else None

    def __repr__(self):  # pragma: no cover - debugging aid
        return f"<ParsedCommand {self.original!r} segments={len(self.segments)}>"


def shell_quote(value: str) -> str:
    return shlex.quote(value)


def split_words_naive(line: str) -> list[str]:
    """Naive whitespace split (used by shell fast-path heuristics)."""
    return line.split()


# --------------------------------------------------------------------------
# Tokenizer
# --------------------------------------------------------------------------

def _tokenize(line: str) -> list[tuple[str, int, int, bool]]:
    """Return list of (text, start, end, quoted) for word tokens and ops.

    Operators are returned as tokens with text in _SEGMENT_OPS/_REDIRECT_OPS.
    """
    tokens: list[tuple[str, int, int, bool]] = []
    i, n = 0, len(line)
    while i < n:
        ch = line[i]
        if ch in " \t":
            i += 1
            continue
        if ch == "#":
            break  # comment to end of line
        # operators (check longest first)
        matched_op = None
        for op in ("&&", "||", "|&", ";;", ">>", "<<-", "<<<", "<<", ">&", "<&",
                   ">|", "&>>", "&>", "2>>", "2>", "|", ";", "&", ">", "<"):
            if line.startswith(op, i):
                matched_op = op
                break
        if matched_op:
            tokens.append((matched_op, i, i + len(matched_op), False))
            i += len(matched_op)
            continue
        # word token
        start = i
        quoted = False
        buf: list[str] = []
        while i < n:
            ch = line[i]
            if ch in " \t":
                break
            if ch in "|&;<>":
                break
            if ch == "\\" and i + 1 < n:
                buf.append(line[i:i + 2])
                i += 2
                continue
            if ch in "\"'":
                quoted = True
                quote = ch
                buf.append(ch)
                i += 1
                while i < n and line[i] != quote:
                    if quote == '"' and line[i] == "\\" and i + 1 < n:
                        buf.append(line[i:i + 2])
                        i += 2
                        continue
                    buf.append(line[i])
                    i += 1
                if i < n:
                    buf.append(line[i])
                    i += 1
                continue
            if ch == "$" and i + 1 < n and line[i + 1] in "({":
                # command substitution / arithmetic: consume balanced
                open_ch = line[i + 1]
                close_ch = ")" if open_ch == "(" else "}"
                depth = 0
                j = i + 1
                while j < n:
                    if line[j] == open_ch:
                        depth += 1
                    elif line[j] == close_ch:
                        depth -= 1
                        if depth == 0:
                            j += 1
                            break
                    j += 1
                buf.append(line[i:j])
                i = j
                continue
            if ch == "`":
                j = line.find("`", i + 1)
                j = n if j == -1 else j + 1
                buf.append(line[i:j])
                i = j
                continue
            buf.append(ch)
            i += 1
        tokens.append(("".join(buf), start, i, quoted))
    return tokens


_PREFIX_COMMANDS = {"sudo", "doas", "command", "builtin", "exec", "nice",
                    "time", "env", "nohup", "stdbuf", "timeout", "setsid"}


def _build_segment(raw_tokens: list[Token]) -> Segment:
    seg = Segment()
    i = 0
    toks = raw_tokens
    # leading env assignments and prefixes
    while i < len(toks):
        tok = toks[i]
        val = tok.value
        if "=" in val and not val.startswith("=") and "/" not in val.split("=", 1)[0]:
            # VAR=value (but not a path containing =)
            name, _, v = val.partition("=")
            if name and all(c.isalnum() or c == "_" for c in name):
                seg.env[name] = v
                seg.prefix_tokens.append(tok)
                i += 1
                continue
        if val in _PREFIX_COMMANDS:
            seg.prefix_tokens.append(tok)
            if val in ("sudo", "doas"):
                seg.sudo = True
                # consume sudo flags that take values: -u USER, -g GROUP, -p PROMPT
                j = i + 1
                while j < len(toks):
                    fv = toks[j].value
                    if fv in ("-u", "-g", "-p", "--user", "--group", "--prompt"):
                        seg.prefix_tokens.append(toks[j])
                        if j + 1 < len(toks):
                            seg.prefix_tokens.append(toks[j + 1])
                            if fv in ("-u", "--user"):
                                seg.sudo_user = toks[j + 1].value
                            j += 2
                            continue
                        j += 1
                        break
                    if fv.startswith("-") and fv != "-":
                        seg.prefix_tokens.append(toks[j])
                        j += 1
                        continue
                    break
                i = j
                continue
            if val == "env":
                i += 1
                continue
            i += 1
            continue
        if val == "!":
            seg.prefix_tokens.append(tok)
            i += 1
            continue
        break
    seg.tokens = list(toks)
    seg.prefix_tokens = [t for t in seg.prefix_tokens if t in toks]
    return seg


def parse(line: str) -> ParsedCommand:
    """Parse a command line into segments. Never raises."""
    pc = ParsedCommand(original=line)
    try:
        raw = _tokenize(line)
    except Exception:
        raw = []
    current: list[Token] = []
    redirects: list[Redirect] = []

    def flush():
        if current or redirects:
            seg = _build_segment(current)
            seg.redirects = list(redirects)
            pc.segments.append(seg)
            current.clear()
            redirects.clear()

    idx = 0
    while idx < len(raw):
        text, start, end, quoted = raw[idx]
        if text in _SEGMENT_OPS:
            flush()
            pc.operators.append(text)
            idx += 1
            continue
        if text in _REDIRECT_OPS:
            target = None
            if idx + 1 < len(raw):
                nt, ns, ne, nq = raw[idx + 1]
                if nt not in _SEGMENT_OPS and nt not in _REDIRECT_OPS:
                    target = Token(nt, ns, ne, nq)
                    idx += 1
            redirects.append(Redirect(op=text, target=target))
            idx += 1
            continue
        current.append(Token(text, start, end, quoted))
        idx += 1
    flush()
    if not pc.segments:
        pc.segments = [Segment()]
    return pc


# --------------------------------------------------------------------------
# Surgical line editing
# --------------------------------------------------------------------------

class LineEditor:
    """Apply token-span replacements to build a corrected command line."""

    def __init__(self, parsed: ParsedCommand):
        self.parsed = parsed
        self.line = parsed.original
        self._edits: list[tuple[int, int, str]] = []

    def replace(self, token: Token, new_text: str) -> "LineEditor":
        self._edits.append((token.start, token.end, new_text))
        return self

    def insert_before(self, token: Token, text: str) -> "LineEditor":
        self._edits.append((token.start, token.start, text))
        return self

    def insert_after(self, token: Token, text: str) -> "LineEditor":
        self._edits.append((token.end, token.end, text))
        return self

    def prepend(self, text: str) -> "LineEditor":
        self._edits.append((0, 0, text))
        return self

    def build(self) -> str:
        if not self._edits:
            return self.line
        # apply right-to-left so earlier offsets stay valid
        result = self.line
        for start, end, text in sorted(self._edits, key=lambda e: e[0], reverse=True):
            result = result[:start] + text + result[end:]
        return result
