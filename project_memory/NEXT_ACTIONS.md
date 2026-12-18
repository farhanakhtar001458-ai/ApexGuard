# NEXT_ACTIONS — ordered queue for the next session

1. **Configure Neon on Render:** copy the connection string for Neon project `roadguard-ai`, branch `main`, database `roadguard`, role `roadguard_owner`; add it in Render as secret `ROADGUARD_DATABASE_URL`. Do not commit or paste the secret into GitHub.
2. **Verify backend deployment:** confirm the latest Render Docker deploy is live; call `/api/health`; ensure `db_ok=true` and detector loaded; inspect Neon tables created by `Base.metadata.create_all`.
3. **Resolve persistent file storage:** Render free filesystem is ephemeral. Select a persistent disk or approved object-storage solution before uploading any important videos/evidence.
4. **Verify frontend integration:** confirm the Vercel staging URL can reach Render REST endpoints; verify upload, WebSocket live frames, and evidence URLs. Vercel staging deployment currently READY.
5. **Run tests:** `.venv/bin/pytest && .venv/bin/python scripts/check_memory_consistency.py`; fix failures without weakening assertions. Run frontend `npx tsc --noEmit && npm run build`.
6. **Docker verification:** confirm Docker image build includes and loads the baseline ONNX model; then run smoke tests.
7. **Browser click-through QA:** exercise all 11 pages against the hosted backend; record pass/fail per page.
8. **Roadmap items** only after deployment verification and QA: fine-tuned detector data prep and threshold validation study.

Rules: no status change without evidence; update memory at session end (`AGENTS.md` §5); never mark VERIFIED without the matching test passing. Keep `main` untouched until deployment branch review and user approval.
