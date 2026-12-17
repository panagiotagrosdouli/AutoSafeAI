# Neural VRU benchmark

This experiment trains compact LSTM and Transformer encoders to predict residual trajectories relative to constant velocity. Both receive the same 1-second pedestrian-local position history, sampled every fourth DUT frame, and predict 3 seconds. Data are from the pinned DUT repository; files are checked for unique finite observations and contiguous frames. The source manifest records SHA-256 and Git blob identifiers. All 28 pedestrian clips are assigned to disjoint train (21), validation (3) and test (4) sets. The four test clips were used in earlier risk work; they are held out from neural training, but not a fresh blind external validation set.

Three seeds, fixed model sizes and training budget, validation 3-second track-macro ADE for early stopping, common test windows. Report ADE/FDE at 1, 2, 3 seconds, both per-window and track-macro, plus site strata and across-seed sample standard deviations. Seed variation is not a population confidence interval. Local coordinate rotation preserves Euclidean errors. Source positions are filtered, so online causality is not proven. Neural predictions are deterministic, not uncertainty-calibrated. No thesis-model weights are available. No raw tracks or weights are uploaded; only aggregate evidence is retained.

Run after reviewing source dataset terms:

    python -m pip install numpy==2.2.6 pandas==2.2.3 requests==2.32.5
    python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
    python experiments/neural_vru.py

See GitHub Actions > Neural VRU benchmark for the execution and artifact. No scores are asserted until a completed report is retrieved.
