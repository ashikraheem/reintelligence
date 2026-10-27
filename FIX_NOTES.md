# Residential + City Comparison — regression fix

## Corrections

- Exactly matches the master workbook geography labels `India (Top 7)` and `Mumbai/MMR`.
- Populates geography/frequency/period selectors from actual observations, including India annual/half-yearly/quarterly.
- Renders side-by-side launches/sales columns, plus unsold inventory, months to sell or average price on a separate scale.
- Period hover explains all three plotted indicators, YoY %, units, record ID, publisher, calculation and caveat.
- All five KPI cards show current value, one-year change and five-year change where the corresponding prior period exists.
- City Comparison has Residential/Office grouped measure choices, complete quarter/half/year time axes with gaps for unreported intervals, four transformations, ranked city figures and source-hover details.
- City share is based on `India (Top 7)` series, and no longer silently uses a misspelled geographic key. Non-additive ratios do not receive misleading share calculations.

## Coverage limitations in the supplied data

- Ahmedabad quarterly launches and sales end in Q2 2025 in the supplied **consolidated master workbook**. Q3 2025 through Q3 2026 cannot be drawn until validated observations are added to Residential_DB and pushed to GitHub.
- Bengaluru quarterly average-price observations start in Q4 2024 and end in Q3 2026, eight observations. Earlier quarters are unavailable in the consolidated master.
- An absent YoY or five-year baseline displays `n/a` instead of an invented growth number.
- India Top 7 excludes Ahmedabad, and the source reports NCR and Mumbai/MMR as metro regions, not municipality boundaries.
- Publisher labels and modeled consensus are not independent validation of source accuracy.

## Installation

Replace the corresponding existing project files with the files in this package; then run:

```bash
python3 scripts/check_deploy_layout.py
python3 scripts/test_single_api.py
node --check public/dashboard_patch.js
python3 scripts/test_dashboard_regressions.py

git add -A
git commit -m "Fix residential and city comparison analytics"
git push origin main
npx vercel --prod
```

Your public dashboard URL remains your existing Vercel project URL. `public/dashboard_patch.js` must exist at the root `public/` directory next to `index.html`. The bundle's backend maintains the working single-function `/api/index?endpoint=...` design.

After deployment, hard-refresh the dashboard and verify India (Top 7) each frequency; Bengaluru quarterly average-price; City Comparison each transformation and geography; test `https://YOUR-DOMAIN/api/index?endpoint=status` to validate the workbook load.

## Verification scope

The supplied JavaScript has passed Node syntax and offline DOM/data chart-generation checks using all 13,259 records. The Excel loader returned structural PASS. Vercel production deployment and manual browser-based UI testing still require verification in your deployment account. The regression harness is not a substitute for source-level publisher checking.
