# Integration verification

The Research integration workflow runs three independent checks: an upstream esmini scenario (engine smoke test only, not a real-data safety test), actual local Ollama inference with official-law retrieval and strict evidence checks, and Chromium browser testing of committed dashboard values. It retains logs and artifacts even on failure. No green status is asserted before GitHub Actions returns it.

The model tag is recorded with its digest at runtime. The small model is chosen for CPU feasibility; rejection by the evidence/schema gate is a valid negative result. No missing output is replaced with generated text.

Run from Actions > Research integration > Run workflow if a new execution is needed. A successful engine smoke test does not establish that the DUT/DriveInsight experiments ran in esmini. A successful local LLM run does not establish regulation compliance.

External prerequisites still required: access to inD, permission and code/weights for the user's thesis model, independently annotated lane/crosswalk/intent context, and an independent validation dataset. Vercel deployment was denied by project-create permissions (HTTP 403). Local dashboard remains available.

## Run 50124362246

Local LLM, engine smoke and browser jobs passed; source replay failed schema validation. The evidence artifacts are linked on the run page. For the source replay we retain the source file untouched, remove only Vehicle@model3d (not in the 1.0 schema) and optional SceneGraphFile from a separate derivative, validate both, and preserve trajectory, timing, entity lifecycle and road reference XML. Other schema errors cause explicit failure. This does not certify the mapped path or imply the source data license allows redistribution. Only aggregate evidence is uploaded.
