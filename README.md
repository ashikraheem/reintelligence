# India Real Estate Intelligence — weekly Excel updates on Vercel

This is an Excel-backed dashboard for **GitHub + Vercel Hobby**. It contains the four-sheet workbook (`README`, `Residential_DB`, `Office_DB`, `Macro_DB`) and the dashboard displays all three data tabs. The bundled workbook has 13,259 observations at the time of packaging.

**Architecture:** local Excel file → validated copy at `data/master.xlsx` → GitHub commit → Vercel automatic deployment → `/api/data` and dashboard. This is **weekly deployment-based synchronization**, not real-time remote file watching. No Google Drive or public Excel link is required.

## Fix for homepage `/` returning Vercel `404 NOT_FOUND`

The frontend is in `public/index.html`. `vercel.json` now explicitly selects `public` as the static output directory and rewrites `/` to `/index.html`. Python functions continue to be defined separately under `api/`. The failure can also result from the Vercel project pointing at the wrong GitHub repo, branch, or root directory.

**Vercel project settings:** Framework Preset `Other`; Root Directory `./` (repository root); Build Command **not overridden**; Output Directory **not overridden in the dashboard** (the committed `vercel.json` specifies `public`). If you previously enabled an override, disable it. Push the corrected repository contents and confirm the deployed commit under Deployments.

**After redeployment:** test `/` (HTML), `/index.html` (HTML), `/api/health` (JSON), and `/api/status` (JSON). A failure at `/` alone indicates frontend routing/output; failures at both `/` and `/index.html` indicate the static output directory/root is not included in the deployment; an API-only 404 indicates Python routing/build.

## Fix for `/api/status` returning HTTP 404

The previous package rewrote `/api/status` to `/api/index.py`, which can fail Vercel function routing. This corrected version uses real file-based Vercel endpoints (`api/status.py`, `api/data.py`, `api/validation.py`, `api/health.py`) with no API rewrites. Deploy **the contents of this updated package**, not just `index.html`. The project root must contain `vercel.json` and `api/`.

If the frontend works but `/api/status` returns 404 after redeployment, inspect Vercel → Deployments → latest deployment → Functions: confirm `/api/status` exists. Check that project root is `./`, no explicit output directory excludes `api`, and the latest commit contains `api/status.py`. If the endpoint returns 500 rather than 404, inspect Function logs for dependency/import errors.

## One-time deployment setup

1. Download and unzip the project. Keep `vercel.json`, `api/`, `data/`, `public/`, `scripts/`, `.github/` and `requirements.txt` at the repository **root**.
2. Install **GitHub Desktop** (https://desktop.github.com) or Git. In GitHub Desktop, use **File → Add local repository**; if prompted, create a repository at the unzipped folder. Use **Publish repository**, choose a name like `india-real-estate-intelligence`, and uncheck **Keep this code private** only if you *intentionally* want the repository to be public. A **private** repository is recommended, but does not restrict access to the deployed site.
3. In https://vercel.com select **Add New → Project → Import Git Repository** and select the repository. Framework preset **Other**, root directory **./**. Leave build command and output directory at their defaults. Deploy. Do **not** set `EXCEL_DOWNLOAD_URL` for weekly Git updates.
4. Open the Vercel deployment URL. Test `/api/health`, `/api/status` and `/api/validation`. The status must show `Bundled Excel snapshot`, `validation: PASS`, and the expected record count.
5. Exercise Residential geography / period / frequency, City Comparison and other tabs; verify a few Excel record IDs against chart provenance and compare selected KPI values against the master worksheet. See `TESTING_CHECKLIST.md`.

## Every week: edit, validate, publish

1. Edit your **local working master Excel file** as usual; save and **close** it so `.xlsx` is fully written. Keep a backup.
2. Copy the latest workbook using the guarded updater (from the repository folder):
   - **macOS / Linux:** `python3 scripts/update_workbook.py "/full/path/to/your/master.xlsx"`
   - **Windows:** `py scripts\update_workbook.py "C:\\path\\to\\your\\master.xlsx"`
   - The script validates the three DB sheets, record identifiers, required data and numeric measurements. It leaves the deployed workbook untouched when validation fails. It prints record totals and a SHA-256 version. It also warns if the count falls unexpectedly.
3. Open **GitHub Desktop**, review the changed `data/master.xlsx`, write a summary such as `Weekly database update 2026-11-02`, click **Commit to main**, then **Push origin**.
4. In Vercel → **Deployments**, confirm the new production deployment succeeded. Git integration deploys pushes to the production branch automatically.
5. Reload your dashboard and visit `/api/status`. Confirm the workbook `version` has changed, the `records` count is plausible, `validation` is `PASS`, `stale` is `false`, and the dashboard figures reflect the update.

**Terminal one-step alternative:** `python3 scripts/update_workbook.py "/full/path/master.xlsx" --publish` validates, copies, commits and pushes. Use this only after Git is configured and when changes do **not** reduce row counts unexpectedly.

## What the validation does and doesn't do

- Checks XLSX ZIP integrity, three mandatory DB tabs, nonempty key dimensions, duplicate record IDs, valid numeric values and missing model methods (warnings).
- Fails the update if the new workbook cannot be parsed or structural errors occur.
- Does **not** compare publisher claims to original research PDFs, independently recalculate all consensus models, or guarantee the semantic accuracy of mixed-frequency metrics. A consistent but wrong numeric value will still pass.
- GitHub Actions runs the same data validator when the branch is pushed. **Note:** by default, a Vercel deployment may run independently of that GitHub Action. Use a protected branch / required checks workflow if you need to prevent publishing until CI passes.

## Rollback

GitHub Desktop → **History**, revert the problematic workbook commit and push; Vercel will redeploy the restored workbook. Alternatively use Vercel → Deployments to restore a previous successful deployment. Preserve your local master copy independently.

## Privacy, licensing and free-tier constraints

The `/api/data` endpoint exposes the consolidated records to anyone who can reach the public dashboard, **even if GitHub is private**. Do not publish confidential/licensed research without checking distribution rights. The Hobby plan is restricted to noncommercial personal use. Professional/business use requires reviewing an eligible hosting plan.

## Technical endpoints

- `/api/health`: function health and workbook hash
- `/api/status`: workbook version, row count, classification and validation status
- `/api/data`: all DB observations (a few MB, relatively heavy)
- `/api/validation`: machine-readable structural audit

The application reads the **bundled Excel file**; there is no persistent upload API on Vercel. To prevent accidental remote-source confusion, leave `EXCEL_DOWNLOAD_URL` unset.

## Local quick checks

```bash
python3 scripts/check_workbook.py
python3 tests/test_local.py
# then open http://127.0.0.1:8765
```

The app is not independently certified pixel-perfect against every supplied screenshot. Automated real-browser interaction testing and actual Vercel deployment are separate acceptance tests, described in `TESTING_CHECKLIST.md`.
# reintelligence
