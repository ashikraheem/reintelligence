# Single-function Vercel routing fix

The deployed Functions panel exposed only `/api/index`. This release intentionally uses **one** Python Vercel function. The frontend calls it directly with `?endpoint=...`, and `vercel.json` also maps the familiar paths to it.

## Install

1. Copy this folder’s files into your existing project root (not a nested subfolder). Remove the obsolete `api/data.py`, `api/status.py`, `api/health.py`, and `api/validation.py` if still present.
2. Run `python3 scripts/test_single_api.py`.
3. Run `git add -A && git commit -m "Use single Vercel Python API route" && git push origin main`.
4. Deploy using `npx vercel --prod --force`.
5. Test **direct** paths first: `/api/index?endpoint=health`, `/api/index?endpoint=status`, `/api/index?endpoint=data`, `/api/index?endpoint=validation`. These should work as long as Vercel serves `/api/index`. Then test the alias `/api/status`.
6. If direct `/api/index?endpoint=health` gives 404: inspect Deployment > Functions and whether deployment protection is enabled. If it gives 500: inspect runtime logs. If direct works but alias fails: rewrite routing configuration is the issue; the dashboard still uses direct URLs.

If Vercel CLI says it generated a deployment protection bypass token, requests may be protected. Test in the browser and with `npx vercel curl 'https://india-real-estate.vercel.app/api/index?endpoint=status'` (quote the URL). **Never share the bypass token.**

The workbook is versioned in Git. Weekly changes require replacing `data/master.xlsx`, committing, and deploying.
