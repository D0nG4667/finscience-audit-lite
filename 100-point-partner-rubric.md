# 100-Point Executive Partner & Hackathon Judge Grading Rubric

Score every finished package against all **26 atomic sub-criteria** across **6 weighted pillars (`100` points total)** before tagging a release or submitting. Do not estimate pillar scores in bulk; grade every sub-criterion individually (`Full` / `Partial` / `0`) with verifiable evidence.

---

## 1. Granular 100-Point Scorecard (26 Sub-Criteria)

### Pillar 1: Business Impact & Valuation Integrity (25 pts)

| ID | Sub-Criterion | Max | Full-Credit Standard (`100%`) | Required Proof / Artifact |
| :--- | :--- | ---: | :--- | :--- |
| **1.1** | **MECE Quarantine Before Sizing** | 5 | Non-real demand (corrupted payloads, bots, velocity storms, unproven rails, duplicates) isolated into mutually exclusive, collectively exhaustive buckets before sizing upside. | Gold MECE mart + `test_attribution_and_spike.py` |
| **1.2** | **Filter-Symmetry & Scope Parity** | 5 | Identical outlier/burst exclusions applied to both numerator (`Target`) and denominator (`Benchmark`); adjacent dashboard KPI cards share one exact filter scope. | `assert_filter_symmetry` + `test_valuation_and_symmetry.py` |
| **1.3** | **Realistic Benchmarks & Take-Rate Math** | 5 | `P25 / P50 / P75` capture anchored to healthy in-sample cohorts (never degraded peer channels); take-rate cannibalization (`Conv_B * NetFee_B > Conv_A * NetFee_A`) and failure penalty costs checked. | `domain_rules.py` + valuation scenario table |
| **1.4** | **T12M Run-Rate & CFO Investment Case** | 5 | Annual recurring uplift sized on Trailing 12 Months (`T12M`), never `/N_months * 12`; major levers backed by `Contribution Margin`, `Payback`, `3-Year NPV at WACC`, `IRR`, and `ROI`. | `executive_metrics.json` + Excel scenario sheet |
| **1.5** | **Risk Sensitivity & Action Routing** | 5 | Seeded `10,000`-trial Monte Carlo (`P10/P50/P90`, `P(NPV > 0)`) and Tornado chart published; near-`$0` bot accounts routed to Risk Ops `Block` (`$0` upside) vs. proven whales to Account Management `Fix/Call`. | Monte Carlo table + operational call/block lists |

### Pillar 2: Executive Clarity, Originality & Human Voice (20 pts)

| ID | Sub-Criterion | Max | Full-Credit Standard (`100%`) | Required Proof / Artifact |
| :--- | :--- | ---: | :--- | :--- |
| **2.1** | **90-Second Page-1 / Screen-1 Test** | 5 | Page 1 and Screen 1 state the dollar problem, quarantined noise, #1 lever, Base (`P50`) uplift (total + T12M `/yr`), and Day-1 owner in short, plain human sentences. | 2-Page Decision Brief PDF + App Screen 1 |
| **2.2** | **Action Titles & Non-Redundant Suite** | 5 | Every chart and slide carries a complete takeaway sentence (zero topic labels like `"Monthly Analysis"`); Brief, Audit, Deck, Workbook, and Monograph each serve a distinct reader. | All PDF/PPTX headings + SVG titles |
| **2.3** | **Post-Quarantine Ranking Flip** | 5 | Explicitly compares market, sector, and top-account rankings before vs. after quarantine so decision-makers see where noise hid true commercial priorities. | Before/After Ranking Flip table in Brief & Audit |
| **2.4** | **Plain Human Voice & Honest Limits** | 5 | Schema boundaries stated in one plain sentence; jargon defined once in brackets; `0` em-dashes, `0` AI cliches, and `0` code/framework leaks (`@st.fragment`, Polars) in business prose. | `audit_financial_project.py` Checks 1 & 3 |

### Pillar 3: Forensic & Econometric Depth (20 pts)

| ID | Sub-Criterion | Max | Full-Credit Standard (`100%`) | Required Proof / Artifact |
| :--- | :--- | ---: | :--- | :--- |
| **3.1** | **Stratified Confounding Discipline** | 5 | Univariate jumps (ticket size, tenure, age band) stratified across structural confounders (`Channel x Corridor x Segment`) to rule out Simpson's paradox before claiming behavior. | Stratified confounding table in Audit PDF |
| **3.2** | **Exact Decompositions & Unbiased Rates** | 5 | Multiplicative period/spike bridges use exact zero-residual Shapley (`residual < 1e-9`) with zero spurious mix on exiting cohorts; rate denominators free of numerator leakage. | `shapley_3factor` + `test_attribution_and_spike.py` |
| **3.3** | **Calendar & Time-Series / Causal Rigor** | 5 | Monthly rates normalized for calendar/business days; survivorship bias checked; causal claims scoped properly (`DiD`/`ITS`/`PSM`); forecasts validated via expanding-window CV (`MASE < 1.0`). | Quantitative methods section + backtest metrics |
| **3.4** | **Uncertainty, Materiality & Model Risk** | 5 | Every p-value paired with a seeded bootstrap 95% CI and dollar materiality; any ML/scoring model ships with SHAP explainability, subgroup fairness audit, and `SR 11-7` Lite card. | `bootstrap_ci` outputs + Model Risk Card (or N/A note) |

### Pillar 4: Data Hygiene & Governance (15 pts)

| ID | Sub-Criterion | Max | Full-Credit Standard (`100%`) | Required Proof / Artifact |
| :--- | :--- | ---: | :--- | :--- |
| **4.1** | **Immutable Bronze & Cloud Lineage** | 3 | Raw source files untouched, hashed in SHA-256 `_manifest.json`, and mirrored as tracked 250-row `sample_*.parquet` files for cloud resilience. | `data/bronze/_manifest.json` + sample Parquets |
| **4.2** | **Dual Ledgers & Defect Catalog** | 3 | Zero silent row drops; `Source Baseline` vs. `Audit-Adjusted Ledger` reconciled to the cent; missing FX, `100x` unit errors, and corrupted payloads logged in `data_defect_catalog.parquet`. | `test_ledger_reconciliation.py` + defect catalog |
| **4.3** | **Clean Human Display Labels** | 3 | All dimension categories normalized in Silver; `0` raw `Title_Case_Underscore` labels leaking into SVG charts or Markdown tables; nulls labeled `"Unclassified"`. | `audit_financial_project.py` Check 6 |
| **4.4** | **PII, Secret & Data-Size Hygiene** | 3 | Zero `.env` files, zero hardcoded API/private keys, zero raw PII in reports/logs, and zero oversized (`> 5 MB`) tracked raw data files in Git. | `audit_financial_project.py` Check 7 |
| **4.5** | **Universal Native Author Metadata** | 3 | Configured `finscience.toml` author stamped across every PDF (`/Author`), XLSX/PPTX (`dc:creator` + UTC timestamps, zero `openpyxl`/`Steve Canny`), HTML, Markdown, and `.ipynb`. | `audit_financial_project.py` Check 5 |

### Pillar 5: Visual Polish & Interactive UX (10 pts)

| ID | Sub-Criterion | Max | Full-Credit Standard (`100%`) | Required Proof / Artifact |
| :--- | :--- | ---: | :--- | :--- |
| **5.1** | **Visual Pixel QA (Print & Slides)** | 3 | PDF pages and PPTX slides rendered to PNG and visually inspected: `0` clipped table rows, `0` overlapping labels, `0` mid-word truncations, `0` 2-line orphan PDF pages. | Rendered PNG inspection notes |
| **5.2** | **Palette SSOT & WCAG 2.1 AA** | 3 | All hex colors locked in `MappingProxyType` inside `viz/theme.py` (`0` hex/`RGBColor` leaks elsewhere); all text/background pairs pass `>= 4.5:1` contrast. | `audit_financial_project.py` Check 2 + `assert_wcag_aa` |
| **5.3** | **Responsive Cockpit & Instant Sliders** | 2 | Dashboard verified at `1440px` desktop and `390px` mobile with zero horizontal scroll traps, `@st.fragment` live sliders, and SSOT glossary tooltips. | Viewport QA + `test_streamlit_apptest.py` |
| **5.4** | **Offline Resilience & Demo Readiness** | 2 | Standalone offline HTML simulator runs with zero `.innerHTML`; QR/app links verified; timed 3-minute demo script + 10-question Q&A defense bank complete. | `dashboard/index.html` + Skill 08 checklist |

### Pillar 6: Engineering Reproducibility & QA (10 pts)

| ID | Sub-Criterion | Max | Full-Credit Standard (`100%`) | Required Proof / Artifact |
| :--- | :--- | ---: | :--- | :--- |
| **6.1** | **SSOT Engine, Typed IDs & Parity** | 3 | All business math centralized in `src/<pkg>/`; every bucket/lever keyed by frozen `dataclass` `*_id` (never substring label matching); Gold JSON headline figures match every report. | `schemas.py` + `audit_financial_project.py` Check 9 |
| **6.2** | **Live Excel Formulas & Clean Notebooks** | 3 | Every `.xlsx` contains live formulas (`=SUM`, `=SUMPRODUCT`, `=IFERROR`) with `0` error tokens; every `.ipynb` code cell is executed with `0` error outputs. | `audit_financial_project.py` Checks 4 & 8 |
| **6.3** | **AppTest Edge Slices & Clean Lint** | 2 | Headless `AppTest` covers all pages, ledger toggles, and sparse single-market edge slices with zero crashes; `ruff check` exits `0`. | `ruff check` + `test_streamlit_apptest.py` |
| **6.4** | **100% Statement Coverage & Hermetic CI** | 2 | `pytest --cov=<pkg> --cov-report=term-missing` reports `100%` statement coverage (`0` missed lines) with fast offline `use_browser=False` tests. | `pytest` coverage summary |

---

## 2. Automatic Hard-Block Triggers (Instant `DO NOT SHIP`)

Regardless of raw numeric score, **any single defect below blocks release** until resolved:

1. **Asymmetric Filter Leakage:** Outlier/bot exclusions applied to target numerator but omitted from benchmark denominator.
2. **Unquarantined Bot Upside:** Zero-realized-revenue bot/velocity accounts counted as recoverable commercial upside or routed to Sales outreach.
3. **Cross-Deliverable Numeric Drift:** Page 1 PDF, Slide 2 PPTX, Tab 1 Excel, Screen 1 App, and `executive_metrics.json` disagree on any headline dollar or rate.
4. **Dead Financial Workbook:** Any `.xlsx` deliverable containing zero live formulas (`<f>`) or any `#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, or `#N/A` error.
5. **Fabricated Telemetry:** Claiming unseen gateway error codes, customer intent, or metered data that do not exist in the raw schema.
6. **Secret / PII Exposure:** Any committed `.env`, API key, private key, raw client PII, or oversized raw dataset file.
7. **Broken Visual Layout:** Clipped table rows, overlapping data labels, or unreadable low-contrast text caught on PNG inspection.
8. **Failed Verification Gate:** Any non-zero exit from `ruff check`, `scripts/audit_financial_project.py`, or `pytest` (`< 100%` statement coverage).

---

## 3. Release Decision Bands

- **`92 - 100 pts` + `0` Hard-Blocks -> `SHIP`:** Ready for client boardroom, C-suite steering committee, or hackathon submission.
- **`85 - 91 pts` + `0` Hard-Blocks -> `REVISE`:** Fix every sub-criterion scoring below `80%` before final delivery.
- **`< 85 pts` or `>= 1` Hard-Block -> `BLOCK`:** Halt delivery, patch root causes in the SSOT engine, rebuild deliverables, and re-score.

---

## 4. The 8-Attack Hostile CFO / Judge Interrogation Checklist

Run every attack below against your finished numbers before signing off:

1. **"Show me the exact filter on both sides of your gap."** Are outliers/bots excluded symmetrically from *both* target and benchmark cohorts, and do adjacent KPI cards share one scope?
2. **"Is that really customer behavior, or just channel/mix confounding?"** Did you stratify by `Channel x Corridor x Segment` before attributing any jump to customer behavior?
3. **"Did you account for variable costs and take-rate cannibalization?"** If steering from Rail A to Rail B, did you verify net fee yield per attempt AND note failure-attempt penalty savings from blocking bots?
4. **"Why should I trust your annual run-rate?"** Is it anchored to the Trailing 12 Months (`T12M`) and normalized for calendar days / recent scale rather than a stale multi-year average?
5. **"Who gets blocked vs. called on Monday morning?"** Are `$0`-realized bot accounts routed strictly to Risk Ops rate limits while proven high-LTV whales are named for Account Management?
6. **"What if your key assumption is wrong by 2x?"** Does your sensitivity table (`0.5x..2.0x` retry scale or `P25/P50/P75` + Monte Carlo) prove the #1 lever still dominates under stress?
7. **"What can this data NOT prove?"** Did you state schema limits (`no error_code`, `monthly grain`, `macro benchmark vs. metered emissions`) honestly in one plain sentence?
8. **"Do Page 1, Slide 2, Tab 1, Screen 1, and your 3-minute speech say the exact same dollar?"** Zero cross-deliverable drift allowed.

---

## 5. Red-Team Sign-Off Template (Include in Final Audit Note)

```markdown
### Partner Red-Team Sign-Off
| Pillar | Score | Max | Deductions / Evidence Notes |
| :--- | ---: | ---: | :--- |
| 1. Business Impact & Valuation Integrity | __ | 25 | |
| 2. Executive Clarity & Human Voice | __ | 20 | |
| 3. Forensic & Econometric Depth | __ | 20 | |
| 4. Data Hygiene & Governance | __ | 15 | |
| 5. Visual Polish & Interactive UX | __ | 10 | |
| 6. Engineering Reproducibility & QA | __ | 10 | |
| **TOTAL** | **__** | **100** | **Hard-Blocks: 0 | Verdict: SHIP / REVISE / BLOCK** |
```
