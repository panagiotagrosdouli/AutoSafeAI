# AutoSafeAI

**Data-grounded research prototype for automated-driving safety.** Integrates five research directions: traffic-rule formalization, statistical scenario transfer, driver behaviour modelling, Monte Carlo assessment, and LLM scenario generation; includes a VRU trajectory prediction baseline.

## Evidence already produced

- [Observed DUT dataset statistics](reports/dut_observed_summary.json): 3,132 measured rows from four CSVs, with upstream commit and blob provenance.
- [Executed DUT experiment](reports/dut_executed_experiment.json): 84 approximately one-second VRU forecast windows, holdout driver acceleration estimation, and 2,000 conditional Monte Carlo runs. **These are simulated proximity events, not physical collision probabilities.**
- [Reproduction script](experiments/dut_real_experiment.mjs): Node.js 20+; downloads the pinned source files after the user checks dataset permissions. Run `node experiments/dut_real_experiment.mjs`.
- [Source-grounded German crosswalk rule proposal](rules/de_stvo_26.proposal.json): drafted by an LLM using retrieved official law; requires legal review.

## Module status

| Research direction | Implementation | Evidence status |
|---|---|---|
| Traffic rule formalization | Official-source TF-IDF retrieval, local Ollama inference, evidence check and narrow executable proxy | Grounded rule draft produced; local LLM pipeline not executed |
| Statistical scenario transfer | Cross-site empirical speed quantile mapping and road-reference projection | Exploratory transfer experiments executed; independent lane-level validation pending |
| Human driver modelling | Ridge acceleration model conditioned on speed and nearest VRU gap | Small DUT holdout experiment executed |
| Monte Carlo safety validation | Seeded empirical-residual planar simulation, explicit proximity metric | 2,000 runs executed in JavaScript experiment; Python implementation not verified |
| LLM scenario generation | LLM-authored measured-state scenario with empirical speed variants | Four counterfactual variants executed; local LLM and full map/rule validation pending |
| VRU trajectory prediction | Constant-velocity forecast against measured future position | DUT baseline executed; thesis model not available |

## Run the Python prototype

See [experiment instructions and limitations](docs/EXPERIMENTS.md).

    python -m pip install -r requirements.txt
    python -m pytest
    python -m autosafe.cli --dataset dut --data data/dut --download-dut --out runs/dut_observed.json

For inD, obtain access separately; no restricted raw data may be uploaded here. For LLM inference, install Ollama and a suitable local model, then use the CLI option documented above.

## Sources and data governance

- inD: https://levelxdata.com/ind-dataset/ — Bock et al., IEEE IV 2020, DOI 10.1109/IV47402.2020.9304839. Access requires approval; redistribution prohibited.
- DUT: https://github.com/dongfang-steven-yang/vci-dataset-dut — Yang et al., IEEE IV 2019. Check dataset permissions before use; raw source data are not republished here.
- German StVO: https://www.gesetze-im-internet.de/stvo_2013/
- ASAM OpenSCENARIO XML: https://www.asam.net/standards/detail/openscenario-xml/ — planned integration; not yet validated.

No invented observations, no precomputed fake metrics, no safety certification claims. Simulated counterfactuals are explicitly labelled. DUT is a Chinese campus dataset, not evidence for German law compliance or for transfer between distinct intersections. Current sample size is small. Actual German traffic data, road geometry, simulator integration, independent validation and full scenario generation remain necessary. Raw data and runs are ignored by Git.

## Cross-site transfer and OpenX update

- [Six-file DriveInsight cross-site experiment](reports/driveinsight_transfer.json): 42 trajectory instances, 855 waypoints from Zlín and Taitō. Empirical speed quantile mapping worsened the file-disjoint evaluation error in both directions. Shared within-site timestamp metadata prevents claiming independent recordings. [Reproduction script](experiments/driveinsight_transfer.mjs).
- [ASAM OpenSCENARIO 1.0 ingestion and schema validator](autosafe/openx.py), with [OpenX limitations and instructions](docs/OPENX.md). Actual schema execution and simulator integration are still pending.

## Road geometry and simulation integration

- [Executed OpenDRIVE reference-line transfer](reports/opendrive_transfer.json): 46 roads, 235 reference geometry segments, one selected 14-vertex transferred trajectory. Reference round-trip consistency is not physical validation. [Reproduction script](experiments/opendrive_transfer.mjs).
- [esmini runner](autosafe/esmini_runner.py) with explicit schema gate, executable hash, logs and CSV output checks. Real engine execution remains pending. [Geometry and simulator instructions](docs/GEOMETRY.md).

## Safety metrics and dashboard

- [Executed TTC/PET proxy analysis](reports/dut_safety_proxies.json): 33 vehicle–pedestrian pairs, 3,334 synchronized pair frames. [Method](docs/SAFETY.md).
- [LLM-authored scenario proposal](scenarios/dut_llm_crossing_001.json) and [executed four-variant report](reports/dut_llm_crossing_001.json). Not an autonomous LLM pipeline run or a compliance determination.
- [Interactive dashboard](dashboard/index.html): run `python -m http.server 8000` from repository root, then open http://localhost:8000/dashboard/. Reports are real experimental outputs; no mock metrics. Browser testing pending.

## Expanded VRU benchmark and integration repair

- [Nine-clip position-only VRU benchmark](reports/dut_vru_benchmark.json): 87 matched prediction windows from 72 track instances, four predictors, 1–3 s horizons, track-macro ADE/FDE. [Reproduction script](experiments/dut_vru_benchmark.mjs). No learned model or causal sensor validation claimed.
- First [integration run](https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50119468131) failed: engine step returned 1 without visible engine diagnostics, Playwright lacked Ubuntu 26.04 support, and official German law fetch timed out. Regular CI passed. Revised workflow pins Ubuntu 24.04, adds engine diagnostics, and permits explicitly labelled dated official-source excerpt fallback only on connection/timeout errors. Retry status must be checked in Actions; no success presumed.

## Probabilistic VRU prediction and verified integrations

- [Probabilistic benchmark](reports/dut_probabilistic.json): 45 train, 21 calibration, 21 test windows from disjoint clips. Learned empirical residual trajectories; nominal 90% tube achieved 80.95% whole-path test coverage. 15,000 conditional Monte Carlo draws over 15 real held-out vehicle–pedestrian states; no observed 2 m events. Brier score comparison is exploratory and class-imbalanced, not evidence of collision-risk calibration. [Reproduction](experiments/dut_probabilistic.mjs).
- [Integration run 50122185966](https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50122185966): engine smoke test and Chromium browser test passed; Ollama inference reached the validation gate but failed the rule schema. Subsequent revision uses constrained JSON output with evidence verification and raw response traces, and adds a real-source OpenSCENARIO schema/replay job. No claim that these new checks passed yet.

## Integration evidence and source compatibility

[Integration run 50124362246](https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50124362246) confirmed local Qwen 2.5 3B inference with the structured evidence gate, esmini smoke replay, Chromium and regular CI. The real DriveInsight source failed OpenSCENARIO 1.0 validation (exit 2). The revised workflow generates a separate headless compatibility derivative, explicitly removes only visual references and checks that motion/timing/road-reference subtrees are unchanged. Both original and derivative schema results are retained. The next run is not yet verified. No legal compliance or real collision claims.

## Additional held-out risk evaluation

[Executed risk report](reports/dut_external_risk.json): four additional clips, 104 eligible vehicle–pedestrian windows and 104,000 residual-bootstrap draws. Observed center-distance event counts at 2/3/4 m are 0/14/27. The probabilistic Brier score is descriptively lower than deterministic CV at all three radii; no statistical significance or collision-risk validation claimed. The dashboard now reads nine committed experiment reports. The source compatibility replay and latest dashboard checks are subject to Actions verification.

## Verified integration and neural VRU benchmark

[Integration run 50126261131](https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50126261131) completed successfully for all four jobs: local LLM, engine smoke, real-source compatibility replay and Chromium. Regular CI also passed. Replay uses a compatibility derivative of one real DriveInsight scenario; this does not establish closed-loop AV safety.

[Neural VRU benchmark](docs/NEURAL_VRU.md) adds LSTM and Transformer residual forecasts on the 28 DUT pedestrian clips, a fixed 21/3/4 clip split, three seeds per architecture and a common CV baseline. Results are not yet verified; see [Neural VRU benchmark workflow](.github/workflows/neural-vru.yml) and its aggregate artifact in Actions. No synthetic data or scores are substituted for missing output.

## Verified neural results and uncertainty integration

[Neural training run 50128174806](https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50128174806) passed: 4,480 train, 21 validation, 113 test windows, six trained models. [Verified aggregate log extract](reports/neural_vru_verified.json) contains the six printed horizon/model summaries. The full baseline and training report is in the original workflow artifact. The new [neural uncertainty/safety workflow](.github/workflows/neural-risk.yml) retrains with separate calibration clips, compares CV/LSTM/Transformer on identical observed proximity labels, and records coverage and conditional Monte Carlo results. Its execution is not yet verified. See [methods](docs/NEURAL_RISK.md).

## Neural risk results and feedback experiment

[Verified neural risk report](reports/neural_risk_verified.json) from [successful run 50132886731](https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50132886731): 3,918 training, 562 calibration, 113 test windows, 104 matched interactions, 312,000 numerical Monte Carlo draws. Coverage is 90.27% per window and 87.14% per track for all three models. Neural Brier improvements at 3/4 m are small, and no positive outcomes at 2 m. The dashboard reads 11 reports. The [new esmini feedback workflow](.github/workflows/neural-feedback.yml) tests external point dynamics using actual simulator states and receding-horizon prediction; it has not yet been verified. See [method and limitations](docs/FEEDBACK.md).

## Verified esmini feedback pilot and expanded paired test

[Successful pilot run 50134279812](https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50134279812) executed 16 real esmini API feedback runs across four measured initial states and four policies. [Verified results](reports/esmini_feedback_verified.json): identical CV/LSTM/Transformer braking decisions in the pilot; two proximity cases were already inside 3 m at the origin. No new entries in this tiny selected sample. Dashboard reads 12 reports. The updated workflow expands to all eligible states with initial vehicle speed >=0.5 m/s, reports new entries separately, evaluates sampled duration and mobility tradeoffs, and gives paired clip-level contrasts without claiming significance. Expanded run not yet verified. Repeated numerical risk training/draws are not counted as new independent experiments.

## Expanded feedback results, lane geometry and research manuscript

[Verified expanded feedback](reports/esmini_expanded_verified.json) from [successful run 50146428369](https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50146428369): 416 simulator runs across 104 states. Of 102 initially outside 3 m, coast has 8 new entries and each predictive controller has 3 (7 avoided, 2 introduced). Neural controllers do not outperform CV on new entries. [Lane audit](reports/opendrive_lane_audit.json) on actual maps: 3 matched single-road tracks, 58 driving-lane center vertices; source exemplar changes lane ID, so single-lane transfer is rejected. No map-conditioned DUT feedback claim. [Research manuscript draft](paper/manuscript.md) synthesizes methods, verified outcomes, negative findings and limitations. Dashboard now reads 14 reports; new browser checks pending.

## Location-disjoint generalization

[Executed empirical site-transfer benchmark](reports/dut_site_generalization.json): 87 windows from nine clips, train on one DUT site and test on the other. Three-second track-macro ADE worsens from 0.1857 to 0.1928 m (crosswalk to shared space) and 0.4134 to 0.4164 m (reverse). No target fitting, but previously examined clips. [Neural site workflow](.github/workflows/neural-site.yml) extends this design to all 28 clips with source-only validation/calibration, 12 training runs across both directions, and matched CV comparison. Neural results pending execution verification. Dashboard reads 15 reports.
