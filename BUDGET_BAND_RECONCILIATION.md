> **Superseded by research database v2.6 (30 October 2026).** This audit describes the v2.3 - v2.5 dashboard, which left band periods blank and added H1 + H2 itself. From v2.6 the workbook holds every band, period and geography of each publisher's scheme - launches, sales, unsold stock and months to sell - each labelled printed (`PUBLISHER BAND`), derived from printed figures (`DERIVED BAND (IDENTITY)`) or modelled by the band reconciliation (`MODELLED BAND ESTIMATE`); the dashboard computes nothing. See the v2.6 section of README.md and Method_Notes 27-33 in the workbook. Kept for the record.

# Budget-band source reconciliation — 29 October 2026

## Scope of the remediation

This update corrects a data-availability problem without inventing observations. It preserves **all 13,259 existing master-workbook source observations** unchanged. The dashboard dynamically adds calculated **annual budget-band sales** only when exactly one H1 and one H2 record exist for the identical geography, year, publisher, interval, and unit. Every calculated figure retains the two source record IDs and a calculation label. There are **310 qualifying annual band-value records** across supported locations/years, including a few duplicate or overlapping publisher thresholds that are not plotted together.

Annual percentage shares are calculated only if the annual bands from the same publisher partition `[₹0, ∞)` without gaps or overlaps. In all other cases missing shares remain unavailable. These are analytical derivations, not separately published observations; the half-year source counts sometimes originate from chart labels, geometry, or published percentages and may already be approximate.

**A flow is additive, but a stock is not:** Launches/sales can be summed across periods when consistent; unsold inventory is a point-in-time stock. Annual inventory must use an actual year-end value, not H1 + H2. Quarterly launches cannot be reconstructed by dividing annual launches by 4. National Top 7 and Top 8 totals are not interchangeable.

## Source-data gaps that remain

- **India budget launches, half-yearly:** no observations in the master database. India Top 7 annual and quarterly launches cannot be used to fabricate half-yearly launches.
- **India budget sales, quarterly:** no observations in the master database. India Top 8 sales are half-yearly. Annual sales can be summed only for matched H1/H2 bands, without inventing a Top 7 equivalent.
- **Bengaluru, Hyderabad and the other major cities, annual 2019 budget launches:** absent from master source observations. Neither annual city launches totals nor national shares determine each city's 2019 ticket-size mix.
- **2018–2024 quarterly city budget launches:** absent; existing ANAROCK annual budget data and later quarterly series cannot establish historical quarter-specific values.
- **Half-yearly city budget launches:** absent; annual and quarterly values for other periods cannot establish H1/H2 breakdowns.
- **Unsold inventory by budget band:** highly fragmented by period and original band taxonomy; forward reconstruction would require verified opening band-level inventory, band-level launches and sales **from the same methodology**, and adjustments for cancellations, reclassifications and stock revisions. Such a calculation is **not** justified by the present source workbook.
- Some publisher data use `Release period`, not `Annual`, because report period and economic reporting period do not necessarily coincide. They were not silently reclassified.

## Publisher provenance and next source-verification steps

Relevant published materials discovered for subsequent manual extraction:

1. ANAROCK *Bengaluru Q1 2024 Residential Market Viewpoints* (source displays Q1 2024 supply-budget shares): https://websitemedia.anarock.com/media/Bengaluru_Q1_2024_Residential_Market_Viewpoints_eaf14b68b7.pdf
2. ANAROCK *Indian Residential Market Annual Update 2024* (contains 2024 city budget distributions): https://websitemedia.anarock.com/media/ANAROCK_Research_Indian_Residential_Market_Annual_Update_2024_3b5aa5b04d.pdf
3. Knight Frank *India Real Estate — H1 2026*: https://www.knightfrank.co.in/research/reports/india-real-estate---office-and-residential-market---h1-2026
4. ANAROCK report *The Highs and Lows of Indian Real Estate in 2018*: https://api.anarock.com/uploads/research/The%20Highs%20and%20Lows%20of%20Indian%20Real%20Estate%20in%202018.PDF

None of those reports has been bulk-ingested into the deliverable. Publisher rights and exact geographic/time-series comparability must be verified before integrating new values. A report's availability alone does not demonstrate that every requested city-quarter-band combination is published.

## Files included

- `SOURCE_COVERAGE_MATRIX.csv`: 117 city/national geography × budget measure × frequency checks, listing source periods, missing 2017–2026 calendar periods and eligible annual sales derivation years.
- `DERIVED_ANNUAL_BAND_SALES.csv`: independently generated audit table for the 310 calculated observations, their H1/H2 IDs, and calculation.
- `scripts/test_budget_derivations.cjs`: validates sums back to original workbook records, rejects invented missing quarters/years, and checks complete-partition share mathematics.

## Deployment

Replace the contents of the application folder in your existing GitHub/Vercel project. From the repository root run:

```bash
python3 scripts/check_deploy_layout.py
python3 scripts/test_single_api.py
# Optional node data regression with a temporary JSON extraction created by the test harness:
node scripts/test_budget_derivations.cjs . /path/to/local_records.json

git add -A
git commit -m "Restore derivable annual budget sales and document genuine gaps"
git push origin main
npx vercel --prod
```

The application does not publicly expose a file-upload workflow; weekly workbook updates still use the version-controlled `data/master.xlsx` workflow.
