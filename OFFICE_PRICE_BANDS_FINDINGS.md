> **Superseded by research database v2.6 (30 October 2026).** This audit describes the v2.3 - v2.5 dashboard, which left band periods blank and added H1 + H2 itself. From v2.6 the workbook holds every band, period and geography of each publisher's scheme - launches, sales, unsold stock and months to sell - each labelled printed (`PUBLISHER BAND`), derived from printed figures (`DERIVED BAND (IDENTITY)`) or modelled by the band reconciliation (`MODELLED BAND ESTIMATE`); the dashboard computes nothing. See the v2.6 section of README.md and Method_Notes 27-33 in the workbook. Kept for the record.

# Office and price-band source audit — v3

## What is demonstrably missing in the master workbook

The revised dashboard **does not fabricate or distribute figures across periods**. It distinguishes missing source observations from missing chart rendering.

* **Bengaluru, office, quarterly:** gross leasing and completions have reported quarterly observations; quarterly vacancy, average rent, and net absorption have **zero** observations in the consolidated workbook. These do not become quarterly figures merely because annual or half-year data exist.
* **Bengaluru, residential budget launches:** annual figures start in **2017**, but actual quarterly band-level counts start only in **Q1 2025**. Earlier quarterly observations cannot be inferred from the annual percentage splits.
* **Bengaluru, residential budget sales:** the workbook has half-yearly, not annual or quarterly, ticket-size sales observations; the separate publisher “Release period” figures are irregular and do **not** constitute a regular quarterly sequence.
* **India geography:** there is no literal `India` geography in the database. Budget launches are published for **India (Top 7)** at annual and quarterly frequencies; budget sales exist for **India (Top 8)** at half-yearly frequency. These geographies are not equivalent and are not merged silently.
* **Band-level months-to-sell and price per sq ft:** neither is measured at ticket-size band granularity in the master. A selector is provided but the graph explicitly displays an unavailable-data explanation rather than assigning city-level ratios to bands.

## Corrected application behavior

- Office geography / frequency / period filters are populated from recorded data, and the period list derives from the union of available relevant measures.
- Office gross leasing and completions are plotted as **clustered bars**; vacancy uses the right-hand axis only when a matching quarterly/half-yearly/annual observation exists.
- Average rent chart does not substitute average *transacted* rent, which is a different series.
- The Price Bands geography filter distinguishes Top 7 from Top 8, with provenance retained.
- Price Bands unit and share charts are both populated **only from actual budget-band records**. The percentage view reads the explicit `Launches budget share`, `Sales budget share`, or `Unsold inventory budget share` metric for matching band/period, not an arbitrary normalized proportion.
- Overlapping broad bands (for example `>5 mn` and `5-10 mn`) are excluded from the displayed non-overlapping partition. Coverage and category mismatches are warned about rather than hidden.
- The Price Band selector drives the side-by-side launch and sales comparison, with an unsold inventory line **when the matching budget band, period and geography exist**.
- Missing quarters remain visible in the calendar domain. They are not connected with synthetic values.
- Hover source metadata is preserved, including record ID, publisher, methodology and source.

## Hard methodological limitations

Many budget launch bands are defined by ANAROCK (e.g. `<40L`, `40-80L`, `80L-1.5Cr`), whereas Knight Frank budget sales use different boundaries (e.g. `<5 mn`, `5-10 mn`, `10-20 mn`). A filter selects the **exact original band**, not a mathematically unjustified overlap mapping. Consequently, the launches-and-sales clustered chart may show only one of the series for many band selections. That is correct given this source. To have both metrics for the *same* band across all cities and periods, the original publishers must be sourced at a common band taxonomy, or a separate defensible allocation model must be approved and explicitly labeled.

`DATA_COVERAGE_REPORT.csv` supplies the geography-by-metric-by-frequency counts, start/end periods and missing intervening calendar periods.

## Validation scope

Local parser validation: 13,259 records, PASS. JavaScript syntax PASS. Offline DOM mock tests: 84 Office/Price Bands combinations passed; existing Residential and City Comparison regression tests passed. Tests do not replace a real-browser or real-Vercel acceptance test.
