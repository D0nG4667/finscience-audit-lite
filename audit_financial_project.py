"""Institutional financial project & deliverable hygiene gate (9 automated checks).

Zero-dependency Python 3.11+ CLI for pre-commit hooks, CI pipelines, and AI
coding agents.

Usage:
    python audit_financial_project.py
    python audit_financial_project.py --root path/to/project --author "Jane Doe"
    python audit_financial_project.py --format json
    python audit_financial_project.py --list-checks

Author resolution priority:
    1. `--author` CLI flag
    2. `FINSCIENCE_AUTHOR` environment variable
    3. `finscience.toml` (`[project].author`)
    4. `pyproject.toml` (`[tool.finscience].author` or `[project.authors][0].name`)
    5. Default fallback (`"Financial Analytics Team"`)
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tokenize
import tomllib
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

DEFAULT_AUTHOR = "Financial Analytics Team"
DEFAULT_MAX_TRACKED_DATA_MB = 5.0
DEFAULT_CURRENCY_SYMBOLS: tuple[str, ...] = ("$", "€", "£", "₦")
DEFAULT_THEME_FILES: frozenset[str] = frozenset({"theme.py"})
MAX_OOXML_MEMBER_BYTES = 20 * 1024 * 1024  # 20 MB cap against zip-bomb XML

SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        "scratch",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        "dist",
        "build",
    }
)

TEXT_SCAN_DIRS: tuple[str, ...] = (
    "src",
    "app",
    "scripts",
    "docs",
    "reports",
    "dashboard",
    "notebooks",
)
SECRET_EXTRA_DIRS: tuple[str, ...] = ("tests", ".github", "config")
TEXT_SUFFIXES: frozenset[str] = frozenset({".py", ".md", ".html", ".svg", ".ipynb", ".toml"})
SECRET_SCAN_SUFFIXES: frozenset[str] = TEXT_SUFFIXES | frozenset(
    {".json", ".yaml", ".yml", ".ini", ".cfg", ".sh", ".ps1"}
)
OFFICE_SUFFIXES: frozenset[str] = frozenset({".xlsx", ".pptx"})
PROSE_TARGET_SUFFIXES: frozenset[str] = frozenset({".md", ".html", ".ipynb"})
DATA_FILE_SUFFIXES: frozenset[str] = frozenset(
    {".csv", ".tsv", ".parquet", ".xlsx", ".xls", ".jsonl"}
)
ALLOWED_ENV_NAMES: frozenset[str] = frozenset({".env.example", ".env.template", ".env.sample"})

HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}\b")
EXCEL_ERR_TOKENS: frozenset[str] = frozenset(
    {"#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!"}
)
STALE_OFFICE_CREATORS: tuple[str, ...] = ("openpyxl", "Steve Canny", "python-pptx")

# Raw database category labels like Media_and_Entertainment or Other_Tech
RAW_SNAKE_LABEL_RE = re.compile(r"\b[A-Z][a-z]+_[A-Za-z][A-Za-z0-9_]*\b")
SVG_TEXT_RE = re.compile(r"<text\b[^>]*>(.*?)</text>", re.IGNORECASE | re.DOTALL)
SVG_INNER_TAG_RE = re.compile(r"<[^>]+>")
FENCED_CODE_RE = re.compile(r"(```|~~~).*?\1", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
MD_LINK_TARGET_RE = re.compile(r"\]\([^)]+\)")
URL_RE = re.compile(r"https?://\S+")

# High-confidence secret / credential patterns (never commit to git)
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("API secret key (sk-*)", re.compile(r"\bsk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{20,}\b")),
    ("GitHub token (gh*_*)", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("AWS access key (AKIA*)", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google API key (AIza*)", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    (
        "Private key header",
        re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
    ),
)

# High-confidence PII patterns scanned strictly in executive reports and Gold outputs
SSN_RE = re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")
CARD_CANDIDATE_RE = re.compile(r"(?<![.\d])(?:\d[ -]?){14,18}\d(?![.\d])")
CARD_IIN_RE = re.compile(
    r"^(?:4\d{15}|5[1-5]\d{14}|2(?:22[1-9]|2[3-9]\d|[3-6]\d{2}|7[01]\d|720)\d{12}"
    r"|3[47]\d{13}|6(?:011|5\d{2})\d{12}|5061\d{12,15}|62\d{14,17})$"
)

# Universal AI tells, accounting misnomers, and framework leaks in executive deliverables
DEFAULT_BANNED_PROSE_PHRASES: tuple[str, ...] = (
    "balance sheet crisis",
    "gaap revenue",
    "@st.fragment",
    "polars ledger",
    "scqa synthesis",
    "forensic verdict",
    "delve into",
    "delving into",
    "in today's rapidly evolving",
    "serves as a testament",
    "testament to",
    "game-changer",
    "unlock seamless",
    "fostering seamless",
    "pivotal journey",
    "holistic tapestry",
    "stochastically exceed",
    "supra-max",
)

SSOT_ANCHOR_KEYS: frozenset[str] = frozenset(
    {
        "failed_fee_usd",
        "total_revenue_usd",
        "headline_loss_usd",
        "base_recovery_usd",
        "p50_recovery_usd",
        "npv_usd",
        "headline_value",
        "net_present_value",
    }
)

CHECK_DESCRIPTIONS: tuple[tuple[str, str], ...] = (
    ("em_dash", "Zero em-dashes (U+2014) across source, docs, SVGs, notebooks, and Office XML"),
    ("palette_ssot", "Zero hardcoded hex/RGBColor literals outside governed theme module(s)"),
    ("executive_prose", "Zero AI cliches, accounting misnomers, or framework leaks in prose"),
    ("excel_formulas", "Live Excel formulas present with zero error cells (#REF!, #DIV/0!, etc.)"),
    ("author_metadata", "Native author metadata stamped across PDF, XLSX, PPTX, and HTML"),
    ("raw_labels", "Zero raw Title_Case_Underscore database labels in SVGs or Markdown tables"),
    ("pii_secrets_data", "Zero .env files, hardcoded secrets, report PII, or oversized tracked data"),
    ("notebook_hygiene", "Zero unexecuted Jupyter code cells and zero error tracebacks"),
    ("ssot_parity", "Gold executive_metrics.json headline anchors reconcile with Markdown reports"),
)
VALID_CHECK_IDS: frozenset[str] = frozenset(cid for cid, _ in CHECK_DESCRIPTIONS)


@dataclass(frozen=True)
class AuditConfig:
    """Resolved immutable configuration for a single audit run."""

    author: str
    max_tracked_data_mb: float
    banned_phrases: tuple[str, ...]
    allowed_phrases: tuple[str, ...]
    currency_symbols: tuple[str, ...]
    theme_files: frozenset[str]
    ignore_paths: tuple[str, ...]
    config_errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class AuditFinding:
    """Structured single violation produced by an audit check."""

    check_id: str
    path: str
    message: str

    def format_text(self) -> str:
        """Render a concise single-line text representation."""
        return f"[{self.check_id}] {self.message}"

    def to_dict(self) -> dict[str, str]:
        """Serialize to JSON-compatible dictionary."""
        return {"check_id": self.check_id, "path": self.path, "message": self.message}


@dataclass(frozen=True)
class CheckResult:
    """Outcome summary for one audit check."""

    check_id: str
    label: str
    checked: int
    findings: tuple[AuditFinding, ...]
    skipped_by_flag: bool = False

    @property
    def status(self) -> str:
        """Return PASS, SKIP, or FAIL status tag."""
        if self.skipped_by_flag:
            return "SKIP_OPT"
        if self.findings:
            return "FAIL"
        return "SKIP" if self.checked == 0 else "PASS"

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible dictionary."""
        return {
            "check_id": self.check_id,
            "label": self.label,
            "status": self.status,
            "checked": self.checked,
            "finding_count": len(self.findings),
            "findings": [f.to_dict() for f in self.findings],
        }


@dataclass(frozen=True)
class AuditReport:
    """Complete structured report returned by `execute_audit`."""

    root: str
    author: str
    results: tuple[CheckResult, ...]
    config_errors: tuple[str, ...]

    @property
    def all_findings(self) -> list[AuditFinding]:
        """Flatten all findings across all checks."""
        return [f for res in self.results for f in res.findings]

    @property
    def passed(self) -> bool:
        """Return True iff there are zero config errors and zero check findings."""
        return not self.config_errors and not self.all_findings

    def to_dict(self) -> dict[str, Any]:
        """Serialize entire audit report to JSON-compatible dictionary."""
        return {
            "passed": self.passed,
            "root": self.root,
            "author": self.author,
            "config_errors": list(self.config_errors),
            "total_findings": len(self.all_findings),
            "checks": [r.to_dict() for r in self.results],
        }


class _HtmlMetaParser(HTMLParser):
    """Extract `<meta name=... content=...>` pairs regardless of attribute order or quoting."""

    def __init__(self) -> None:
        super().__init__()
        self.meta: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "meta":
            return
        attr_map = {k.lower(): (v or "").strip() for k, v in attrs}
        name = attr_map.get("name", "").lower()
        content = attr_map.get("content", "")
        if name and content:
            self.meta[name] = content


def _rel_posix(path: Path, root: Path) -> str:
    """Return a deterministic POSIX relative path string across all OSes."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _is_ignored(rel_posix: str, ignore_paths: tuple[str, ...]) -> bool:
    """Return True if a POSIX relative path matches any configured ignore prefix."""
    for prefix in ignore_paths:
        clean = prefix.strip().lstrip("./").rstrip("/")
        if not clean:
            continue
        if rel_posix == clean or rel_posix.startswith(f"{clean}/"):
            return True
    return False


def _is_office_temp_file(path: Path) -> bool:
    """Skip Microsoft Office lock/temp files (`~$Workbook.xlsx`)."""
    return path.name.startswith("~$")


def _walk_files(
    base_dir: Path,
    *,
    root: Path,
    ignore_paths: tuple[str, ...] = (),
    skip_dirs: frozenset[str] = SKIP_DIRS,
) -> Iterator[Path]:
    """Yield regular files under `base_dir` using pruned `os.walk`."""
    if not base_dir.exists():
        return
    for dirpath, dirnames, filenames in os.walk(base_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        cur_dir = Path(dirpath)
        for fname in sorted(filenames):
            p = cur_dir / fname
            if _is_office_temp_file(p):
                continue
            if ignore_paths and _is_ignored(_rel_posix(p, root), ignore_paths):
                continue
            yield p


def _iter_ooxml_xml(
    path: Path,
    *,
    prefix: str = "",
    exact_member: str | None = None,
    max_member_bytes: int = MAX_OOXML_MEMBER_BYTES,
) -> tuple[list[tuple[str, str]], str | None]:
    """Safely read XML members from `.xlsx`/`.pptx`, catching corrupt zips and size bombs."""
    members_out: list[tuple[str, str]] = []
    try:
        with zipfile.ZipFile(path, "r") as zf:
            for info in zf.infolist():
                name = info.filename
                if exact_member is not None:
                    if name != exact_member:
                        continue
                else:
                    if prefix and not name.startswith(prefix):
                        continue
                    if not name.endswith(".xml"):
                        continue
                if info.file_size > max_member_bytes:
                    mb = info.file_size / (1024 * 1024)
                    return [], f"OOXML member '{name}' exceeds {max_member_bytes // (1024 * 1024)} MB safety cap ({mb:.1f} MB)"
                raw = zf.read(info)
                members_out.append((name, raw.decode("utf-8", errors="ignore")))
    except (zipfile.BadZipFile, OSError) as exc:
        return [], f"Corrupt or unreadable Office archive ({type(exc).__name__}): {exc}"
    return members_out, None


def _load_phrase_file(root: Path, rel_entry: str) -> tuple[list[str], str | None]:
    """Load local `.txt` or `.json` banned-phrase file safely within `root`."""
    resolved_root = root.resolve()
    candidate = (resolved_root / rel_entry).resolve()
    if not candidate.is_relative_to(resolved_root):
        return [], f"Wordlist path escapes project root: {rel_entry!r}"
    if not candidate.is_file():
        return [], f"Configured banned_phrases_files entry not found: {rel_entry!r}"

    suffix = candidate.suffix.lower()
    try:
        raw = candidate.read_text(encoding="utf-8")
    except OSError as exc:
        return [], f"Unreadable wordlist file {rel_entry!r}: {exc}"

    phrases: list[str] = []
    if suffix == ".json":
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            return [], f"Invalid JSON wordlist {rel_entry!r}: {exc}"
        if isinstance(payload, list):
            for item in payload:
                if isinstance(item, str) and item.strip():
                    phrases.append(item.lower().strip())
        elif isinstance(payload, dict):
            # Support categorized JSON wordlists (e.g., {"metaphorical": [...], "formal": [...]})
            stack: list[Any] = list(payload.values())
            while stack:
                val = stack.pop()
                if isinstance(val, list):
                    for item in val:
                        if isinstance(item, str) and item.strip():
                            phrases.append(item.lower().strip())
                elif isinstance(val, dict):
                    stack.extend(val.values())
        else:
            return [], f"Unsupported JSON wordlist structure in {rel_entry!r} (expected list or dict)"
    else:
        for line in raw.splitlines():
            cleaned = line.strip()
            if not cleaned or cleaned.startswith("#"):
                continue
            phrases.append(cleaned.lower())

    return phrases, None


def _compile_phrase_pattern(phrase: str) -> re.Pattern[str]:
    """Compile case-insensitive word-boundary regex safe for punctuation-prefixed tokens."""
    escaped = re.escape(phrase)
    left = r"\b" if phrase[0].isalnum() else r"(?<!\w)"
    right = r"\b" if phrase[-1].isalnum() else r"(?!\w)"
    return re.compile(f"{left}{escaped}{right}", re.IGNORECASE)


def _load_toml_strict(path: Path) -> tuple[dict[str, Any], str | None]:
    """Read TOML file and return explicit error message if malformed."""
    if not path.is_file():
        return {}, None
    try:
        return tomllib.loads(path.read_text(encoding="utf-8")), None
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return {}, f"Invalid TOML configuration in {path.name}: {exc}"


def load_audit_config(root: Path, explicit_author: str | None = None) -> AuditConfig:
    """Parse configuration once from CLI flag, env, finscience.toml, and pyproject.toml."""
    errors: list[str] = []
    fs_cfg, fs_err = _load_toml_strict(root / "finscience.toml")
    if fs_err:
        errors.append(fs_err)

    pyproj, py_err = _load_toml_strict(root / "pyproject.toml")
    if py_err:
        errors.append(py_err)

    tool_cfg_raw = pyproj.get("tool", {}).get("finscience", {})
    tool_cfg = tool_cfg_raw if isinstance(tool_cfg_raw, dict) else {}

    # Resolve author in strict priority order
    author = DEFAULT_AUTHOR
    if explicit_author and explicit_author.strip():
        author = explicit_author.strip()
    elif os.environ.get("FINSCIENCE_AUTHOR", "").strip():
        author = os.environ["FINSCIENCE_AUTHOR"].strip()
    elif isinstance(fs_cfg.get("project", {}).get("author"), str) and fs_cfg["project"]["author"].strip():
        author = fs_cfg["project"]["author"].strip()
    elif isinstance(tool_cfg.get("author"), str) and tool_cfg["author"].strip():
        author = tool_cfg["author"].strip()
    else:
        authors = pyproj.get("project", {}).get("authors", [])
        if isinstance(authors, list) and authors and isinstance(authors[0], dict):
            first = authors[0].get("name")
            if isinstance(first, str) and first.strip():
                author = first.strip()

    # Merge `[audit]` from finscience.toml (fallback to `[tool.finscience.audit]` or `[tool.finscience]`)
    audit_cfg: dict[str, Any] = {}
    if isinstance(fs_cfg.get("audit"), dict):
        audit_cfg = fs_cfg["audit"]
    elif isinstance(tool_cfg.get("audit"), dict):
        audit_cfg = tool_cfg["audit"]
    elif tool_cfg:
        audit_cfg = tool_cfg

    extra_raw = audit_cfg.get("extra_banned_phrases", [])
    extra_phrases = [
        str(p).lower().strip()
        for p in (extra_raw if isinstance(extra_raw, list) else [])
        if isinstance(p, str) and p.strip()
    ]

    phrase_files_raw = audit_cfg.get("banned_phrases_files", [])
    if isinstance(phrase_files_raw, list):
        for rel_entry in phrase_files_raw:
            if not isinstance(rel_entry, str) or not rel_entry.strip():
                continue
            loaded, pf_err = _load_phrase_file(root, rel_entry.strip())
            if pf_err:
                errors.append(pf_err)
            else:
                extra_phrases.extend(loaded)

    deduped_banned = tuple(dict.fromkeys((*DEFAULT_BANNED_PROSE_PHRASES, *extra_phrases)))

    allowed_raw = audit_cfg.get("allowed_phrases", [])
    allowed_phrases = tuple(
        dict.fromkeys(
            str(p).lower().strip()
            for p in (allowed_raw if isinstance(allowed_raw, list) else [])
            if isinstance(p, str) and p.strip()
        )
    )

    max_mb_raw = audit_cfg.get("max_tracked_data_mb", DEFAULT_MAX_TRACKED_DATA_MB)
    max_mb = (
        float(max_mb_raw)
        if isinstance(max_mb_raw, (int, float)) and float(max_mb_raw) > 0
        else DEFAULT_MAX_TRACKED_DATA_MB
    )

    sym_raw = audit_cfg.get("currency_symbols", list(DEFAULT_CURRENCY_SYMBOLS))
    symbols = tuple(
        str(s).strip()
        for s in (sym_raw if isinstance(sym_raw, list) else [])
        if isinstance(s, str) and s.strip()
    ) or DEFAULT_CURRENCY_SYMBOLS

    theme_raw = audit_cfg.get("theme_files", list(DEFAULT_THEME_FILES))
    theme_files = frozenset(
        str(t).strip()
        for t in (theme_raw if isinstance(theme_raw, list) else [])
        if isinstance(t, str) and t.strip()
    ) or DEFAULT_THEME_FILES

    ignore_raw = audit_cfg.get("ignore_paths", [])
    ignore_paths = tuple(
        str(p).replace("\\", "/").strip()
        for p in (ignore_raw if isinstance(ignore_raw, list) else [])
        if isinstance(p, str) and p.strip()
    )

    return AuditConfig(
        author=author,
        max_tracked_data_mb=max_mb,
        banned_phrases=deduped_banned,
        allowed_phrases=allowed_phrases,
        currency_symbols=symbols,
        theme_files=theme_files,
        ignore_paths=ignore_paths,
        config_errors=tuple(errors),
    )


def resolve_expected_author(root: Path, explicit_author: str | None = None) -> str:
    """Backward-compatible helper returning the resolved deliverable author."""
    return load_audit_config(root, explicit_author=explicit_author).author


def _strip_markdown_code(text: str) -> str:
    """Remove fenced code blocks and inline code spans before prose checks."""
    no_fences = FENCED_CODE_RE.sub(" ", text)
    return INLINE_CODE_RE.sub(" ", no_fences)


def _passes_luhn(digits: str) -> bool:
    """Return True if a candidate string matches a known card IIN and Luhn checksum."""
    if not CARD_IIN_RE.match(digits):
        return False
    # Reject trivial constant sequences like 0000000000000000
    if len(set(digits)) <= 1:
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        d = int(ch)
        if idx % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _escape_pdf_literal(value: str) -> bytes:
    """Escape a Latin-1 author string matching ISO 32000-1 PDF literal syntax."""
    safe = value.encode("latin-1", errors="ignore").decode("latin-1")
    escaped = safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return escaped.encode("latin-1")


def _pdf_has_author(raw_pdf: bytes, author: str) -> bool:
    """Check both PDF literal `(...)` and UTF-16BE hex `<FEFF...>` `/Author` encodings."""
    lit_escaped = b"/Author (" + _escape_pdf_literal(author) + b")"
    lit_raw = b"/Author (" + author.encode("latin-1", errors="ignore") + b")"
    if lit_escaped in raw_pdf or lit_raw in raw_pdf:
        return True
    utf16_hex = ("FEFF" + author.encode("utf-16-be").hex().upper()).encode("ascii")
    return (
        b"/Author <" + utf16_hex + b">" in raw_pdf
        or b"/Author <" + utf16_hex.lower() + b">" in raw_pdf
    )


def _check_em_dashes(root: Path, cfg: AuditConfig) -> CheckResult:
    """Check 1: Fail if any source, doc, SVG, notebook, or Office XML contains U+2014."""
    findings: list[AuditFinding] = []
    checked = 0
    text_candidates: list[Path] = []

    readme = root / "README.md"
    if readme.is_file() and not _is_ignored("README.md", cfg.ignore_paths):
        text_candidates.append(readme)

    for rel_dir in TEXT_SCAN_DIRS:
        for p in _walk_files(root / rel_dir, root=root, ignore_paths=cfg.ignore_paths):
            suffix = p.suffix.lower()
            if suffix in TEXT_SUFFIXES:
                text_candidates.append(p)
            elif suffix in OFFICE_SUFFIXES:
                checked += 1
                rel = _rel_posix(p, root)
                members, err = _iter_ooxml_xml(p)
                if err:
                    findings.append(AuditFinding("em_dash", rel, f"{rel}: {err}"))
                    continue
                for member_name, xml_txt in members:
                    if "\u2014" in xml_txt:
                        findings.append(
                            AuditFinding(
                                "em_dash",
                                rel,
                                f"Em-dash in {rel}::{member_name}",
                            )
                        )

    for p in text_candidates:
        checked += 1
        rel = _rel_posix(p, root)
        if "\u2014" in p.read_text(encoding="utf-8", errors="ignore"):
            findings.append(AuditFinding("em_dash", rel, f"Em-dash in {rel}"))

    return CheckResult("em_dash", "Zero em-dashes", checked, tuple(findings))


def _scan_python_color_tokens(source: str) -> list[tuple[int, str]]:
    """Use stdlib `tokenize` to detect hardcoded hex strings or RGBColor(0x..) outside comments/docstrings."""
    hits: list[tuple[int, str]] = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError):
        return hits

    prev_significant_type: int | None = None
    prev_significant_str: str = ""
    for idx, tok in enumerate(tokens):
        if tok.type in {
            tokenize.NL,
            tokenize.NEWLINE,
            tokenize.INDENT,
            tokenize.DEDENT,
            tokenize.COMMENT,
            tokenize.ENCODING,
            tokenize.ENDMARKER,
        }:
            continue

        # Detect RGBColor(0x...)
        if tok.type == tokenize.NAME and tok.string == "RGBColor":
            nxt = [
                t
                for t in tokens[idx + 1 : idx + 6]
                if t.type not in {tokenize.NL, tokenize.NEWLINE, tokenize.COMMENT}
            ]
            if (
                len(nxt) >= 2
                and nxt[0].string == "("
                and nxt[1].type == tokenize.NUMBER
                and nxt[1].string.lower().startswith("0x")
            ):
                hits.append((tok.start[0], f"RGBColor({nxt[1].string}, ...)"))

        # Detect #RRGGBB inside non-docstring string literals
        if tok.type == tokenize.STRING:
            is_standalone_docstring = prev_significant_type in {None, tokenize.OP} and prev_significant_str in {"", ":"}
            if not is_standalone_docstring and HEX_COLOR_RE.search(tok.string):
                hits.append((tok.start[0], tok.string))

        prev_significant_type = tok.type
        prev_significant_str = tok.string
    return hits


def _check_palette_ssot(root: Path, cfg: AuditConfig) -> CheckResult:
    """Check 2: Fail if Python code under src/ or app/ hardcodes colors outside theme module(s)."""
    findings: list[AuditFinding] = []
    checked = 0
    for rel_dir in ("src", "app"):
        for p in _walk_files(root / rel_dir, root=root, ignore_paths=cfg.ignore_paths):
            if p.suffix.lower() != ".py" or p.name in cfg.theme_files:
                continue
            checked += 1
            rel = _rel_posix(p, root)
            src = p.read_text(encoding="utf-8", errors="ignore")
            for lineno, snippet in _scan_python_color_tokens(src):
                findings.append(
                    AuditFinding(
                        "palette_ssot",
                        rel,
                        f"Hardcoded color in {rel}:{lineno}: {snippet}",
                    )
                )
    return CheckResult("palette_ssot", "Palette SSOT compliance", checked, tuple(findings))


def _mask_allowed_phrases(
    text: str,
    allowed_patterns: tuple[re.Pattern[str], ...],
) -> str:
    """Replace whitelisted domain phrases (e.g. 'operating leverage') with spaces before scanning."""
    masked = text
    for pat in allowed_patterns:
        masked = pat.sub(" ", masked)
    return masked


def _check_executive_prose(root: Path, cfg: AuditConfig) -> CheckResult:
    """Check 3: Fail if executive prose contains banned AI cliches, accounting errors, or leaks."""
    findings: list[AuditFinding] = []
    checked = 0
    targets: list[Path] = []
    banned_patterns = tuple((phrase, _compile_phrase_pattern(phrase)) for phrase in cfg.banned_phrases)
    allowed_patterns = tuple(_compile_phrase_pattern(phrase) for phrase in cfg.allowed_phrases)

    for rel in ("README.md", "dashboard/index.html"):
        p = root / rel
        if p.is_file() and not _is_ignored(rel, cfg.ignore_paths):
            targets.append(p)

    for rel_dir in ("reports", "notebooks"):
        for p in _walk_files(root / rel_dir, root=root, ignore_paths=cfg.ignore_paths):
            suffix = p.suffix.lower()
            if suffix in PROSE_TARGET_SUFFIXES:
                targets.append(p)
            elif suffix == ".pptx":
                checked += 1
                rel = _rel_posix(p, root)
                members, err = _iter_ooxml_xml(p)
                if err:
                    findings.append(AuditFinding("executive_prose", rel, f"{rel}: {err}"))
                    continue
                joined = _mask_allowed_phrases(
                    "\n".join(xml_txt for _, xml_txt in members), allowed_patterns
                )
                for phrase, pat in banned_patterns:
                    if pat.search(joined):
                        findings.append(
                            AuditFinding(
                                "executive_prose",
                                rel,
                                f"Flagged prose '{phrase}' in {rel}",
                            )
                        )

    for p in targets:
        checked += 1
        rel = _rel_posix(p, root)
        raw_txt = p.read_text(encoding="utf-8", errors="ignore")
        # Strip Markdown code blocks and inline code so technical docs/README examples don't false-positive
        prose_txt = _strip_markdown_code(raw_txt) if p.suffix.lower() == ".md" else raw_txt
        masked_txt = _mask_allowed_phrases(prose_txt, allowed_patterns)
        for phrase, pat in banned_patterns:
            if pat.search(masked_txt):
                findings.append(
                    AuditFinding(
                        "executive_prose",
                        rel,
                        f"Flagged prose '{phrase}' in {rel}",
                    )
                )

    return CheckResult("executive_prose", "Executive prose hygiene", checked, tuple(findings))


def _check_excel_formulas(root: Path, cfg: AuditConfig) -> CheckResult:
    """Check 4: Verify every .xlsx under reports/ has live formulas and zero Excel error cells."""
    findings: list[AuditFinding] = []
    checked = 0
    for xlsx in _walk_files(root / "reports", root=root, ignore_paths=cfg.ignore_paths):
        if xlsx.suffix.lower() != ".xlsx":
            continue
        checked += 1
        rel = _rel_posix(xlsx, root)
        members, err = _iter_ooxml_xml(xlsx, prefix="xl/worksheets/")
        if err:
            findings.append(AuditFinding("excel_formulas", rel, f"{rel}: {err}"))
            continue
        formula_count = 0
        for member_name, xml_txt in members:
            try:
                tree = ET.fromstring(xml_txt)
            except ET.ParseError as exc:
                findings.append(
                    AuditFinding(
                        "excel_formulas",
                        rel,
                        f"Invalid worksheet XML in {rel}::{member_name}: {exc}",
                    )
                )
                continue
            for elem in tree.iter():
                local = elem.tag.rsplit("}", 1)[-1]
                if local == "f":
                    if (elem.text and elem.text.strip()) or elem.attrib.get("t") == "shared":
                        formula_count += 1
                elif local == "c" and elem.attrib.get("t") == "e":
                    for child in elem:
                        if child.tag.rsplit("}", 1)[-1] == "v" and child.text:
                            val = child.text.strip()
                            if val in EXCEL_ERR_TOKENS:
                                cell_ref = elem.attrib.get("r", "?")
                                findings.append(
                                    AuditFinding(
                                        "excel_formulas",
                                        rel,
                                        f"Excel error '{val}' at {cell_ref} in {rel}::{member_name}",
                                    )
                                )
        if formula_count == 0:
            findings.append(
                AuditFinding(
                    "excel_formulas",
                    rel,
                    f"Zero live Excel formulas (<f>) found in {rel}",
                )
            )
    return CheckResult("excel_formulas", "Live Excel formulas", checked, tuple(findings))


def _extract_office_creator(core_xml: str) -> tuple[str, str]:
    """Parse `docProps/core.xml` returning `(creator, last_modified_by)` XML-unescaped."""
    if not core_xml.strip():
        return "", ""
    try:
        tree = ET.fromstring(core_xml)
    except ET.ParseError:
        return "", ""
    creator = ""
    modified_by = ""
    for elem in tree.iter():
        local = elem.tag.rsplit("}", 1)[-1]
        text = (elem.text or "").strip()
        if local == "creator":
            creator = text
        elif local == "lastModifiedBy":
            modified_by = text
    return creator, modified_by


def _check_metadata(root: Path, cfg: AuditConfig) -> CheckResult:
    """Check 5: Verify native author metadata across PDF, XLSX, PPTX, and standalone HTML."""
    findings: list[AuditFinding] = []
    checked = 0
    author = cfg.author

    for p in _walk_files(root / "reports", root=root, ignore_paths=cfg.ignore_paths):
        suffix = p.suffix.lower()
        rel = _rel_posix(p, root)
        if suffix == ".pdf":
            checked += 1
            raw = p.read_bytes()
            if not _pdf_has_author(raw, author):
                findings.append(
                    AuditFinding(
                        "author_metadata",
                        rel,
                        f"Missing /Author ({author}) in {rel}",
                    )
                )
        elif suffix in OFFICE_SUFFIXES:
            checked += 1
            members, err = _iter_ooxml_xml(p, exact_member="docProps/core.xml")
            if err:
                findings.append(AuditFinding("author_metadata", rel, f"{rel}: {err}"))
                continue
            core_xml = members[0][1] if members else ""
            creator, modified_by = _extract_office_creator(core_xml)
            if creator != author:
                findings.append(
                    AuditFinding(
                        "author_metadata",
                        rel,
                        f"Missing dc:creator '{author}' in {rel} (found {creator!r})",
                    )
                )
            combined_meta = f"{creator} {modified_by}"
            for stale in STALE_OFFICE_CREATORS:
                if stale.lower() in combined_meta.lower():
                    findings.append(
                        AuditFinding(
                            "author_metadata",
                            rel,
                            f"Stale library creator '{stale}' in {rel}",
                        )
                    )
        elif suffix == ".html":
            checked += 1
            parser = _HtmlMetaParser()
            parser.feed(p.read_text(encoding="utf-8", errors="ignore"))
            if parser.meta.get("author") != author:
                findings.append(
                    AuditFinding(
                        "author_metadata",
                        rel,
                        f"Missing <meta name='author' content='{author}'> in {rel}",
                    )
                )

    sim_html = root / "dashboard" / "index.html"
    if sim_html.is_file() and not _is_ignored("dashboard/index.html", cfg.ignore_paths):
        checked += 1
        rel = _rel_posix(sim_html, root)
        parser = _HtmlMetaParser()
        parser.feed(sim_html.read_text(encoding="utf-8", errors="ignore"))
        if parser.meta.get("author") != author:
            findings.append(
                AuditFinding(
                    "author_metadata",
                    rel,
                    f"Missing <meta name='author' content='{author}'> in {rel}",
                )
            )

    return CheckResult("author_metadata", "Author metadata stamped", checked, tuple(findings))


def _check_raw_snake_case_labels(root: Path, cfg: AuditConfig) -> CheckResult:
    """Check 6: Catch uncleaned raw Title_Case_Underscore labels in SVGs and Markdown tables."""
    findings: list[AuditFinding] = []
    checked = 0
    for p in _walk_files(root / "reports", root=root, ignore_paths=cfg.ignore_paths):
        suffix = p.suffix.lower()
        rel = _rel_posix(p, root)
        if suffix == ".svg":
            checked += 1
            svg_txt = p.read_text(encoding="utf-8", errors="ignore")
            for m in SVG_TEXT_RE.finditer(svg_txt):
                visible = SVG_INNER_TAG_RE.sub("", m.group(1))
                for bad in RAW_SNAKE_LABEL_RE.findall(visible):
                    findings.append(
                        AuditFinding(
                            "raw_labels",
                            rel,
                            f"Raw snake_case label '{bad}' in {rel}",
                        )
                    )
        elif suffix == ".md":
            checked += 1
            in_fence = False
            for lineno, line in enumerate(
                p.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1
            ):
                stripped = line.strip()
                if stripped.startswith(("```", "~~~")):
                    in_fence = not in_fence
                    continue
                if in_fence or not stripped.startswith("|"):
                    continue
                cleaned = URL_RE.sub("", MD_LINK_TARGET_RE.sub("]", INLINE_CODE_RE.sub("", stripped)))
                for bad in RAW_SNAKE_LABEL_RE.findall(cleaned):
                    if bad.lower().endswith(("_pdf", "_svg", "_md", "_xlsx", "_pptx", "_csv")):
                        continue
                    findings.append(
                        AuditFinding(
                            "raw_labels",
                            rel,
                            f"Raw snake_case label '{bad}' in {rel}:{lineno}",
                        )
                    )
    return CheckResult("raw_labels", "Clean human chart/table labels", checked, tuple(findings))


def _check_pii_secrets_and_large_files(root: Path, cfg: AuditConfig) -> CheckResult:
    """Check 7: Guard against .env files, hardcoded secrets, report PII, and oversized data."""
    findings: list[AuditFinding] = []
    checked = 0
    max_bytes = int(cfg.max_tracked_data_mb * 1024 * 1024)

    # 7a. Pruned walk for committed/local .env files
    for p in _walk_files(root, root=root, ignore_paths=cfg.ignore_paths):
        if p.name.startswith(".env") and p.name not in ALLOWED_ENV_NAMES:
            checked += 1
            rel = _rel_posix(p, root)
            findings.append(
                AuditFinding(
                    "pii_secrets_data",
                    rel,
                    f"Environment secret file detected: {rel}",
                )
            )

    # 7b. Secret token scan across root-level files, TEXT_SCAN_DIRS, and SECRET_EXTRA_DIRS
    scan_paths: list[Path] = []
    for p in sorted(root.iterdir()):
        if p.is_file() and p.suffix.lower() in SECRET_SCAN_SUFFIXES:
            rel = _rel_posix(p, root)
            if not _is_ignored(rel, cfg.ignore_paths):
                scan_paths.append(p)
    for rel_dir in (*TEXT_SCAN_DIRS, *SECRET_EXTRA_DIRS):
        for p in _walk_files(root / rel_dir, root=root, ignore_paths=cfg.ignore_paths):
            if p.suffix.lower() in SECRET_SCAN_SUFFIXES:
                scan_paths.append(p)

    for p in scan_paths:
        checked += 1
        rel = _rel_posix(p, root)
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(txt):
                findings.append(
                    AuditFinding(
                        "pii_secrets_data",
                        rel,
                        f"Potential {label} in {rel}",
                    )
                )

    # 7c. High-confidence PII guard (SSN + Luhn-validated payment PANs) in reports/ and data/gold/
    for rel_dir in ("reports", "data/gold"):
        for p in _walk_files(root / rel_dir, root=root, ignore_paths=cfg.ignore_paths):
            if p.suffix.lower() not in {".md", ".html", ".json", ".csv", ".txt", ".svg"}:
                continue
            checked += 1
            rel = _rel_posix(p, root)
            txt = p.read_text(encoding="utf-8", errors="ignore")
            if SSN_RE.search(txt):
                findings.append(
                    AuditFinding(
                        "pii_secrets_data",
                        rel,
                        f"Potential raw SSN PII pattern in {rel}",
                    )
                )
            for match in CARD_CANDIDATE_RE.finditer(txt):
                digits = re.sub(r"[ -]", "", match.group(0))
                if _passes_luhn(digits):
                    findings.append(
                        AuditFinding(
                            "pii_secrets_data",
                            rel,
                            f"Potential raw Luhn-valid payment card PAN in {rel}",
                        )
                    )
                    break

    # 7d. Oversized tracked data-file guard via git ls-files
    if (root / ".git").exists():
        try:
            proc = subprocess.run(
                ["git", "ls-files"],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired):
            proc = None
        if proc is not None and proc.returncode == 0:
            for rel_line in proc.stdout.splitlines():
                rel_path = Path(rel_line.strip())
                if not rel_path.parts or rel_path.parts[0] != "data":
                    continue
                full_path = root / rel_path
                if not full_path.is_file() or rel_path.suffix.lower() not in DATA_FILE_SUFFIXES:
                    continue
                checked += 1
                size = full_path.stat().st_size
                if size > max_bytes:
                    mb = size / (1024 * 1024)
                    rel = rel_path.as_posix()
                    findings.append(
                        AuditFinding(
                            "pii_secrets_data",
                            rel,
                            f"Oversized tracked data file ({mb:.2f} MB > {cfg.max_tracked_data_mb:.1f} MB): {rel}",
                        )
                    )

    return CheckResult("pii_secrets_data", "Secrets, PII & data-size guard", checked, tuple(findings))


def _check_notebook_hygiene(root: Path, cfg: AuditConfig) -> CheckResult:
    """Check 8: Verify every notebook code cell was executed and contains zero error outputs."""
    findings: list[AuditFinding] = []
    checked = 0
    for nb_path in _walk_files(root / "notebooks", root=root, ignore_paths=cfg.ignore_paths):
        if nb_path.suffix.lower() != ".ipynb":
            continue
        checked += 1
        rel = _rel_posix(nb_path, root)
        try:
            payload = json.loads(nb_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            findings.append(
                AuditFinding("notebook_hygiene", rel, f"Invalid notebook JSON in {rel}: {exc}")
            )
            continue
        cells = payload.get("cells", [])
        for idx, cell in enumerate(cells, start=1):
            if cell.get("cell_type") != "code":
                continue
            source = cell.get("source", "")
            source_text = "".join(source) if isinstance(source, list) else str(source)
            if not source_text.strip():
                continue
            if cell.get("execution_count") is None:
                findings.append(
                    AuditFinding(
                        "notebook_hygiene",
                        rel,
                        f"Unexecuted code cell #{idx} in {rel}",
                    )
                )
            for out in cell.get("outputs", []):
                if isinstance(out, dict) and out.get("output_type") == "error":
                    ename = out.get("ename", "Error")
                    findings.append(
                        AuditFinding(
                            "notebook_hygiene",
                            rel,
                            f"Notebook error output ({ename}) in {rel} cell #{idx}",
                        )
                    )
    return CheckResult("notebook_hygiene", "Executed notebook hygiene", checked, tuple(findings))


def _format_currency_variants(amount: float, symbols: tuple[str, ...]) -> tuple[str, ...]:
    """Generate canonical formatted financial tokens across configured currency symbols."""
    abs_val = abs(amount)
    base_nums = [f"{abs_val:,.2f}", f"{abs_val:,.0f}"]
    if abs_val >= 1_000_000:
        base_nums.extend([f"{abs_val / 1_000_000:,.2f}M", f"{abs_val / 1_000_000:,.1f}M"])
    if abs_val >= 1_000:
        base_nums.extend([f"{abs_val / 1_000:,.1f}K", f"{abs_val / 1_000:,.0f}K"])
    return tuple(f"{sym}{num}" for sym in symbols for num in base_nums)


def _collect_ssot_anchors(node: Any) -> list[tuple[str, float]]:
    """Extract primary headline financial anchor figures from executive_metrics.json."""
    anchors: list[tuple[str, float]] = []
    if not isinstance(node, dict):
        return anchors
    if "ssot_anchors" in node and isinstance(node["ssot_anchors"], dict):
        for k, v in node["ssot_anchors"].items():
            if isinstance(v, (int, float)) and abs(float(v)) >= 1_000.0:
                anchors.append((f"ssot_anchors.{k}", float(v)))
        return anchors

    headline = node.get("headline")
    if isinstance(headline, dict):
        stack: list[tuple[str, dict[str, Any]]] = [("headline", headline)]
        while stack:
            cur_prefix, cur_dict = stack.pop()
            for key, val in cur_dict.items():
                full_key = f"{cur_prefix}.{key}"
                if isinstance(val, dict):
                    stack.append((full_key, val))
                elif (
                    key in SSOT_ANCHOR_KEYS
                    and isinstance(val, (int, float))
                    and abs(float(val)) >= 1_000.0
                ):
                    anchors.append((full_key, float(val)))
    return anchors


def _check_ssot_parity(root: Path, cfg: AuditConfig) -> CheckResult:
    """Check 9: Confirm Gold JSON headline anchors reconcile consistently with Markdown reports."""
    metrics_path = root / "data" / "gold" / "executive_metrics.json"
    reports_dir = root / "reports"
    if not metrics_path.is_file() or not reports_dir.exists():
        return CheckResult("ssot_parity", "Gold SSOT parity", 0, ())

    md_files = [
        p
        for p in _walk_files(reports_dir, root=root, ignore_paths=cfg.ignore_paths)
        if p.suffix.lower() == ".md"
    ]
    if not md_files:
        return CheckResult("ssot_parity", "Gold SSOT parity", 0, ())

    rel_json = _rel_posix(metrics_path, root)
    try:
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return CheckResult(
            "ssot_parity",
            "Gold SSOT parity",
            1,
            (AuditFinding("ssot_parity", rel_json, f"Unreadable SSOT JSON {rel_json}: {exc}"),),
        )

    anchors = _collect_ssot_anchors(metrics)
    if not anchors:
        return CheckResult("ssot_parity", "Gold SSOT parity", 0, ())

    combined_md = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in md_files)
    findings: list[AuditFinding] = []
    for key, val in anchors:
        variants = _format_currency_variants(val, cfg.currency_symbols)
        if not any(token in combined_md for token in variants):
            preview = _format_currency_variants(val, (cfg.currency_symbols[0],))[:3]
            findings.append(
                AuditFinding(
                    "ssot_parity",
                    rel_json,
                    f"SSOT parity mismatch: {key}={val:,.2f} (expected one of {preview}) not found in reports/*.md",
                )
            )
    return CheckResult("ssot_parity", "Gold SSOT parity", len(anchors), tuple(findings))


def execute_audit(
    root: Path,
    *,
    author: str | None = None,
    skip_checks: Collection[str] = (),
) -> AuditReport:
    """Run all configured audit checks and return a typed `AuditReport`."""
    resolved_root = root.resolve()
    cfg = load_audit_config(resolved_root, explicit_author=author)
    skipped = set(skip_checks)

    runners = (
        ("em_dash", "Zero em-dashes", _check_em_dashes),
        ("palette_ssot", "Palette SSOT compliance", _check_palette_ssot),
        ("executive_prose", "Executive prose hygiene", _check_executive_prose),
        ("excel_formulas", "Live Excel formulas", _check_excel_formulas),
        ("author_metadata", "Author metadata stamped", _check_metadata),
        ("raw_labels", "Clean human chart/table labels", _check_raw_snake_case_labels),
        ("pii_secrets_data", "Secrets, PII & data-size guard", _check_pii_secrets_and_large_files),
        ("notebook_hygiene", "Executed notebook hygiene", _check_notebook_hygiene),
        ("ssot_parity", "Gold SSOT parity", _check_ssot_parity),
    )

    results: list[CheckResult] = []
    for check_id, label, fn in runners:
        if check_id in skipped:
            results.append(CheckResult(check_id, label, 0, (), skipped_by_flag=True))
        else:
            results.append(fn(resolved_root, cfg))

    return AuditReport(
        root=resolved_root.as_posix(),
        author=cfg.author,
        results=tuple(results),
        config_errors=cfg.config_errors,
    )


def run_audit(root: Path, author: str | None = None) -> list[str]:
    """Backward-compatible helper returning flat violation strings."""
    report = execute_audit(root, author=author)
    return [*report.config_errors, *(f.message for f in report.all_findings)]


def _render_text_report(report: AuditReport) -> str:
    """Format a clear, honest human-readable CLI summary (showing PASS vs SKIP vs FAIL)."""
    lines: list[str] = []
    if report.config_errors:
        lines.append(f"CONFIG ERRORS ({len(report.config_errors)}):")
        for err in report.config_errors:
            lines.append(f"  - {err}")

    findings = report.all_findings
    passed_count = sum(1 for r in report.results if r.status == "PASS")
    skipped_count = sum(1 for r in report.results if r.status in {"SKIP", "SKIP_OPT"})
    failed_count = sum(1 for r in report.results if r.status == "FAIL")

    if not report.passed:
        lines.append(
            f"AUDIT FAILED ({len(findings)} issues across {failed_count} check(s); "
            f"{passed_count} passed, {skipped_count} skipped):"
        )
        for f in findings:
            lines.append(f"  - {f.format_text()}")
        return "\n".join(lines)

    check_summary = ", ".join(
        f"{r.check_id}={r.status}({r.checked})" for r in report.results
    )
    lines.append(
        f"AUDIT PASSED ({passed_count} verified, {skipped_count} skipped, 0 failed; "
        f"author='{report.author}'):"
    )
    lines.append(f"  {check_summary}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit financial analytics deliverables, code, notebooks, and SSOT parity."
    )
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Project root path.")
    parser.add_argument(
        "--author",
        type=str,
        default=None,
        help="Expected author name (overrides FINSCIENCE_AUTHOR and finscience.toml).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format: human-readable text or machine-readable JSON.",
    )
    parser.add_argument(
        "--skip",
        action="append",
        default=[],
        metavar="CHECK_ID",
        help="Skip a check by ID (repeatable; run --list-checks to view IDs).",
    )
    parser.add_argument(
        "--list-checks",
        action="store_true",
        help="List all 9 check IDs and exit.",
    )
    args = parser.parse_args(argv)

    if args.list_checks:
        for cid, desc in CHECK_DESCRIPTIONS:
            print(f"{cid:18s}  {desc}")
        return 0

    unknown = sorted(set(args.skip) - VALID_CHECK_IDS)
    if unknown:
        print(f"Unknown --skip check ID(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    report = execute_audit(args.root, author=args.author, skip_checks=args.skip)
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(_render_text_report(report))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
