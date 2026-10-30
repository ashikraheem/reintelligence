# Production acceptance checklist (perform on the actual Vercel URL)

## Deployment and data fidelity
- [ ] Root `/` loads with no console JavaScript errors.
- [ ] `/api/status`: expected total records, `validation=PASS`, `stale=false`, `source=Bundled Excel snapshot`.
- [ ] `/api/validation`: all three sector summaries are nonempty, and no `ERROR` issues.
- [ ] `/api/data`: record IDs/values agree with a spot-check against actual Excel cells (5 residential, 5 office, 5 macro); original source/method fields Q–U are present.
- [ ] Week-one test: update workbook on a separate branch or push controlled test data, confirm SHA-256 changes and new deployed KPI; then restore original.

## Residential
- [ ] Geography: India top 7, NCR, MMR, Bengaluru, Pune, Hyderabad, Chennai, Kolkata (availability dependent).
- [ ] Frequency: Annual / Half-yearly / Quarterly; period list changes appropriately.
- [ ] KPI figures: launches, sales, unsold stock, months to sell, average price; compare with Excel.
- [ ] Historical chart: period ordering, line selector; every period has a figure, and a fill a publisher did not print names its method in the tooltip.
- [ ] City contribution: sales, launches, unsold; shares must use compatible geographies and frequency.
- [ ] Chart provenance: hover displays correct record ID, class, method, publisher references.

## Other tabs
- [ ] City Comparison: measure, annual/half-yearly/quarterly, Level, Index, YoY, Share of India, ranking.
- [ ] Offices: geography/frequency/period and leasing/completions/vacancy/rent trends.
- [ ] Price Bands: each publisher's own bands; launches and sales bars in every period with the unsold stock / months to sell / average price line; solid / striped / hatched = printed / derived / modelled, with the tooltip naming the method and source; units / share switch; a frequency a publisher does not print for a geography (Ahmedabad by quarter) says so and shows half-years.
- [ ] Rates & Macro: series availability and correct period alignment; verify reported RBI policy changes separately.
- [ ] Data & Method: audit report opens; missing values and method flags are not concealed.

## Mobile, accessibility, robustness
- [ ] Check desktop, tablet, phone widths; no clipped selectors or chart labels.
- [ ] Try no-data selection and long time-series; no `NaN`, `Infinity`, fabricated zeros or browser crashes.
- [ ] Confirm updates are Git commits, **not live edits to the workbook on your computer**.
- [ ] Check workbook source/licensing rights before making public.

**Evidence status:** The bundled Excel parser and API have local tests. The items above require manual testing against a real deployed URL; they have not all been independently verified.

## Explicit endpoint route smoke check
- [ ] `/api/status`, `/api/data`, `/api/validation`, `/api/health` respond with HTTP 200 on production.
- [ ] Vercel deployment Functions tab lists deployed Python routes.
- [ ] Latest GitHub commit includes `api/status.py` and `vercel.json` at project root.
