# Cleaning Log

Principles: the raw files in `data/raw/` are never modified (SHA-256 checksums are verified at the end of every run);
**no records are deleted** – suspicious rows are flagged; every decision, including "checked, nothing to change", is listed below.
`rows_affected` = rows changed, flagged, or failing the step (0 = checked and clean).

| step | table | column | action | rows_affected | rationale |
|---|---|---|---|---|---|
| 1 | ALL | text columns | trim whitespace / lower-case e-mails | 0 | Checked every text column: no leading/trailing/double spaces and no upper-case e-mails found. No change needed. |
| 2 | properties | zip_code | stored as 5-character text (left-pad with zeros if needed) | 0 | ZIP codes are identifiers, not numbers. Loaded as text so leading zeros (e.g. Boston '02139') are never lost; 0 raw values needed padding. |
| 3 | agencies | zip_code | stored as 5-character text (left-pad with zeros if needed) | 0 | ZIP codes are identifiers, not numbers. Loaded as text so leading zeros (e.g. Boston '02139') are never lost; 0 raw values needed padding. |
| 4 | agent_agencies | start_date | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). |
| 5 | agent_agencies | end_date | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). NULL = tenure still open. |
| 6 | appraisals | appraisal_date | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). |
| 7 | clients | created_at | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). |
| 8 | inspections | inspection_date | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). |
| 9 | offers | offer_date | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). |
| 10 | properties | created_at | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). |
| 11 | property_neighbourhoods | assigned_date | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). |
| 12 | repairs | repair_date | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). |
| 13 | transactions | transaction_date | parse to datetime | 0 | Converted text to real dates. 0 unparseable values (set to NULL, none guessed). |
| 14 | clients | flag_duplicate_email | add flag | 6 | Same e-mail on different client_ids (different phone numbers). Cannot prove they are the same person, so records are kept and flagged, not merged. |
| 15 | transactions | flag_same_day_property_sale | add flag | 7,439 | Same property sold more than once on the same date. Possible duplicates or data-entry issue; kept and flagged. KPI sensitivity to excluding them is reported. |
| 16 | transactions | flag_sale_before_client_created | add flag | 63,969 | Transaction dated before the client's created_at. Chronologically inconsistent; kept and flagged. clients.created_at is not used as a first-purchase date. |
| 17 | offers | flag_offer_before_client_created | add flag | 8,143 | Offer dated before the client's created_at. Kept and flagged. |
| 18 | repairs | flag_future_date | add flag | 10 | Repair dated after the as-of date 2026-12-06; could be a scheduled repair, so kept and flagged. |
| 19 | ALL | rows | no rows removed | 0 | No exact duplicates, orphan foreign keys, null keys or non-positive amounts were found, so nothing had to be deleted. All suspicious rows are flagged, not dropped. |
| 20 | transactions / offers / properties | amounts | no outlier removal | 0 | All prices are positive and bounded (85,000 – 2,399,932); extreme values are legitimate observations within that range and are kept. |
| 21 | neighbourhoods | (all) | kept as-is, excluded from analysis | 0 | Neighbourhood assignments fail the reliability test (see data quality report) – the data is loaded for completeness but not analysed. |
| 22 | agent_agencies | (all) | kept as-is, excluded from agency-level analysis | 0 | Agency tenures cover only a minority of sales – see data quality report. Agent performance uses transactions.agent_id only. |

Total rows removed: **0**. Rows flagged (some rows carry several flags): see the Data Quality Report.
