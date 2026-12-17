# AutoSafeAI: From data-grounded trajectory prediction to simulation-based proximity assessment in automated driving

**Research manuscript draft — not submitted or peer reviewed.** Author names and affiliations to be confirmed by repository owner. Version: 17 December 2026.

## Abstract

Scenario-based safety assessment requires traceable observations, prediction models, uncertainty representations and executable simulations. We present AutoSafeAI, an exploratory framework combining traffic-rule retrieval and structured extraction, statistical and geometric scenario transfer, pedestrian forecasting, empirical uncertainty estimation and simulator-in-the-loop evaluation. Using the public DUT vehicle–crowd interaction recordings, we train LSTM and Transformer residual forecasters and compare them with constant velocity (CV) on clip-disjoint splits. In a separate calibration experiment (3,918 training, 21 validation, 562 calibration and 113 test windows), three-seed LSTM ensembles achieve a track-macro three-second ADE of 0.3699 m versus 0.3725 m for CV; Transformer achieves 0.3700 m. The nominal 90% prediction tube covers 90.27% of windows and 87.14% of tracks. A numerical Monte Carlo experiment evaluates 312,000 conditional draws across 104 measured interaction states. In 416 subsequent esmini feedback runs, a simplified braking policy reduces new 3 m center-distance events from 8 to 3 among 102 initially outside-zone states, while introducing two events absent from the coast baseline. No reduction relative to CV is observed for the neural controllers. Separate DriveInsight map studies show unsuccessful marginal speed transfer and demonstrate the need for lane-aware eligibility gates. Results support engineering feasibility, not collision-risk calibration, legal compliance or safety certification.

**Keywords:** automated driving; pedestrian prediction; uncertainty quantification; scenario-based testing; OpenSCENARIO; OpenDRIVE; Monte Carlo.

## 1. Introduction

Forecast accuracy is not equivalent to safe control. A predictor with lower displacement error may fail to improve a decision policy when its errors occur away from decision boundaries. This work asks: (RQ1) can public trajectory observations, structured legal evidence and OpenX artifacts be integrated reproducibly? (RQ2) do residual neural forecasters improve displacement and proximity predictions over a simple kinematic baseline? (RQ3) do such improvements translate to fewer simulated proximity events under a common controller? (RQ4) what constraints emerge when transferring observations between mapped road networks?

The framework consists of separately verified modules, not a fully validated end-to-end autonomous vehicle. This distinction is essential to interpret the experiments.

## 2. Data and provenance

DUT [1,2] contains two Chinese campus traffic environments: a pedestrian crossing at an unsignalized intersection and a shared space. We use its published filtered positions and vehicle estimates, pinned to commit 80b8c746833664cd1e5244fccad79c7f2a7cbe31. Filtered trajectories may have upstream temporal smoothing; online sensor causality is not demonstrated. Dataset splits are by clip, not geographically independent sites. The neural benchmark uses 28 pedestrian clips (21/3/4 train/validation/test), with 4,480/21/113 windows. The neural uncertainty experiment moves two training clips to a separate calibration set (19/3/2/4 clips). Test clips were previously examined in exploratory analyses.

DriveInsight [3] provides reconstructed scenarios and road maps. Six convenience-selected XOSC files in Zlín and Taitō and their XODR maps are pinned to commit 84ae26819cd727d2a0c3a139a5ed09bd63f91c1e. Shared metadata means independence of recordings cannot be assumed. No raw tracks or generated XML containing observed trajectories are republished in this manuscript.

## 3. Methods

### 3.1 Traffic-rule retrieval and scenario authoring

A Qwen 2.5 3B model runs locally via Ollama with structured output and an evidence-substring gate for a narrow German StVO §26 rule [4]. A dated source excerpt is permitted only with an explicitly labelled network-error mode. Passing the gate verifies structure and evidence presence, not legal interpretation or compliance. The DUT scenarios are from China and are not assessed under German law. Four speed variants of a separately LLM-authored, data-anchored crossing proposal were evaluated under constant velocity. The independently tested LLM selects candidate indices; full autonomous compliant scenario synthesis is not established.

### 3.2 Statistical and geometric scenario transfer

Marginal speed quantile mapping is fitted to two files per site and evaluated on separate files. The geometry prototype projects vertices into longitudinal and lateral coordinates on sampled OpenDRIVE reference curves (step <=0.25 m), normalizes longitudinal progress and transfers lateral deviations around a target exemplar. A subsequent lane audit evaluates lane-offset and lane-width polynomial records; it rejects a single-lane transfer when either exemplar changes lane ID. Center membership does not establish full vehicle footprint containment or legal travel direction [5,6].

### 3.3 Forecasting and uncertainty

The deterministic baseline uses a one-second position history to estimate velocity. The residual LSTM (64 hidden units) and two-layer Transformer (48-dimensional embedding, four attention heads) use seven position samples in a pedestrian-local coordinate system and predict 18 future points over approximately three seconds. Each model is trained with AdamW, Smooth L1 loss, batch size 128, learning rate 0.001 and three seeds (42,43,44), with validation-based early stopping. ADE is mean Euclidean displacement over the predicted horizon; FDE is terminal displacement. Track-macro means give equal weight to eligible track instances.

For uncertainty, the mean of three seed forecasts is combined with full residual paths from calibration clips. For calibration track j, define score S_j as the maximum Euclidean prediction error over its eligible windows and times. The tube radius is the order statistic at rank ceil((n+1)*0.90). A conformal-style construction requires exchangeability for a formal guarantee [7], which is not established here. We report observed coverage per window and per track.

### 3.4 Proximity prediction and feedback

For each eligible test state, select the closest vehicle observed at the origin and exclude if its required future observations are absent. Forecast vehicle motion with constant velocity and sample 1,000 pedestrian residual paths per model. The observed binary label is minimum synchronized center distance <=r, for r in {2,3,4} m. Brier score is the mean squared difference between estimated event probability and the observed binary label. These are proximity surrogates, not collision labels.

The esmini v3.12.2 API [8] supports a separate feedback experiment: use measured pedestrian replay and external point vehicle dynamics; sample 128 paths at each approximately 6 Hz control step. If forecast 3 m proximity probability is >=0.20, brake at 3 m/s², otherwise maintain speed. The coast reference never brakes. Compare policies on all 104 eligible moving-vehicle states, keeping initial occupancy separate from new entries. The simulator returns states and checks command readback; it does not supply realistic tire or vehicle dynamics in this test. DUT road geometry is unavailable, so this experiment is mapless. A separate mapped DriveInsight replay was successfully executed after visual-only compatibility changes.

## 4. Results

### 4.1 Transfer and lane geometry

| Direction | Unadapted quantile MAE (m/s) | Adapted quantile MAE (m/s) |
|---|---:|---:|
| Zlín to Taitō | 8.750 | 13.733 |
| Taitō to Zlín | 8.750 | 9.565 |

Adaptation worsens the metric in both directions. The original reference-line transfer maps 14 points onto a 15.170 m path; numerical roundtrip consistency is not physical validation. In the subsequent lane audit, 3 of 43 encountered car trajectory instances pass the single-road geometry selection; all 58 matched vertices are within a driving-lane center interval, but the original Zlín exemplar occupies two lane IDs (-4,-5). Thus the original pair fails the single-lane mapping gate. No lane-fraction transfer is reported as successful. The two Taitō matches each remain in lane -2 on their respective roads. This is a geometric audit, not a map-aware neural controller.

### 4.2 Neural prediction and risk

The initial six successful neural trainings yield three-second track-macro ADE 0.3711 m (LSTM) and 0.3769 m (Transformer). In the separate calibration experiment the common CV comparison is:

| Model | 3 s track-macro ADE (m) | 3 s track-macro FDE (m) | Brier at 2 m | Brier at 3 m | Brier at 4 m |
|---|---:|---:|---:|---:|---:|
| CV | 0.3725 | 0.7837 | 0.03750 | 0.14373 | 0.11439 |
| LSTM | 0.3699 | 0.7807 | 0.03790 | 0.14272 | 0.11348 |
| Transformer | 0.3700 | 0.7836 | 0.03787 | 0.14112 | 0.11128 |

The 104 matched observations contain 0,14,27 positive labels at radii 2,3,4 m respectively. Each model's 90% tube covers 90.27% of windows and 87.14% of tracks. Small differences are descriptive, not statistically established superiority.

### 4.3 Feedback control

| Policy | New entries / 102 initially outside | All events / 104 | Mean minimum center distance (m) | Mean final speed (m/s) |
|---|---:|---:|---:|---:|
| Coast | 8 | 10 | 7.7197 | 3.4676 |
| CV | 3 | 5 | 8.3346 | 2.9010 |
| LSTM | 3 | 5 | 8.3330 | 2.9010 |
| Transformer | 3 | 5 | 8.3307 | 2.9010 |

Each predictive controller avoids seven new entries and introduces two relative to coast. The net decrease is five events (62.5% relative, 4.90 percentage points). Neural controllers do not avoid additional events relative to CV, and show slightly lower mean minimum separation. Mean travel distance decreases by about 1.07 m versus coast over three seconds. The results are paired within scenarios, with four reused clips from two sites; a population significance test is not justified. These outcomes are simulated counterfactual center proximity events, not observed crashes. The observed 3 m labels in the numerical prediction experiment differ from the counterfactual coast events, because the vehicle motion assumptions differ.

### 4.4 Location-disjoint exploratory benchmark

Nine previously examined clips (87 eligible windows) were partitioned by site, fitting a mean heading-local CV residual only on the opposite site. At three seconds, crosswalk-to-shared-space macro ADE increases from 0.1857 to 0.1928 m; shared-space-to-crosswalk increases from 0.4134 to 0.4164 m. Neither direction improves on CV at this horizon. This location-disjoint fit/test is more stringent than a clip split but is not independent external validation, and no significance is claimed. The neural counterpart with source-only validation and calibration is specified separately and has no verified results at the time of this revision.

## 5. Discussion and limitations

The empirical evidence supports a feasible multi-module research prototype, not a safety-certified product. Marginal scenario transfer can fail even with data-grounded input, a reference line does not ensure lane compliance, and small forecasting improvements need not improve control. The feedback policy introduces new proximity events in some cases, which prevents a categorical claim of safety improvement. No collision footprint, reactive pedestrians, full vehicle dynamics, sensor noise, law applicability annotations, independent site validation or production AV controller is present. The driver behavior model is an initial small-sample baseline, not a validated human behavior model. Dataset access and code/weights of the repository owner's thesis model remain missing. Additional mapped VRU recordings, predeclared external validation, and controller intervention analysis are necessary. The current lane gate does not solve map-conditioned feedback control.

## 6. Reproducibility

Repository: https://github.com/panagiotagrosdouli/AutoSafeAI

- Verified neural training: https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50128174806
- Verified neural uncertainty: https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50132886731
- Verified mapped replay/LLM/browser: https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50146428381
- Verified feedback evaluation: https://github.com/panagiotagrosdouli/AutoSafeAI/actions/runs/50146428369
- Aggregate source manifests, methods and reproduction code: repository reports/, experiments/ and docs/.
- Confirmed unique numerical Monte Carlo draws counted across the four reported numerical experiments: 433,000. Repeated workflow runs and feedback-control sampling are not added to this figure.

Review source dataset permissions before downloading, redistributing or publishing. The manuscript is a draft; authorship, citations, terms, independent verification and journal selection must be reviewed before submission.

## References

[1] Yang, D., Li, L., Redmill, K. A., and Özgüner, Ü. (2019). Top-view Trajectories: A Pedestrian Dataset of Vehicle-Crowd Interaction from Controlled Experiments and Crowded Campus. https://arxiv.org/abs/1902.00487

[2] Vehicle-Crowd Interaction (VCI) – DUT Dataset. https://github.com/dongfang-steven-yang/vci-dataset-dut

[3] DriveInsightD source repository. https://github.com/Drive1nsight/driveinsightD

[4] German Road Traffic Regulations (StVO), §26. https://www.gesetze-im-internet.de/stvo_2013/__26.html

[5] ASAM OpenDRIVE. https://www.asam.net/standards/detail/opendrive/

[6] ASAM OpenSCENARIO XML. https://www.asam.net/standards/detail/openscenario-xml/

[7] Angelopoulos, A. N., and Bates, S. (2021). A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification. https://arxiv.org/abs/2107.07511

[8] esmini, v3.12.2. https://github.com/esmini/esmini/releases/tag/v3.12.2
