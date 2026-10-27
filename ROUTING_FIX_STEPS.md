# Fix the Vercel 404 — GitHub + Vercel

The prior `vercel.json` explicitly set `outputDirectory: public`, which can cause problems with mixed Python Functions/static output. This patch removes that override and the unnecessary homepage rewrite.

## Update locally

1. Extract this ZIP and replace the existing project **contents** (not a new nested folder).
2. `python3 scripts/check_deploy_layout.py`
3. `git add -A && git commit -m "Fix Vercel mixed static Python routing" && git push origin main`
4. `npx vercel --prod --force` (or allow Git integration to deploy the push).
5. Confirm under Vercel Settings > Build and Deployment: Framework **Other**, Root Directory **./**, and **no Output Directory override**. Remove any previous `public` output-directory override in Project Settings; the included vercel.json has none.

## Test independently

```
curl -i https://india-real-estate.vercel.app/
curl -i https://india-real-estate.vercel.app/api/health
curl -i https://india-real-estate.vercel.app/api/status
```

Expected: homepage `200 text/html`, and API responses `200 application/json` (`records` should be `13259` on `/api/status`). A 500 on API means a runtime error; review Functions Runtime Logs. A 404 means functions were not routed/deployed; check Vercel project Root Directory, Functions view, and Output Directory override. This package has been locally tested but not deployed on your account.

The Vercel domain `reintelligence-five.vercel.app` may be a separate project. The local .vercel/project.json belongs to `india-real-estate`; diagnose the latter domain first.
