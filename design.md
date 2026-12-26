# HarvestIQ - Design Document - Braj Oil and General Mills Pvt. Ltd.
**Target release:** 1.0 
- **Client:** Braj Oil and General Mills Pvt. Ltd., Bharatpur
- **Client contact:** Pooja Garg, Director, Purchase
- **Project:** HarvestIQ — Mustard Seed Procurement Analytics
- **Document status:** Draft for client approval
- **Document version:** 0.1

## 1. Purpose and scope

The system will provide a reconciled, privacy-safe view of Braj Oil's Sarson procurement, compare gate and mandi purchases on a common 42% oil basis against the Bharatpur mandi modal price, and show purchase volume during government MSP procurement weeks.

Included in Release 1.0:
- Load the twelve monthly transaction files for December 2025 through November 2026 without editing the source files.
- Analyse **Sarson (Mustard) only**, as confirmed by the client on 24 December 2026. Exclude Taramira, Tara and Rai from the Sarson analysis and account for excluded rows in the row disposition report.
- Obtain daily mustard modal prices and arrivals for Bharatpur and Nadbai from Agmarknet/publication sources, preserving raw downloads and recording source, download date, mappings and missing days.
- Produce documented clean tables, measures, a Streamlit dashboard, a findings report of no more than six pages and a data quality note.

Out of scope: price/arrival forecasting (Release 2.0), oil and cake yield analysis, and oil selling-price analysis beyond contextual display.

## 2. Data Flow
1. **Input files:**  
- Twelve original monthly Braj Oil transaction CSV exports.
- Agmarknet daily mustard price and arrivals files.

2. **Cleaning steps:** 
- Ingest with Python 
- Standardise column names and date/number formats 
- Validate every column
- Classify Sarson and procurement rows
- Normalise units and rates
- Apply documented oil/moisture rules 
- Identify duplicates, test rows and exceptions
- Pseudonymise farmer identities
- Reconcile every source row to a disposition.

3. **Output tables:** DuckDB-managed, documented SQL models persisted as Parquet: `fact_purchases`, `dim_farmer_code`, `dim_buy_point`, `dim_date`, `fact_lab_results` (where linkable), `fact_market_daily`, `fact_msp_weeks`, and `row_disposition`/quality audit outputs; publish aggregated dashboard and report datasets without personal data.

## 3. Architecture and repository layout

**Stack:** Python 3.11+, DuckDB over Parquet, Polars or pandas for ingestion, Pandera or Great Expectations for validation, Streamlit, Docker and GitHub Actions. SQL is the documented transformation layer; each business measure is defined once and reused by dashboard/report queries.

Proposed repository layout:

```text
.
├── design.md
├── README.md
├── decision_log.md
├── pyproject.toml
├── Dockerfile
├── docker-compose.yml
├── .gitignore
├── config/
│   ├── column_mapping.yml
│   ├── market_mapping.yml
│   └── validation.yml
├── data/
│   ├── raw/                 # local/restricted; never commit client files
│   │   ├── client/           # twelve original monthly CSVs
│   │   └── public/           # unchanged public market downloads
│   ├── interim/              # reproducible intermediate files
│   └── processed/            # generated Parquet; no personal data
├── src/harvestiq/
│   ├── ingest.py
│   ├── validate.py
│   ├── clean.py
│   ├── market_data.py
│   ├── build.py
│   └── measures.py
├── sql/
│   ├── 01_staging.sql
│   ├── 02_dimensions.sql
│   ├── 03_facts.sql
│   └── 04_marts.sql
├── app/streamlit_app.py
├── reports/
├── logs/                     # sanitised run logs only
└── tests/
```

Raw client files, personal data, credentials and unredacted logs must be excluded from Git using `.gitignore`. Access to raw files is restricted to the local/runtime data area. The build must not print names, phone numbers or raw row contents in logs or exceptions.

## 4. Source data and ingestion

### 4.1 Client transaction files

The twelve supplied monthly CSVs share these observed columns: `TXN_NO`, `TXN_DATE`, `TYPE`, `PARTY_CODE`, `PARTY_NAME`, `MOBILE`, `VILLAGE`, `VARIETY`, `GRADE`, `QTY`, `UNIT`, `RATE`, `AMOUNT`, `MARKET`, `PAY_DATE`, `REMARKS`, `OIL_PCT`, `MOISTURE`.

Files are read as received; no manual Excel edits. Each input file receives a file-level checksum, source filename, ingestion timestamp, parsed row count and run identifier. Original values remain available in the restricted raw layer. Transformations are code-based and traceable to source file and row number.

### 4.2 Public market data
Public market data will be collected from a reliable government source to compare Braj Oil's procurement prices with mandi prices.
Required information:
- **Commodity:** Mustard (Sarson)
- **Markets:** Bharatpur and Nadbai
- **Data required:** Daily modal prices and daily arrivals
- **Period:** 01 December 2025 to 30 November 2026
- **Primary source:** Agmarknet — source and dataset selection pending verification.
- **Dataset URL:** To be recorded after selecting and verifying the dataset.
- **Download date:** To be recorded at the time of each download.
- **Fallback source:** Open Government Data platform (data.gov.in), subject to dataset availability and verification.
- **Data handling:** Original downloads will be preserved unchanged. Source name, dataset name, URL, download date, market mapping, units and missing dates will be recorded.
- **Missing data:** Missing market-day records will be reported. No values will be silently estimated or filled in.

## 5. Cleaning, row accounting and validation

Every row from every monthly file receives exactly one auditable disposition:
- `loaded`: valid for the Sarson procurement model;
- `loaded_corrected`: retained after a documented, rule-based correction;
- `set_aside`: excluded with a reason code and source-row reference.

The monthly and overall counts must reconcile: source rows = loaded + loaded_corrected + set_aside. The quality report lists counts by month, disposition and reason. Exact duplicates and test rows are set aside and listed, not silently deleted. The raw files remain unchanged.

### 5.1 Validation on every run

Checks run for every column and every input file. A failed critical check stops the pipeline with a clear, sanitised error. Checks include:
- Required columns present; unexpected columns reported; data types and parseability checked.
- `TXN_NO`/source row traceability; null and duplicate checks.
- `TXN_DATE` and `PAY_DATE` parseable and within plausible bounds; date-order exceptions flagged.
- `TYPE`, `VARIETY`, `GRADE`, `UNIT` and `MARKET` values profiled against configured mappings; unknown values quarantined for review.
- `QTY` positive and numeric; unit recognised; conversions reconcile.
- `RATE` and `AMOUNT` numeric and non-negative where applicable; rate unit inferred only by the documented BRD rule and exceptions flagged.
- `OIL_PCT` and `MOISTURE` numeric after normalising percent notation; blanks and `nt` remain missing/unknown, never imputed without approval; plausible ranges checked.
- `PAY_DATE` available for payment-delay calculation; missing dates excluded from that measure and counted.
- Public market data: one row per market/variety/day after source resolution; prices positive; minimum ≤ modal ≤ maximum; units and arrivals units checked; missing days reported.

Validation thresholds and accepted exceptions are configuration-driven and covered by automated tests. Do not log personal values in failure messages.

### 5.2 Unit and rate normalisation

The BRD states 1 bori = 50 kg and the canonical quantity unit is quintal (1 quintal = 100 kg). Therefore: `qty_qtl = qty_kg / 100`; `qty_qtl = qty_bori * 0.5`; `qty_qtl = qty_qtl` for quintal inputs.

The BRD rate rule is: a rate below 200 is per kg; otherwise it is per quintal. Convert to rupees per quintal: `rate_rs_per_qtl = rate * 100` for per-kg rates, otherwise `rate`. Retain original rate and unit-inference flag for audit. Ambiguous or inconsistent amount/rate combinations are flagged, not silently repaired.


## 6. Proposed clean tables

| Table | Grain/Key | Build Method |
|---|---|---|
| `fact_purchases` | One accepted Sarson procurement transaction | Build from validated transaction rows after Sarson and procurement classification, unit conversion and documented adjustments. |
| `dim_farmer_code` | One pseudonymous farmer code | Generate pseudonymous farmer codes from farmer identifiers. |
| `dim_buy_point` | One buying point / market | Standardise buying point and market names using approved mappings. |
| `dim_date` | One calendar date | Generate calendar dates with week, month and year attributes. |
| `fact_lab_results` | One lab test / linked transaction | Build from available lab records where a reliable transaction link exists. |
| `fact_market_daily` |  One market, commodity and date | Build from validated daily public market price and arrivals data. |
| `fact_msp_weeks` | One district procurement week/date range | Build from reviewed market/remarks mappings and dated government evidence. |
| `row_disposition` | One source row | Build one audit record for every source row, including its disposition and reason. |

If a daily lab register or another source is not provided, the design will not fabricate lab rows. Linkage to the transaction ledger uses a confirmed common key where available; unmatched records remain explicitly unmatched.

## 7. Business measures and provisional calculation rules

Measures are implemented once in `sql/04_marts.sql` or `src/harvestiq/measures.py` and reused everywhere. The following uses BRD rules and provisional assumptions where the client has not yet decided.

### 7.1 42% oil-basis price

BRD rule: standard oil content is 42%; for each **full** percentage point above 42, increase price by 2%; for each full percentage point below 42, reduce price by 2%.

Provisional formula, pending client confirmation:

`full_point_delta = trunc_toward_zero(oil_pct - 42)`

`oil_basis_rate = normalised_rate_rs_per_qtl * (1 + 0.02 * full_point_delta)`

The truncation means a fractional difference does not earn/lose a full 2% step. Preserve the measured oil percentage and the adjustment separately. If oil is missing/`nt`, do not assume 42%; mark oil-basis rate unavailable and exclude that row from oil-adjusted comparisons while retaining it in row accounting and unadjusted totals.

### 7.2 Moisture adjustment

BRD rule: above 8% moisture, deduct 1% of weight for each full percentage point. 
Provisional formula:

`moisture_full_points = floor(max(moisture_pct - 8, 0))`

`net_qty_qtl = gross_qty_qtl * (1 - 0.01 * moisture_full_points)`

This is a quantity/weight adjustment, not an additional rate adjustment. Keep gross and net quantity separately. Missing moisture is not treated as 8%; show as unknown and do not apply a moisture deduction.

### 7.3 Core measures

- Purchase volume: sum of accepted procurement `net_qty_qtl` (also expose gross quantity) by week, channel and month.
- Price paid per quintal on 42% oil basis: transaction oil-basis rate, with weighted averages weighted by the agreed quantity basis.
- Paid vs Bharatpur modal: oil-basis purchase rate less same-day Bharatpur modal price, in rupees/quintal and percentage terms where both values exist.
- Gate vs mandi: compare gate and Bharatpur/Nadbai mandi procurement on the same 42% basis, by week; clearly identify the selected benchmark market and price statistic.
- Payment delay: calendar days between transaction date and payment date; report distribution and missing-date count.
- MSP-week volume: procurement volume during identified MSP-open weeks compared with non-MSP weeks; report weekly volume and descriptive change. Do not claim causation from a simple before/during comparison.
- Oil/moisture quality: distribution and averages for records with valid tests; village-level average oil content only as coded/aggregated output and only if sample sizes are adequate.

## 8. MSP-week identification

The client has no official centre list and instructed the team to use market and remarks data in the files. Provisional approach:
1. Profile distinct `MARKET` and `REMARKS` values and identify explicit MSP/government procurement-centre references using transparent keyword/rule matching.
2. Separately research dated government/public notices for Bharatpur district procurement-centre operating periods; store source, publication date, URL and extracted date range.
3. Build a reviewed mapping of centre/market labels and week/date ranges, with confidence (`confirmed`, `probable`, `unresolved`).
4. Do not classify ambiguous rows or weeks as confirmed MSP activity. Present unresolved cases separately and request client review.

The date windows must be supported by a recorded source. A keyword match alone is not proof that a centre was open. MSP-week volume results will state the evidence and limitations.

## 9. Dashboard, reports and performance

Streamlit dashboard pages/sections:
- Executive summary: total Sarson volume, channel mix and key price comparison.
- Oil-basis price: purchase rates vs Bharatpur modal, gate vs mandi, weekly trends and missing-data flags.
- MSP weeks: weekly volume with sourced MSP periods highlighted.
- Quality and payments: oil/moisture summaries and payment delays.
- Data quality: monthly row reconciliation, exclusions, missing public-market days and unresolved mappings.

Filters: date range, buying channel/market and other non-identifying business dimensions. Farmer names and mobile numbers are never displayed. Dashboard should open in under five seconds on an ordinary laptop and remain usable on a phone screen; performance will be measured on the agreed test environment.

The findings report is limited to six pages and each finding links to a clean table/query. The data quality note lists every issue, treatment and row count. Avoid unsupported causal claims about MSP impact.

## 10. Privacy and security

- Farmer names and phone numbers must not appear in the dashboard, report, logs, screenshots, processed outputs or Git repository.
- Use a stable pseudonymous farmer code generated with a project-specific secret kept outside the repository. Do not use plain unsalted hashes of names or phone numbers.
- Keep raw client files out of version control and restrict access. Do not commit secrets, credentials or personal data.
- Sanitise logs and error messages; automated tests scan published outputs for personal-data columns/patterns.

## 11. Reproducibility, tests and release

One documented command (for example, `make build`) rebuilds the outputs from unchanged client raw files and unchanged public downloads. Docker pins the runtime environment. GitHub Actions runs validation and unit tests on every pull request, including a test for each validation rule and each measure. Two clean rebuilds must produce equivalent tables and reconciled row counts.

Release artefacts: tagged source, dashboard address, sanitised run logs for all twelve months, data quality note, approved design document, findings report, release note and demo video (maximum eight minutes).

## 12. Risk and Mitigations

| Risk | Potential impact | Mitigation |
|---|---|---|
| Missing or incorrect transaction data | Inaccurate analysis | Validate every column and record exceptions. |
| Duplicate or test transactions | Incorrect purchase volumes | Identify and set aside with documented reasons. |
| Unclear transaction types | Incorrect procurement classification | Obtain client confirmation and quarantine unknown types. |
| Missing public market data | Incomplete price comparison | Record missing dates and source details. |
| Unconfirmed oil and moisture rules | Incorrect calculations | Keep calculations provisional until client confirmation. |
| Incorrect MSP-week identification | Misleading volume analysis | Use dated public evidence and mark uncertain cases unresolved. |
| Exposure of farmer information | Privacy risk | Pseudonymise farmer identities and exclude personal data from published outputs. |

## 13. Assumptions and decision log

The client confirmed on 24 December 2026 that Sarson only is in scope. For the remaining unanswered points, the team records these as **provisional assumptions, not client-approved requirements**:

| ID | Open question | Provisional approach | Confirmation needed |
|---|---|---|---|
| D-01 | Oil-basis formula | Apply ±2% per completed 1 percentage-point deviation from 42%; fractional points do not count; truncate toward zero. | Confirm treatment of fractional oil percentages and whether formula applies to all channels. |
| D-02 | Moisture treatment | Apply 1% quantity deduction per completed point above 8%; do not alter rate. | Confirm treatment of fractional moisture and missing tests. |
| D-03 | Transaction types | Treat `Kharid`, `PUR` and `Purchase` as provisional procurement candidates, subject to client confirmation; exclude sales such as `Tel bikri`, `Khal bikri` and `Sale`; quarantine unknown transaction types. | Confirm category equivalence and any additional procurement types. |
| D-04 | Purchase volume | Count accepted Sarson procurement rows only; report gross and moisture-adjusted net quintals separately. | Confirm which quantity basis is preferred for headline volume. |
| D-05 | Bori conversion | 1 bori = 50 kg = 0.5 quintal, per BRD. | No further confirmation expected unless source evidence conflicts. |
| D-06 | MSP identification | Combine explicit market/remarks indicators with dated government/public evidence; ambiguous cases remain unresolved. | Client review of inferred centre labels and dates where possible. |
| D-07 | Missing market/oil/moisture | Preserve missing values; do not impute; exclude from measures requiring the missing value and disclose counts. | Confirm whether any approved fallback is required. |
| D-08 | Lab linkage | Link only on a reliable common identifier; otherwise mark unmatched and do not infer a match. | Confirm available register identifiers and whether mandi lots are tested. |
| D-09 | Benchmark markets | Use Bharatpur modal as the primary price benchmark; include Nadbai market series for the requested mandi comparison. | Confirm exact market mapping and whether Nadbai should be a separate comparator. |
| D-10 | Price statistic | Use daily modal price as primary benchmark, consistent with BRD R6/R12; retain min/max for context and validation. | Confirm if any alternative statistic is wanted. |
| D-11 | Comparability | Compare only Sarson records on a common quintal and 42% oil basis; moisture-adjusted volume is shown separately. | Confirm handling of grade differences and missing oil tests. |
| D-12 | KPIs/reports | Deliver the BRD must-have measures, Streamlit dashboard, six-page maximum findings report and data quality note. | Confirm any preferred additional KPI or export format. |

All decisions, evidence, approver and decision date must be added to `decision_log.md`. Update this table only when a written client decision is received. No provisional assumption should be presented as client-approved.


## 14. Delivery plan and approval control

- **Design approval:** Submit this document to Pooja Garg through the Team Workspace by 28 December 2026, including the GitHub repository link and a short summary. Record the actual submission date and client response.
- **First data slice:** The initial phase is limited to loading the transaction data, reconciling all source rows, and joining one month of transaction data with public market prices.
- **Build gate:** No development beyond this first data slice will be undertaken until written client approval of this design or written permission to proceed is received.
- **Change request:** If the client raises the one planned change in week 2, respond within two working days with its impact, effort and risk.
- **Status:** Send a concise weekly status note covering completed work, planned work, blockers and pending client questions, according to the agreed project schedule.

### Client approval record

| Field | Status |
|---|---|
| Document sent to client | Pending — not yet submitted |
| Submission deadline | 28 December 2026 |
| Actual send date | Not yet recorded |
| Client written approval | Pending |
| Approval date / reference | Pending |
| Build beyond first slice | **Blocked until written approval or written permission to proceed** |

