#!/usr/bin/env python3
"""
m10toasm.py - translate Microsoft's MACRO-10 flavoured 6502 BASIC source
(m6502.asm) into Epyx HandyAsm syntax for the Atari Lynx port.

The original file is written for the PDP-10 MACRO-10 assembler with a
"universal" file (SEARCH M6502) that defines the 6502 mnemonics as macros.
HandyAsm cannot read that, so this script performs a mechanical translation:

  * MACRO-10 conditionals (IFE/IFN/IFDEF/IFNDEF/IF1/IF2 ... ,<...>) are
    evaluated here, with the switch values configured for the Lynx target
    (REALIO=6).  Only the live code is emitted; dead platform code is dropped.
  * Numeric literals are converted (RADIX 8/10 tracking, ^O, ^D, ^B prefixes).
  * The M6502 universal-file mnemonics (LDAI, LDADY, JMPD, BCCA ...) are mapped
    to 65C02 mnemonics with HandyAsm addressing-mode syntax.
  * The DEFINE'd helper macros (LDWD, STWD, PSHWD, SYNCHK ...) are re-created
    as HandyAsm #MACRO definitions so the body of the code stays recognisable.
  * Data pseudo-ops (BLOCK, EXP, ADR, DT, DC/DCI/DCE, bare numbers) become
    .DS/.BY/.WO/.AS/.AT.
  * Two Lynx-specific insertions are made, both tagged ";LYNX:" in the output:
    the original INCHR routine has no "external" character-input call for a
    generic target, so a JSR CQINCH (the name the Commodore build uses for the
    same purpose) is inserted; and a ZPEND equate marks the end of BASIC's
    page zero variables so the Lynx driver can check for overlap.
  * LOAD and SAVE (DISKO=1) are the Apple II ones: inside "IFN DISKO" and
    in the LOAD AND SAVE SUBROUTINES section, REALIO is evaluated as 4, so
    the Apple dispatch entries and routines are used.  They call the Apple
    monitor's cassette routines CQCOUT/CQCSIN with the address range in the
    monitor's A1L/A2L, which the Lynx driver provides (the absolute page zero
    addresses ^O74/^O76 are replaced by those names, tagged "LYNX: WAS").
  * With ROMSW=1 page zero is only reserved: its instructions and data become
    .DS, tagged "LYNX: WAS", so HandyAsm writes no page zero bytes and
    HandyROM can take the .bin as it is.  INIT fills page zero at run time.
  * A "JSR PUSHF"/"JSR PUSHF1" gets an assembly time guard: a NOP when the
    JSR would sit at $xxFD (see LYNX_PAGE_GUARD).

The m6502.asm file itself is never modified.
"""
import argparse
import re
import sys

# ---------------------------------------------------------------------------
# Lynx configuration
# ---------------------------------------------------------------------------

# Values applied to the configuration switches of m6502.asm.  REALIO=6 is a
# new target id: every "IFE REALIO-n" platform block is skipped and every
# "IFN REALIO-n" (i.e. "not platform n") block is included, which is exactly
# the generic "real I/O through external OUTCH/INCHR routines" configuration.
LYNX_OVERRIDES = {
    "REALIO": 6,        # 6 = Atari Lynx (new)
    "ROMSW": 1,         # ROM style build: INIT rebuilds page zero, program RAM at RAMLOC
    "STKEND": 507,      # leave BUF-4..BUF-1 ($1FC-$1FF) alone, as the Apple build does
    "BUFPAG": 2,        # input buffer lives on page 2 ($0200)
    "BUFLEN": 160,      # input line length
    "LINLEN": 80,       # terminal width default
    "ROMLOC": 0x1000,   # BASIC code start (Lynx driver code sits below it)
    "LNGERR": 0,
    "DISKO": 1,         # LOAD/SAVE: the Apple II code (see LYNX_APPLE_IO)
    "NULCMD": 1,
    "GETCMD": 1,
    "RORSW": 1,         # the 65C02 has ROR
    "RAMLOC": None,     # start of BASIC program RAM: provided by basic.src (after LASTWR)
}

# Extra equates the original only defines inside platform specific blocks.
LYNX_EXTRA_DEFS = [
    ("BUF", "BUFPAG*256", "INPUT BUFFER ADDRESS (APPLE/COMMODORE STYLE)."),
]

# Symbols the Lynx driver (basic.src) must provide.
LYNX_EXTERNALS = ["OUTCH", "CQINCH", "ISCNTC", "CZGETL", "RAMLOC",
                  "CQCOUT", "CQCSIN", "A1L", "A2L"]

# LOAD/SAVE: for the Lynx, disk I/O is the Apple II's cassette I/O.  Within
# "IFN DISKO" bodies and the section below, conditionals see this REALIO.
# Without it REALIO=6 would also take the ADR(511) placeholder entries meant
# for targets without LOAD/SAVE: four dispatch addresses for two keywords.
LYNX_APPLE_IO = {
    "REALIO": 4,
    "SECTION": "LOAD AND SAVE SUBROUTINES",
    # Apple monitor page zero (A1L=$3C, A2L=$3E) -> Lynx driver symbols
    "ZP": {"^O74": "A1L", "^O76": "A2L"},
}

# PUSHF pops its caller's return address and increments only the low byte
# ("INC INDEX1") before jumping back through it.  A "JSR PUSHF" at $xxFD
# pushes $xxFF and returns to $xx00 instead of $xx00+256.  The original
# layouts happened to avoid this; for the Lynx a NOP is assembled in front of
# such a JSR only when it would land on $xxFD (FORPSH is entered by JMP with
# INDEX1 set explicitly, so it is safe).
LYNX_PAGE_GUARD = ("PUSHF", "PUSHF1")
PAGE_GUARD_LINES = [
    "\t#IF <{*}=$FD\t\t;LYNX: PUSHF INCREMENTS ONLY THE LOW BYTE OF THE",
    "\tNOP\t\t\t;LYNX: RETURN ADDRESS, KEEP IT OFF $XXFF.",
    "\t#ENDIF",
]

# Hook insertions: (label of statement, lines to emit after it)
LYNX_PATCHES_AFTER_LABEL = {
    "INCHR": ["\tJSR\tCQINCH\t\t;LYNX: GET A CHARACTER FROM THE LYNX DRIVER."],
}

# ---------------------------------------------------------------------------
# Mnemonics
# ---------------------------------------------------------------------------

OPCODES = set("""ADC AND ASL BCC BCS BEQ BIT BMI BNE BPL BRK BVC BVS CLC CLD CLI CLV
CMP CPX CPY DEC DEX DEY EOR INC INX INY JMP JSR LDA LDX LDY LSR NOP ORA PHA PHP PLA
PLP ROL ROR RTI RTS SBC SEC SED SEI STA STX STY TAX TAY TSX TXA TXS TYA""".split())

BRANCHES = {"BCC", "BCS", "BEQ", "BMI", "BNE", "BPL", "BVC", "BVS"}

BRANCH_ALWAYS = {"BCCA": "BCC", "BCSA": "BCS", "BEQA": "BEQ", "BNEA": "BNE",
                 "BMIA": "BMI", "BPLA": "BPL", "BVCA": "BVC", "BVSA": "BVS"}

# Helper macros from m6502.asm re-expressed as HandyAsm macros.
HANDY_MACROS = """\
* ---------------------------------------------------------------------------
* HandyAsm versions of the MACRO-10 helper macros defined in m6502.asm.
* ---------------------------------------------------------------------------
	#MACRO	LDWD		; load word into [Y,A]
	LDA	?0
	LDY	?0+1
	#ENDM
	#MACRO	LDWDI		; load immediate word into [Y,A]
	LDA	#<{?0}
	LDY	#>{?0}
	#ENDM
	#MACRO	LDWX		; load word into [X,A]
	LDA	?0
	LDX	?0+1
	#ENDM
	#MACRO	LDWXI
	LDA	#<{?0}
	LDX	#>{?0}
	#ENDM
	#MACRO	LDXY		; load word into [Y,X]
	LDX	?0
	LDY	?0+1
	#ENDM
	#MACRO	LDXYI
	LDX	#<{?0}
	LDY	#>{?0}
	#ENDM
	#MACRO	STWD		; store [Y,A]
	STA	?0
	STY	?0+1
	#ENDM
	#MACRO	STWX		; store [X,A]
	STA	?0
	STX	?0+1
	#ENDM
	#MACRO	STXY		; store [Y,X]
	STX	?0
	STY	?0+1
	#ENDM
	#MACRO	CLR
	LDA	#0
	STA	?0
	#ENDM
	#MACRO	COM
	LDA	?0
	EOR	#$FF
	STA	?0
	#ENDM
	#MACRO	PULWD
	PLA
	STA	?0
	PLA
	STA	?0+1
	#ENDM
	#MACRO	PSHWD
	LDA	?0+1
	PHA
	LDA	?0
	PHA
	#ENDM
	#MACRO	JEQ		; long branch if equal
	BNE	*+5
	JMP	?0
	#ENDM
	#MACRO	JNE		; long branch if not equal
	BEQ	*+5
	JMP	?0
	#ENDM
	#MACRO	SYNCHK		; check for the character in the argument
	LDA	#?0
	JSR	SYNCHR
	#ENDM
	#MACRO	ACRLF
	.BY	13,10
	#ENDM
	#MACRO	SKIP1		; BIT zero page trick, skips next 1-byte instruction
	.BY	$24
	#ENDM
	#MACRO	SKIP2		; BIT absolute trick, skips next 2-byte instruction
	.BY	$2C
	#ENDM
	#MACRO	ADR		; 16 bit address, low byte first
	.WO	?0
	#ENDM
"""

MACRO_NAMES = {"LDWD", "LDWDI", "LDWX", "LDWXI", "LDXY", "LDXYI", "STWD", "STWX",
               "STXY", "CLR", "COM", "PULWD", "PSHWD", "JEQ", "JNE", "SYNCHK",
               "ACRLF", "SKIP1", "SKIP2", "ADR"}

COND_KEYWORDS = ("IFE", "IFN", "IFDEF", "IFNDEF", "IF1", "IF2", "IFDIF", "IFIDN")
IGNORED_DIRECTIVES = {"TITLE", "SEARCH", "SALL", "XLIST", "LIST", "PRINTX",
                      "PURGE", "END", "PAGE", "SUBTTL"}


class TranslateError(Exception):
    pass


def sym6(name):
    """MACRO-10 symbols are significant to 6 characters (RADIX-50)."""
    return name[:6]


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

class Stmt:
    __slots__ = ("text", "comment", "line")

    def __init__(self, text, comment, line):
        self.text = text
        self.comment = comment
        self.line = line


class Cond:
    __slots__ = ("kind", "expr", "body", "line")

    def __init__(self, kind, expr, line):
        self.kind = kind
        self.expr = expr
        self.body = []
        self.line = line


class CommentLine:
    __slots__ = ("text", "line")

    def __init__(self, text, line):
        self.text = text
        self.line = line


COND_OPEN_RE = re.compile(
    r"^\s*(?:([A-Z0-9$%.]+)::?\s*)?(IFE|IFN|IFDEF|IFNDEF|IF1|IF2|IFDIF|IFIDN|DEFINE|REPEAT|IRPC)\b(.*)$",
    re.S)


def parse(text):
    """Build a tree of Stmt/Cond/CommentLine nodes from the MACRO-10 source."""
    lines = text.split("\n")
    root = []
    stack = [root]           # open bodies
    i = 0
    n = len(lines)

    def emit(node):
        stack[-1].append(node)

    while i < n:
        raw = lines[i]
        lineno = i + 1
        i += 1

        # Multi-line COMMENT <delim> ... <delim> blocks
        m = re.match(r"^\s*COMMENT\s+(\S)", raw)
        if m:
            delim = m.group(1)
            rest = raw[m.end():]
            emit(CommentLine(raw, lineno))
            if delim in rest:
                continue
            while i < n:
                emit(CommentLine(lines[i], i + 1))
                i += 1
                if delim in lines[i - 1]:
                    break
            continue

        # Separate comment (first ';' outside quotes)
        # (the DT macro body contains a lone '"' inside <"> - neutralise it,
        # DEFINE bodies are never emitted anyway)
        code, comment = split_comment(raw.replace('<">', "<QUOTE>"))
        if not code.strip():
            emit(CommentLine(raw, lineno))
            continue

        scan_line(code, comment, lineno, stack)

    if len(stack) != 1:
        raise TranslateError("unbalanced conditional brackets at EOF (depth %d)" % (len(stack) - 1))
    return root


def split_comment(raw):
    """Split off the ';' comment and upper-case the code part outside quotes
    (MACRO-10 is case insensitive for symbols and pseudo-ops)."""
    inq = False
    code = []
    for idx, ch in enumerate(raw):
        if ch == '"':
            inq = not inq
            code.append(ch)
        elif ch == ";" and not inq:
            return "".join(code), raw[idx:]
        else:
            code.append(ch if inq else ch.upper())
    return "".join(code), ""


def scan_line(code, comment, lineno, stack):
    """Split one source line into statements and conditional open/close events."""
    pos = 0
    cur = ""
    exprdepth = 0
    inq = False
    pending_comment = comment

    def flush(force=False):
        nonlocal cur, pending_comment
        if cur.strip() or (force and pending_comment):
            stack[-1].append(Stmt(cur.rstrip(), pending_comment, lineno))
            pending_comment = ""
        cur = ""

    while pos < len(code):
        ch = code[pos]
        if inq:
            cur += ch
            if ch == '"':
                inq = False
            pos += 1
            continue
        if ch == '"':
            inq = True
            cur += ch
            pos += 1
            continue
        if ch == "<":
            m = COND_OPEN_RE.match(cur)
            if m and exprdepth == 0 and cond_header_complete(m.group(2), m.group(3)):
                label, kind, rest = m.group(1), m.group(2), m.group(3)
                if label:
                    stack[-1].append(Stmt(label + ":", "", lineno))
                expr = rest.strip().rstrip(",").strip()
                node = Cond(kind, expr, lineno)
                stack[-1].append(node)
                stack.append(node.body)
                cur = ""
                pos += 1
                continue
            exprdepth += 1
            cur += ch
            pos += 1
            continue
        if ch == ">":
            if exprdepth > 0:
                exprdepth -= 1
                cur += ch
                pos += 1
                continue
            flush()
            if len(stack) == 1:
                raise TranslateError("unexpected '>' at line %d" % lineno)
            stack.pop()
            pos += 1
            continue
        cur += ch
        pos += 1
    flush(force=True)
    if pending_comment:
        # comment at end of a line that only closed a conditional
        stack[-1].append(CommentLine("\t\t\t\t" + pending_comment, lineno))


def cond_header_complete(kind, rest):
    """True when the text between the keyword and '<' is a complete header
    (balanced angle brackets and ending in a comma, or nothing for IF1/IF2)."""
    depth = 0
    for ch in rest:
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
    if depth != 0:
        return False
    r = rest.strip()
    if r == "":
        return kind in ("IF1", "IF2")
    return r.endswith(",")


# ---------------------------------------------------------------------------
# Expression handling
# ---------------------------------------------------------------------------

class Translator:
    def __init__(self, overrides, extra_defs, patches, externals, lynx=True):
        self.overrides = overrides
        self.extra_defs = extra_defs
        self.patches = patches
        self.externals = externals
        self.lynx = lynx
        self.radix = 10
        self.symbols = {}          # constant symbol values known at translation time
        self.labels = set()        # every label defined in live code
        self.assign_counts = {}    # how often each symbol is assigned (for .EQ vs .SE)
        self.out = []
        self.warnings = []
        self.q = None
        self.extras_emitted = False
        self.in_macro_def = 0
        self.zero_page = True      # before ORG ROMLOC
        self.zero_page_labels = set()
        self.apple_io = 0          # >0: inside "IFN DISKO" (see LYNX_APPLE_IO)
        self.apple_section = False # in the LOAD AND SAVE SUBROUTINES section

    # ----- numbers / expressions -------------------------------------------

    def number_value(self, tok):
        """Return int value of a MACRO-10 numeric literal."""
        if tok.startswith("^O"):
            return int(tok[2:], 8)
        if tok.startswith("^D"):
            return int(tok[2:], 10)
        if tok.startswith("^B"):
            return int(tok[2:], 2)
        if self.radix == 8:
            if any(c in "89" for c in tok):
                # MACRO-10 falls back to decimal in this case
                self.warnings.append("octal radix literal with 8/9 treated as decimal: %s" % tok)
                return int(tok, 10)
            return int(tok, 8)
        return int(tok, 10)

    def fmt_number(self, value, tok):
        """Render a literal: keep decimal if it was decimal, hex otherwise."""
        if tok.startswith("^O") or (self.radix == 8 and not any(c in "89" for c in tok)):
            return "$%02X" % value
        return str(value)

    TOKEN_RE = re.compile(r'(\^[ODB][0-9]+|[0-9]+|"[^"]*"|[A-Z][A-Z0-9$.]*|\.|<|>|[-+*/&!,()#]|\s+)')

    def translate_expr(self, expr, in_macro_arg=False):
        """Convert a MACRO-10 expression to HandyAsm syntax."""
        out = []
        pos = 0
        expr = expr.strip()
        while pos < len(expr):
            m = self.TOKEN_RE.match(expr, pos)
            if not m:
                raise TranslateError("cannot tokenize expression: %r" % expr)
            tok = m.group(0)
            pos = m.end()
            if tok.isspace():
                continue
            if tok[0] == '"':
                out.append(self.char_const(tok, in_macro_arg))
            elif tok[0].isdigit() or tok.startswith("^"):
                out.append(self.fmt_number(self.number_value(tok), tok))
            elif tok == "<":
                out.append("{")
            elif tok == ">":
                out.append("}")
            elif tok == "!":
                out.append("|")
            elif tok == ".":
                out.append("*")
            elif tok in "()":
                out.append("{" if tok == "(" else "}")
            else:
                out.append(sym6(tok))
        return "".join(out)

    def char_const(self, tok, in_macro_arg):
        s = tok[1:-1]
        if len(s) != 1:
            raise TranslateError("multi character constant %r not supported" % tok)
        ch = s[0]
        if ch.isalnum() and not in_macro_arg:
            return "'%s'" % ch
        return str(ord(ch))

    def const_eval(self, expr):
        """Evaluate a MACRO-10 expression with the known constant symbols, or None."""
        e = expr.strip()
        # tokens -> python
        py = []
        pos = 0
        while pos < len(e):
            m = self.TOKEN_RE.match(e, pos)
            if not m:
                return None
            tok = m.group(0)
            pos = m.end()
            if tok.isspace():
                continue
            if tok[0] == '"':
                if len(tok) != 3:
                    return None
                py.append(str(ord(tok[1])))
            elif tok[0].isdigit() or tok.startswith("^"):
                py.append(str(self.number_value(tok)))
            elif tok == "<" or tok == "(":
                py.append("(")
            elif tok == ">" or tok == ")":
                py.append(")")
            elif tok == "!":
                py.append("|")
            elif tok in "+-*/&":
                py.append("//" if tok == "/" else tok)
            elif tok == ".":
                return None
            else:
                tok = sym6(tok)
                if tok not in self.symbols:
                    return None
                py.append(str(self.symbols[tok]))
        try:
            return int(eval("".join(py), {"__builtins__": {}}, {}))
        except Exception:
            return None

    # ----- conditionals -----------------------------------------------------

    def cond_true(self, node):
        k = node.kind
        if k == "IF1":
            return True
        if k == "IF2":
            return False
        if k in ("IFDEF", "IFNDEF"):
            name = sym6(node.expr.strip())
            defined = name in self.symbols or name in self.labels
            return defined if k == "IFDEF" else not defined
        if k in ("IFE", "IFN"):
            if self.lynx and (self.apple_io or self.apple_section) and "REALIO" in node.expr:
                saved = self.symbols.get("REALIO")
                self.symbols["REALIO"] = LYNX_APPLE_IO["REALIO"]
                try:
                    v = self.const_eval(node.expr)
                finally:
                    self.symbols["REALIO"] = saved
            else:
                v = self.const_eval(node.expr)
            if v is None:
                raise TranslateError("cannot evaluate conditional %s %s at line %d" %
                                     (k, node.expr, node.line))
            return (v == 0) if k == "IFE" else (v != 0)
        raise TranslateError("unsupported conditional %s at line %d" % (k, node.line))

    # ----- main walk --------------------------------------------------------

    def prescan(self, nodes):
        """Count assignments to decide between .EQ and .SE."""
        for node in nodes:
            if isinstance(node, Cond):
                if node.kind in ("DEFINE", "IRPC"):
                    continue
                if node.kind == "REPEAT":
                    self.prescan(node.body)
                    continue
                if self.cond_true_prescan(node):
                    self.prescan(node.body)
            elif isinstance(node, Stmt):
                lm = self.LABEL_RE.match(node.text) if node.text and not node.text[0].isspace() else None
                if lm:
                    self.labels.add(sym6(lm.group(1)))
                m = re.match(r"^\s*([A-Z][A-Z0-9$]*)\s*(==|=)\s*(.*)$", node.text)
                if m:
                    name = sym6(m.group(1))
                    self.assign_counts[name] = self.assign_counts.get(name, 0) + 1
                    v = self.const_eval(m.group(3))
                    if name in self.overrides:
                        v = self.overrides[name]
                    if v is not None:
                        self.symbols[name] = v
                m = re.match(r"^\s*RADIX\s+(\d+)", node.text)
                if m:
                    self.radix = int(m.group(1))

    def cond_true_prescan(self, node):
        try:
            return self.cond_true(node)
        except TranslateError:
            return False

    def run(self, nodes):
        self.prescan(nodes)
        # reset for the real pass
        self.symbols = {}
        self.radix = 10
        self.walk(nodes)

    def walk(self, nodes):
        for node in nodes:
            if isinstance(node, CommentLine):
                self.emit_comment_line(node.text)
            elif isinstance(node, Cond):
                self.handle_cond(node)
            else:
                self.handle_stmt(node)

    def handle_cond(self, node):
        if node.kind == "DEFINE":
            m = re.match(r"^\s*([A-Z][A-Z0-9]*)", node.expr)
            name = m.group(1) if m else "?"
            if name not in MACRO_NAMES and name not in BRANCH_ALWAYS and name not in ("DT", "DC", "DCI", "DCE", "INCW", "ROR"):
                self.warnings.append("unknown macro definition %s at line %d" % (name, node.line))
            self.out.append("* (MACRO-10 DEFINE %s omitted; see HandyAsm macro definitions above)" % name)
            return
        if node.kind == "IRPC":
            return
        if node.kind == "REPEAT":
            count = self.const_eval(node.expr)
            if count is None:
                raise TranslateError("REPEAT count not constant at line %d" % node.line)
            for _ in range(count):
                self.walk(node.body)
            return
        if self.cond_true(node):
            disko = node.kind == "IFN" and node.expr.strip() == "DISKO"
            self.apple_io += disko
            self.walk(node.body)
            self.apple_io -= disko

    def emit_comment_line(self, text):
        t = text.rstrip()
        if not t.strip():
            self.out.append("")
            return
        if t.lstrip().startswith(";"):
            self.out.append(t)
        else:
            self.out.append("* " + t)

    # ----- statements -------------------------------------------------------

    LABEL_RE = re.compile(r"^([A-Z$%][A-Z0-9$%.]*)::?(?=\s|$)")

    def handle_stmt(self, stmt):
        text = stmt.text
        comment = stmt.comment.rstrip()
        label = None
        m = self.LABEL_RE.match(text.lstrip()) if text and not text[0].isspace() else None
        if m:
            label = sym6(m.group(1))
            text = text.lstrip()[m.end():]
        body = text.strip()
        if self.lynx and self.apple_section:
            for old, new in LYNX_APPLE_IO["ZP"].items():
                pat = re.escape(old) + r"(?![0-7])"
                if re.search(pat, body):
                    body = re.sub(pat, new, body)
                    c = comment.lstrip(";").strip()
                    comment = ";" + (c + " " if c else "") + "(LYNX: WAS %s)" % old

        if body.startswith(".XCREF") or body.startswith(".CREF"):
            self.out.append("* " + body)
            return

        if label and label.startswith("$"):
            self.out.append("* %s%s" % (label, ("\t" + comment) if comment else ""))
            label = None
        if label and label in self.patches and not body:
            self.emit_line(label, "", "", comment)
            self.out.extend(self.patches[label])
            return

        if not body:
            if label:
                self.emit_line(label, "", "", comment)
            elif comment:
                self.out.append("\t\t\t\t" + comment)
            return

        # assignments
        m = re.match(r"^([A-Z][A-Z0-9$]*)\s*(==|=)\s*(.*)$", body)
        if m and not label:
            self.handle_assign(sym6(m.group(1)), m.group(3), comment, stmt.line)
            return

        parts = body.split(None, 1)
        op = parts[0].upper()
        operand = parts[1].strip() if len(parts) > 1 else ""

        # second label on the same line: "LABEL: OP ..." already handled; "A: B:"?
        if op.endswith(":") and not operand:
            # label-only text after another label (rare)
            self.emit_line(label, "", "", comment)
            self.emit_line(op[:-1], "", "", "")
            return

        if op in IGNORED_DIRECTIVES:
            self.emit_ignored(label, op, operand, comment)
            return
        if op == "RADIX":
            self.radix = int(operand)
            self.out.append("* RADIX %s%s" % (operand, ("\t" + comment) if comment else ""))
            return
        if op == "ORG":
            v = self.const_eval(operand)
            if v is None:
                raise TranslateError("ORG with non-constant operand at line %d" % stmt.line)
            if v >= 0x100 and operand.strip() != "255":
                self.zero_page = False
            if operand.strip() == "255":
                self.emit_line("ZPEND", ".EQ", "*", ";LYNX: END OF BASIC'S PAGE ZERO VARIABLES.")
            self.emit_line(label, ".OR", self.translate_expr(operand), comment)
            return
        if op == "BLOCK":
            self.emit_line(label, ".DS", self.translate_expr(operand), comment)
            return
        if op == "EXP":
            self.emit_line(label, ".BY", self.translate_list(operand), comment)
            return
        if op == "XWD":
            # XWD left,right : only the right half is a 6502 byte
            right = operand.split(",")[1]
            self.emit_line(label, ".BY", self.translate_expr(right), comment)
            return
        if op in ("DT", "DC", "DCI", "DCE") or re.match(r'^(DT|DC|DCI|DCE)"', body):
            self.handle_string(label, body, comment, stmt.line)
            return
        if op == "ADR":
            arg = operand.strip()
            if arg.startswith("(") and arg.endswith(")"):
                arg = arg[1:-1]
            self.emit_line(label, "ADR", self.translate_expr(arg, in_macro_arg=True), comment)
            return
        if re.match(r"^ADR\(", op):
            arg = body[4:body.rindex(")")]
            self.emit_line(label, "ADR", self.translate_expr(arg, in_macro_arg=True), comment)
            return
        if op[0].isdigit() or op.startswith("^") or op[0] == '"':
            # bare data byte(s)
            self.emit_line(label, ".BY", self.translate_list(body), comment)
            return
        if op in MACRO_NAMES:
            self.emit_line(label, op, self.translate_expr(operand, in_macro_arg=True), comment)
            return
        if op in BRANCH_ALWAYS:
            self.emit_line(label, BRANCH_ALWAYS[op], self.translate_expr(operand), comment)
            return
        if op in ("TJSR", "HRRZ", "JRST", "HRLI", "INCW"):
            raise TranslateError("PDP-10 only construct %s at line %d" % (op, stmt.line))
        if (op not in OPCODES and op != "JMPD"
                and not (len(op) > 3 and op[:3] in OPCODES and op[3:] in ("I", "DY", "X", "Y", "D"))):
            # a bare expression used as a data byte, e.g. "LINWID: LINLEN"
            self.emit_line(label, ".BY", self.translate_list(body), comment)
            return
        self.handle_instruction(label, op, operand, comment, stmt.line)

    def emit_ignored(self, label, op, operand, comment):
        if label:
            self.emit_line(label, "", "", "")
        if op == "SUBTTL":
            self.apple_section = (
                bool(self.symbols.get("DISKO"))
                and operand.strip().rstrip(".") == LYNX_APPLE_IO["SECTION"]
            )
            self.out.append("")
            self.out.append("* " + "=" * 75)
            self.out.append("* === %s" % operand.strip())
            self.out.append("* " + "=" * 75)
        elif op == "PAGE":
            self.out.append("")
        else:
            self.out.append("* %s %s%s" % (op, operand, ("\t" + comment) if comment else ""))

    def handle_assign(self, name, expr, comment, line):
        self.assign_counts.setdefault(name, 1)
        directive = ".EQ" if self.assign_counts[name] == 1 else ".SE"
        if name in self.overrides:
            v = self.overrides[name]
            if v is None:
                self.out.append("* %s=%s\t;LYNX: PROVIDED BY THE LYNX DRIVER (basic.src)." % (name, expr.strip()))
                return
            orig = self.const_eval(expr)
            self.symbols[name] = v
            if orig == v:
                self.emit_line(name, directive, self.fmt_value(v), comment)
            else:
                note = "(LYNX: WAS %s)" % expr.strip()
                c = comment.lstrip(";").strip()
                self.emit_line(name, directive, self.fmt_value(v), ";" + (c + " " if c else "") + note)
            return
        v = self.const_eval(expr)
        if v is not None:
            self.symbols[name] = v
            self.emit_line(name, directive, self.fmt_value(v), comment)
        else:
            self.emit_line(name, directive, self.translate_expr(expr), comment)
        if name == "Q" and v is not None:
            self.q = v

    def fmt_value(self, v):
        if v < 0:
            return str(v)
        if v >= 256 and (v % 256 == 0 or v > 1000):
            return "$%04X" % v
        return str(v)

    def handle_string(self, label, body, comment, line):
        m = re.match(r'^(DT|DC|DCI|DCE)\s*\(?"([^"]*)"\)?\s*$', body)
        if not m:
            raise TranslateError("cannot parse string statement %r at line %d" % (body, line))
        kind, s = m.group(1), m.group(2)
        s = s.replace("\\", "\\\\")
        if kind == "DT":
            self.emit_line(label, ".AS", '"%s"' % s, comment)
            return
        if kind == "DCI":
            self.q = (self.q if self.q is not None else 127) + 1
            self.symbols["Q"] = self.q
        elif kind == "DCE":
            self.q = (self.q if self.q is not None else -2) + 2
            self.symbols["Q"] = self.q
        self.emit_line(label, ".AT", '"%s"' % s, comment)

    def translate_list(self, operand):
        return ",".join(self.translate_expr(p) for p in operand.split(","))

    def handle_instruction(self, label, op, operand, comment, line):
        operand = operand.rstrip(",").strip()   # "LDA ERRTAB,X," -> "ERRTAB,X"
        base = op
        mode = ""
        if op in OPCODES:
            base = op
        elif op == "JMPD":
            base, mode = "JMP", "IND"
        elif len(op) > 3 and op[:3] in OPCODES and op[3:] in ("I", "DY", "X", "Y", "D"):
            base, mode = op[:3], op[3:]
        else:
            raise TranslateError("unknown opcode/macro %r at line %d" % (op, line))

        if base in ("ASL", "LSR", "ROL", "ROR", "INC", "DEC") and operand.upper() in ("A", ""):
            self.emit_line(label, base, "A" if operand else "", comment)
            return
        if not operand:
            self.emit_line(label, base, "", comment)
            return

        index = ""
        m = re.match(r"^(.*),\s*([XY])$", operand)
        if m:
            operand, index = m.group(1), m.group(2)
        expr = self.translate_expr(operand)
        if self.lynx and base == "JSR" and expr in LYNX_PAGE_GUARD:
            if label:
                self.emit_line(label, "", "", "")
                label = None
            self.out.extend(PAGE_GUARD_LINES)
        if mode == "I":
            text = "#" + expr
        elif mode == "DY":
            text = "(%s),Y" % expr
        elif mode == "IND":
            text = "(%s)" % expr
        elif mode == "X":
            text = "%s,X" % expr
        elif mode == "Y":
            text = "%s,Y" % expr
        else:
            text = expr + ((",%s" % index) if index else "")
        self.emit_line(label, base, text, comment)

    # ----- output helpers ---------------------------------------------------

    def zero_page_size(self, op, operand):
        """Number of bytes a page zero statement assembles to, or None if it
        emits nothing."""
        if op == ".BY":
            return len(operand.split(","))
        if op == "ADR":
            return 2
        if op not in OPCODES:
            if op in ("", ".DS", ".EQ", ".SE", ".OR"):
                return None
            raise TranslateError("cannot reserve page zero space for %s %s" % (op, operand))
        if op in ("JMP", "JSR"):
            return 3
        if op in BRANCHES or operand.startswith("#"):
            return 2
        if operand in ("", "A"):
            return 1
        m = re.match(r"^(\d+)$|^([A-Z][A-Z0-9]*)(?:\+\d+)?$", operand)
        if m and m.group(1):
            return 2 if int(operand) < 256 else 3
        if m and m.group(2) in self.zero_page_labels:
            return 2
        raise TranslateError("cannot reserve page zero space for %s %s" % (op, operand))

    def emit_line(self, label, op, operand, comment):
        if self.zero_page and self.overrides.get("ROMSW"):
            if label:
                self.zero_page_labels.add(label)
            size = self.zero_page_size(op, operand)
            if size is not None:
                c = comment.lstrip(";").strip()
                comment = ";%s(LYNX: WAS %s)" % (c + " " if c else "", (op + " " + operand).strip())
                op, operand = ".DS", str(size)
        if self.extra_defs and not self.extras_emitted and op in ("", ".OR") and label is None:
            pass
        parts = []
        parts.append(label if label else "")
        if op:
            parts.append(op)
            if operand:
                parts.append(operand)
        line = "\t".join(parts)
        if comment:
            c = comment if comment.startswith(";") else ";" + comment
            if op or label:
                pad = max(1, 4 - (len(line.expandtabs(8)) // 8))
                line = line + "\t" * pad + c
            else:
                line = "\t\t\t\t" + c
        self.out.append(line.rstrip())

    def emit_extra_defs(self):
        if self.extras_emitted:
            return
        self.extras_emitted = True
        self.out.append("")
        self.out.append("* ---- LYNX: additional equates for the REALIO=6 configuration ----")
        for name, expr, comment in self.extra_defs:
            v = self.const_eval(expr)
            if v is not None:
                self.symbols[name] = v
            self.emit_line(name, ".EQ", self.translate_expr(expr), ";" + comment)
        self.out.append("* The following symbols are provided by the Lynx driver (basic.src):")
        self.out.append("*   " + ", ".join(self.externals))
        self.out.append("")


def apply_lynx_fixups(trans, nodes):
    """Walk hook: emit the extra Lynx equates right before the first DEFINE."""
    orig_handle_cond = trans.handle_cond

    def handle_cond(node):
        if node.kind == "DEFINE":
            trans.emit_extra_defs()
        orig_handle_cond(node)
    trans.handle_cond = handle_cond


HEADER = """\
* ===========================================================================
* === m6502.src - Microsoft BASIC M6502 8K VER 1.1, Atari Lynx configuration
* ===========================================================================
*
* GENERATED FILE - DO NOT EDIT.  Produced by tools/lynx/m10toasm.py from the
* unmodified original m6502.asm (PDP-10 MACRO-10 syntax).  Conditional
* assembly has been resolved for REALIO=6 (Atari Lynx); comments and labels
* are those of the original source.  Lynx specific insertions are tagged
* with ";LYNX:".
*
* Copyright 1976, 1977, 1978 by Microsoft.  See LICENSE in the repository.
* ===========================================================================

"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="m6502.asm (MACRO-10 source)")
    ap.add_argument("output", help="HandyAsm .src output")
    ap.add_argument("--define", "-D", action="append", default=[],
                    help="override a switch, e.g. -D LINLEN=40")
    args = ap.parse_args()

    overrides = dict(LYNX_OVERRIDES)
    for d in args.define:
        k, v = d.split("=")
        overrides[k.strip()] = int(v, 0)

    src = open(args.input, encoding="latin-1").read()
    nodes = parse(src)
    trans = Translator(overrides, LYNX_EXTRA_DEFS, LYNX_PATCHES_AFTER_LABEL, LYNX_EXTERNALS)
    apply_lynx_fixups(trans, nodes)
    trans.run(nodes)
    lines = trans.out

    with open(args.output, "w", newline="\n") as f:
        f.write(HEADER)
        f.write(HANDY_MACROS)
        f.write("\n")
        f.write("\n".join(lines))
        f.write("\n")

    for w in trans.warnings:
        print("warning: " + w, file=sys.stderr)
    print("wrote %s (%d lines)" % (args.output, len(lines)))


if __name__ == "__main__":
    main()
