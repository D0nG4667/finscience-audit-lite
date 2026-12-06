"""Zero-dependency stdlib unittest suite for audit_financial_project.py."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import audit_financial_project as audit  # noqa: E402


def _make_xlsx(
    path: Path,
    *,
    creator: str = "Jane Doe",
    last_modified_by: str = "Jane Doe",
    sheet_xml: str,
) -> None:
    """Create a minimal valid OOXML `.xlsx` archive for testing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:creator>{creator}</dc:creator>"
        f"<cp:lastModifiedBy>{last_modified_by}</cp:lastModifiedBy>"
        "</cp:coreProperties>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("docProps/core.xml", core_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)


class AuditFinancialProjectTests(unittest.TestCase):
    """End-to-end tests covering all 9 checks, security guards, and CLI behavior."""

    def test_self_audit_passes_on_repo_root(self) -> None:
        report = audit.execute_audit(REPO_ROOT)
        self.assertTrue(report.passed, report.all_findings)

    def test_examples_broken_fails_and_clean_passes(self) -> None:
        broken = audit.execute_audit(REPO_ROOT / "examples" / "broken_demo_project")
        self.assertFalse(broken.passed)
        check_ids = {f.check_id for f in broken.all_findings}
        self.assertTrue(
            {"palette_ssot", "executive_prose", "author_metadata", "raw_labels", "notebook_hygiene", "ssot_parity"}
            <= check_ids
        )

        clean = audit.execute_audit(REPO_ROOT / "examples" / "clean_demo_project")
        self.assertTrue(clean.passed, clean.all_findings)
        self.assertEqual(clean.author, "John Doe")

    def test_empty_repo_reports_skip_not_false_verified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report = audit.execute_audit(Path(tmp))
            self.assertTrue(report.passed)
            by_id = {r.check_id: r for r in report.results}
            self.assertEqual(by_id["excel_formulas"].status, "SKIP")
            self.assertEqual(by_id["ssot_parity"].status, "SKIP")
            self.assertEqual(by_id["excel_formulas"].checked, 0)

    def test_invalid_toml_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "finscience.toml").write_text("[project\nauthor = broken", encoding="utf-8")
            report = audit.execute_audit(root)
            self.assertFalse(report.passed)
            self.assertTrue(any("Invalid TOML" in e for e in report.config_errors))

    def test_palette_ssot_ignores_comments_and_docstrings_but_catches_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "clean_doc.py").write_text(
                '"""Uses #1B2A4A in docs only."""\n# Comment about #FF0000\nVALUE = 42\n',
                encoding="utf-8",
            )
            r_clean = audit.execute_audit(root)
            self.assertTrue(r_clean.passed, r_clean.all_findings)

            (root / "src" / "bad.py").write_text(
                'BAD_HEX = "#FF00AA"\nBAD_RGB = RGBColor(0x1B, 0x2A, 0x4A)\n',
                encoding="utf-8",
            )
            r_bad = audit.execute_audit(root)
            palette_msgs = [f.message for f in r_bad.all_findings if f.check_id == "palette_ssot"]
            self.assertEqual(len(palette_msgs), 2)

    def test_markdown_code_blocks_do_not_trigger_prose_false_positives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "Clean guide.\n\n```text\nFlagged: delve into balance sheet crisis\n```\n"
                "Inline `@st.fragment` mention is safe.\n",
                encoding="utf-8",
            )
            report = audit.execute_audit(root)
            self.assertTrue(report.passed, report.all_findings)

    def test_excel_formula_xml_parsing_and_lock_file_resilience(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reports = root / "reports"
            # Safe formula containing "#N/A" inside string argument must PASS
            valid_sheet = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<sheetData><row r="1">'
                '<c r="A1"><f>IFERROR(B1/C1, "#N/A")</f><v>0</v></c>'
                "</row></sheetData></worksheet>"
            )
            _make_xlsx(reports / "model.xlsx", creator="Smith &amp; Co.", last_modified_by="Smith &amp; Co.", sheet_xml=valid_sheet)
            # Office lock file must be skipped without BadZipFile crash
            (reports / "~$model.xlsx").write_bytes(b"not a zip lockfile")

            r_ok = audit.execute_audit(root, author="Smith & Co.")
            self.assertTrue(r_ok.passed, r_ok.all_findings)

            # Real Excel error cell (<c t="e"><v>#REF!</v></c>) + corrupt zip must FAIL cleanly
            err_sheet = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<sheetData><row r="1">'
                '<c r="A1" t="e"><f>1/0</f><v>#REF!</v></c>'
                "</row></sheetData></worksheet>"
            )
            _make_xlsx(reports / "broken.xlsx", creator="openpyxl", last_modified_by="openpyxl", sheet_xml=err_sheet)
            (reports / "corrupt.xlsx").write_bytes(b"corrupt bytes")

            r_bad = audit.execute_audit(root, author="Smith & Co.")
            msgs = "\n".join(f.message for f in r_bad.all_findings)
            self.assertIn("Excel error '#REF!' at A1", msgs)
            self.assertIn("Stale library creator 'openpyxl'", msgs)
            self.assertIn("Corrupt or unreadable Office archive", msgs)

    def test_metadata_pdf_utf16_escaped_and_html_attr_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "reports").mkdir()
            (root / "dashboard").mkdir()

            author = "Jane (Ops)"
            utf16_hex = ("FEFF" + author.encode("utf-16-be").hex().upper()).encode("ascii")
            (root / "reports" / "utf16.pdf").write_bytes(b"%PDF-1.4\n/Author <" + utf16_hex + b">\n%%EOF")
            (root / "reports" / "lit.pdf").write_bytes(b"%PDF-1.4\n/Author (Jane \\(Ops\\))\n%%EOF")
            (root / "dashboard" / "index.html").write_text(
                "<meta content='Jane (Ops)' name='author'>", encoding="utf-8"
            )
            (root / "reports" / "brief.html").write_text(
                '<meta name="author" content="Jane (Ops)">', encoding="utf-8"
            )
            r_ok = audit.execute_audit(root, author=author)
            self.assertTrue(r_ok.passed, r_ok.all_findings)

    def test_secrets_in_root_and_pii_in_reports_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "reports").mkdir()
            # Construct synthetic secret dynamically so repo secret-scanners stay green
            fake_secret = "sk-" + "proj-" + "1234567890abcdefghijklmnop"
            (root / "app.py").write_text(f'KEY = "{fake_secret}"\n', encoding="utf-8")
            (root / ".env.local").write_text("DB_PASS=secret", encoding="utf-8")
            # Luhn-valid test card number (standard Visa test prefix) + SSN
            (root / "reports" / "leak.md").write_text(
                "SSN: 123-45-6789\nCard: 4111-1111-1111-1111\n", encoding="utf-8"
            )
            # IEEE-754 float mantissa with 16 Luhn-valid digits after decimal must NOT false-positive
            (root / "data" / "gold").mkdir(parents=True)
            (root / "data" / "gold" / "floats.json").write_text(
                json.dumps({"ratio": 0.4111111111111111}), encoding="utf-8"
            )
            report = audit.execute_audit(root)
            msgs = "\n".join(f.message for f in report.all_findings)
            self.assertIn("Environment secret file", msgs)
            self.assertIn("API secret key", msgs)
            self.assertIn("SSN PII", msgs)
            self.assertIn("Luhn-valid payment card PAN", msgs)
            self.assertNotIn("floats.json", msgs)

    def test_ssot_parity_supports_non_usd_currencies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data" / "gold").mkdir(parents=True)
            (root / "reports").mkdir()
            (root / "data" / "gold" / "executive_metrics.json").write_text(
                json.dumps({"ssot_anchors": {"headline_loss": 1_500_000.0}}),
                encoding="utf-8",
            )
            (root / "reports" / "exec.md").write_text("Total loss was €1.50M.", encoding="utf-8")
            report = audit.execute_audit(root)
            self.assertTrue(report.passed, report.all_findings)
            by_id = {r.check_id: r for r in report.results}
            self.assertEqual(by_id["ssot_parity"].status, "PASS")
            self.assertEqual(by_id["ssot_parity"].checked, 1)

    def test_cli_json_format_skip_and_unknown_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_list = io.StringIO()
            with contextlib.redirect_stdout(out_list):
                rc_list = audit.main(["--list-checks"])
            self.assertEqual(rc_list, 0)
            self.assertIn("ssot_parity", out_list.getvalue())

            err_skip = io.StringIO()
            with contextlib.redirect_stderr(err_skip):
                rc_bad_skip = audit.main(["--root", str(root), "--skip", "nonexistent_check"])
            self.assertEqual(rc_bad_skip, 2)
            self.assertIn("nonexistent_check", err_skip.getvalue())

            out_json = io.StringIO()
            with contextlib.redirect_stdout(out_json):
                rc_ok = audit.main(["--root", str(root), "--format", "json", "--skip", "em_dash"])
            self.assertEqual(rc_ok, 0)
            payload = json.loads(out_json.getvalue())
            self.assertTrue(payload["passed"])
            em_check = next(c for c in payload["checks"] if c["check_id"] == "em_dash")
            self.assertEqual(em_check["status"], "SKIP_OPT")

    def test_txt_and_json_wordlists_with_allowed_phrases_and_word_boundaries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "wordlists").mkdir()
            (root / "reports").mkdir()
            (root / "wordlists" / "custom.txt").write_text(
                "# comment line\n\nleverage\nuse\nit is worth noting that\n",
                encoding="utf-8",
            )
            (root / "wordlists" / "categorized.json").write_text(
                json.dumps({"metaphors": ["beacon of"], "nested": {"filler": ["needless to say"]}}),
                encoding="utf-8",
            )
            (root / "finscience.toml").write_text(
                '[audit]\n'
                'banned_phrases_files = ["wordlists/custom.txt", "wordlists/categorized.json"]\n'
                'allowed_phrases = ["operating leverage", "robust standard errors"]\n',
                encoding="utf-8",
            )
            # "because" must NOT trigger "use" (word boundary), and "operating leverage" is whitelisted
            (root / "reports" / "clean.md").write_text(
                "Margin rose because operating leverage improved across cohorts.",
                encoding="utf-8",
            )
            r_ok = audit.execute_audit(root)
            self.assertTrue(r_ok.passed, r_ok.all_findings)

            # Standalone "leverage" + phrases from both .txt and categorized .json must FAIL
            (root / "reports" / "slop.md").write_text(
                "Needless to say, it is worth noting that we should leverage this beacon of growth.",
                encoding="utf-8",
            )
            r_bad = audit.execute_audit(root)
            msgs = "\n".join(f.message for f in r_bad.all_findings)
            self.assertIn("needless to say", msgs)
            self.assertIn("it is worth noting that", msgs)
            self.assertIn("leverage", msgs)
            self.assertIn("beacon of", msgs)

    def test_shipped_ai_prose_tells_wordlist_loads_cleanly(self) -> None:
        phrases, err = audit._load_phrase_file(REPO_ROOT, "wordlists/ai_prose_tells.txt")
        self.assertIsNone(err)
        self.assertGreaterEqual(len(phrases), 40)
        self.assertIn("it is important to note that", phrases)
        self.assertNotIn("leverage", phrases)
        self.assertNotIn("robust", phrases)

    def test_wordlist_missing_file_and_path_traversal_fail_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "finscience.toml").write_text(
                '[audit]\nbanned_phrases_files = ["wordlists/missing.txt", "../outside.txt"]\n',
                encoding="utf-8",
            )
            report = audit.execute_audit(root)
            self.assertFalse(report.passed)
            joined = "\n".join(report.config_errors)
            self.assertIn("not found", joined)
            self.assertIn("escapes project root", joined)

    def test_json_flat_list_wordlist_supported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "wordlists").mkdir()
            (root / "reports").mkdir()
            (root / "wordlists" / "flat.json").write_text(
                json.dumps(["transformative journey"]), encoding="utf-8"
            )
            (root / "finscience.toml").write_text(
                '[audit]\nbanned_phrases_files = ["wordlists/flat.json"]\n',
                encoding="utf-8",
            )
            (root / "reports" / "memo.md").write_text(
                "We are on a transformative journey.", encoding="utf-8"
            )
            report = audit.execute_audit(root)
            self.assertFalse(report.passed)
            self.assertTrue(any("transformative journey" in f.message for f in report.all_findings))


if __name__ == "__main__":
    unittest.main()
