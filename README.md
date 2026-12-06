# Financial Analytics Audit Gate (Lite) + 100-Point CFO Red-Team Rubric

A zero-dependency Python `3.11+` pre-commit audit CLI and a 26-criterion Executive Partner Red-Team Rubric that catch the silent financial, reporting, and governance failures AI coding agents introduce into models, notebooks, and client deliverables.

Works alongside **Claude Code, Cursor, Google Antigravity, OpenAI Codex, and Windsurf** (and any standard Python, Jupyter, or CI/CD workflow).

---

## See It Catch 8 Real Defects in 2 Seconds

Try it immediately on the included broken vs. clean demo projects:

```bash
python audit_financial_project.py --root examples/broken_demo_project
```

```text
AUDIT FAILED (8 issues across 6 check(s); 2 passed, 1 skipped):
  - [palette_ssot] Hardcoded color in src/chart.py:5: "#B91C1C"
  - [executive_prose] Flagged prose 'balance sheet crisis' in reports/CFO_Memo.md
  - [executive_prose] Flagged prose 'delve into' in reports/CFO_Memo.md
  - [author_metadata] Missing <meta name='author' content='Financial Analytics Team'> in dashboard/index.html
  - [raw_labels] Raw snake_case label 'Other_Tech' in reports/CFO_Memo.md:7
  - [raw_labels] Raw snake_case label 'Media_and_Entertainment' in reports/figures/sector_loss.svg
  - [notebook_hygiene] Unexecuted code cell #1 in notebooks/01_analysis.ipynb
  - [ssot_parity] SSOT parity mismatch: headline.baseline.failed_fee_usd=2,450,000.00 (expected one of ('$2,450,000.00', '$2,450,000', '$2.45M')) not found in reports/*.md
```

Now run it on the fixed version:

```bash
python audit_financial_project.py --root examples/clean_demo_project
```

```text
AUDIT PASSED (8 verified, 1 skipped, 0 failed; author='John Doe'):
  em_dash=PASS(6), palette_ssot=PASS(1), executive_prose=PASS(3), excel_formulas=SKIP(0), author_metadata=PASS(1), raw_labels=PASS(2), pii_secrets_data=PASS(10), notebook_hygiene=PASS(1), ssot_parity=PASS(1)
```

Notice that checks with zero matching files report `SKIP(0)` explicitly instead of falsely claiming verification.

---

## What Is Included (Free, MIT License)

1. **`audit_financial_project.py`** (Zero third-party dependencies, Python `3.11+`):
   - **Check 1 (`em_dash`):** Zero em-dashes (`U+2014`) across Python, Markdown, HTML, SVG, Jupyter, and `.xlsx`/`.pptx` XML (skips Office `~$*` lock files and guards against corrupt/oversized archives).
   - **Check 2 (`palette_ssot`):** Token-aware scan (`tokenize`) ensuring zero hardcoded `#RRGGBB` or `RGBColor(0x..)` literals outside `viz/theme.py` (ignores comments and docstrings).
   - **Check 3 (`executive_prose`):** Word-boundary check flagging AI writing cliches, accounting misnomers (`` `balance sheet crisis` ``, `` `GAAP revenue` ``), and framework leaks (`` `@st.fragment` ``, Polars internals) in executive deliverables (strips Markdown code blocks/inline code to prevent false positives). Supports pinned local `.txt`/`.json` wordlists via `banned_phrases_files`, inline `extra_banned_phrases`, and domain-safe `allowed_phrases` in `finscience.toml`.
   - **Check 4 (`excel_formulas`):** XML-parsed check verifying every `.xlsx` under `reports/` contains live `<f>` formulas and zero real error cells (`<c t="e">`), without false positives on `=IFERROR(..., "#N/A")`.
   - **Check 5 (`author_metadata`):** Verifies configured author metadata across PDF (escaped literal + UTF-16BE `/Author`), XLSX/PPTX (XML-parsed `<dc:creator>`, zero stale `openpyxl`/`Steve Canny` defaults), and HTML (`dashboard/index.html` and `reports/**/*.html`).
   - **Check 6 (`raw_labels`):** Catches uncleaned `Title_Case_Underscore` database labels (`Media_and_Entertainment`, `Other_Tech`) inside SVG `<text>` elements and Markdown tables.
   - **Check 7 (`pii_secrets_data`):** Pruned directory walk flagging `.env` files, hardcoded API/cloud/private keys across root/src/tests/CI, raw SSN and Luhn-validated payment card PAN leaks in `reports/` and `data/gold/`, and tracked data files above your configured size ceiling (default `5.0 MB`).
   - **Check 8 (`notebook_hygiene`):** Recursively verifies every `notebooks/**/*.ipynb` code cell was executed and has zero error tracebacks.
   - **Check 9 (`ssot_parity`):** Confirms headline figures in `data/gold/executive_metrics.json` match formatted values in `reports/**/*.md` across configurable currency symbols (`$`, `€`, `£`, `₦`).

2. **`100-point-partner-rubric.md`**:
   - **26 atomic sub-criteria** across 6 weighted pillars summing strictly to `100` points (`25 + 20 + 20 + 15 + 10 + 10`) with exact proof requirements.
   - **8 Automatic Hard-Block Triggers** (instant `DO NOT SHIP` defects).
   - **8-Attack Hostile CFO / Judge Interrogation Checklist** + fillable Red-Team sign-off table.

3. **Finance-Safe AI Prose Wordlist (`wordlists/ai_prose_tells.txt`)**:
   - Curated offline `.txt` wordlist of multi-word AI cliches, filler transitions, accounting misnomers, and framework leaks, intentionally avoiding bare single-word bans on legitimate finance terms (`leverage`, `robust`, `comprehensive`, `material`).
   - Pair with `[audit].banned_phrases_files` (accepts `.txt` or flat/categorized `.json` files) and `[audit].allowed_phrases` in `finscience.toml`.

4. **Zero-Dependency Test Suite, Pre-Commit Hook & CI Workflow**:
   - `tests/test_audit_financial_project.py` (15 stdlib `unittest` tests; run with `python -m unittest discover -s tests -v`).
   - `.pre-commit-hooks.yaml` and `.github/workflows/ci.yml` (tested on Python `3.11`, `3.12`, and `3.13`).

---

## Wordlist Sources & Open-Source Attribution

`wordlists/ai_prose_tells.txt` is an original finance-safe curated wordlist informed by the public linguistic taxonomy in:
- **Wikipedia contributors, *Wikipedia:Signs of AI writing*** (`https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing`, CC BY-SA 4.0)

If your team wants broader prose coverage without adding network calls at runtime, vendor local `.txt` or `.json` files from these community repositories into `wordlists/` and list them under `[audit].banned_phrases_files` (paired with `[audit].allowed_phrases` to protect terms like `"operating leverage"` and `"robust standard errors"`):
- **`CWOnline/AIWords`** (`https://github.com/CWOnline/AIWords`) - categorized `.txt` and `.json` AI vocabulary lists
- **`FeedHive/ai-slop-detector`** (`https://github.com/FeedHive/ai-slop-detector`) - categorized `.json` AI-slop phrase catalog
- **`ammil-industries/vale-signs-of-ai-writing`** (`https://github.com/ammil-industries/vale-signs-of-ai-writing`) - Vale rules port of Wikipedia's *Signs of AI Writing*
- **`tbhb/vale-ai-tells`** (`https://github.com/tbhb/vale-ai-tells`) & **`tbhb/vale-write-good`** (`https://github.com/tbhb/vale-write-good`) - Vale AI-tell and plain-language rulesets

---

## Use It in Your Own Repository (30 Seconds)

```bash
# 1. Copy the CLI and config into your project
cp audit_financial_project.py /path/to/your-repo/scripts/
cp finscience.toml.example /path/to/your-repo/finscience.toml

# 2. Edit finscience.toml with your name/firm, then run before every commit
python scripts/audit_financial_project.py
```

### Useful CLI Options

```bash
python audit_financial_project.py --list-checks               # List all 9 check IDs
python audit_financial_project.py --format json               # Machine-readable CI / agent JSON
python audit_financial_project.py --author "Your Name"        # Override finscience.toml author
python audit_financial_project.py --skip em_dash              # Skip a specific check ID
```

### Pre-Commit Hook Integration (`.pre-commit-config.yaml`)

```yaml
repos:
  - repo: local
    hooks:
      - id: finscience-audit
        name: Financial Analytics Audit Gate
        entry: python scripts/audit_financial_project.py
        language: system
        pass_filenames: false
        always_run: true
```

---

## Free Lite Gate vs. Full Financial Science Agent Kit (Pro)

This open-source repository gives you the **verification gate** and **red-team rubric**. The full multi-agent operating system adds prevention rules and quantitative starter code *before* your agent writes a single line:

| Capability | Free Audit Gate (This Repo) | Full Financial Science Agent Kit |
| :--- | :---: | :---: |
| 9-Check Pre-Commit Audit CLI (`finscience.toml` + JSON mode) | Included | Included |
| 26-Criterion 100-Point Red-Team Rubric & 8 CFO Attacks | Included | Included |
| **Gate 0 Domain Charter + Vertical Tribal Rules** (Payments, Credit/IFRS 9, FX, SaaS, Green Finance, Fraud) | - | Included |
| **All 9 Modular Agent Skills (`00` to `08`)** covering Bronze-Silver-Gold, MECE, Confounding, Valuation, Prose, Compilers, Cockpit QA, Red-Team & Live Demo | - | Included |
| **3 Drop-In Typed Python Starters** (`shapley_3factor`, `FilterSymmetryError`, `bootstrap_ci`, `Payback/NPV/IRR`, `10k`-trial Monte Carlo + Tornado, `WCAG AA` Palette SSOT, ISO 32000-1 PDF Stamper) | - | Included |
| **One-Command Cross-Platform Multi-Agent Installer** (Claude Code, Cursor, Antigravity, Codex, Windsurf) | - | Included |
| **Monthly Vertical Rule Drops & Forensic Teardown Repos** | - | Pro Vault / Team |

Looking for the Full Financial Science Agent Kit, Pro Vault, or Advisory/FP&A Team Licenses? See the links in the project author's LinkedIn Featured section or open an issue to inquire.

---

## License

This Lite repository is released under the [MIT License](LICENSE).
