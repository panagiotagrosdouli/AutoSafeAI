# Safety surrogate metrics and LLM scenario evidence

References: FHWA SSAM manual https://www.fhwa.dot.gov/publications/research/safety/08050/ and StVO §26 https://www.gesetze-im-internet.de/stvo_2013/__26.html.

The executed DUT analysis evaluates synchronized vehicle/pedestrian positions and relative velocities for a 5-second constant-velocity center-disc entry proxy at radii 1, 2 and 3 m. PET is a conflict-zone center-occupancy proxy around geometric path intersections (1 m radius); incomplete occupancies are excluded, overlaps are separately counted. No physical footprint or vehicle front/rear bumper geometry is inferred. DRAC is omitted because longitudinal following context is unverified. These are exploratory proxies, not implementations of FHWA SSAM or certified measures of safety.

    node experiments/dut_safety_proxies.mjs

The LLM-authored scenario is a structured research proposal generated during the ChatGPT authoring session using the retrieved DUT analysis and official German §26. It anchors to a real measured DUT frame and evaluates observed speed plus three empirical recording-wide speed quantiles. The scenario variants are simulated counterfactuals. It does NOT apply German law to Chinese roads, infer crossing markings or intent, or establish compliance. The local Ollama retrieval/generation pipeline has not been executed. The proposal is not an ASAM XML scenario.

    node experiments/dut_llm_crossing.mjs

## Dashboard

Run from the root of the cloned repository:

    python -m http.server 8000

Then open http://localhost:8000/dashboard/. No extra packages or external UI libraries are required. The dashboard reads six committed JSON reports and fails explicitly if unavailable. JavaScript syntax is included in CI; interactive browser testing remains pending. Review source dataset permissions before running scripts that retrieve data.
