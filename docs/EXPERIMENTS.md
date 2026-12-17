# Reproducible experiments and limitations

## Install
Python 3.11+ recommended.

    python -m venv .venv
    # activate the environment using your operating system's instructions
    python -m pip install -r requirements.txt
    python -m pytest

## Real DUT data (method development, China; no German rule interpretation)
Review dataset terms before downloading. The adapter pins the source Git commit and records file SHA-256 values.
    
    python -m autosafe.cli --dataset dut --data data/dut --download-dut --out runs/dut_observed.json
    python -m autosafe.cli --dataset dut --data data/dut --holdout intersection_02 --runs 1000 --out runs/dut_mc.json

The checked-in reports/dut_observed_summary.json was actually computed directly from the four source CSVs using the GitHub connector, not from a mock generator. Its row counts and speed summaries use a separate descriptive calculation. Two clips at the same crosswalk site are not two distinct intersections. DUT does not establish German legal compliance.

## German inD data (main target)
Request permission at https://levelxdata.com/ind-dataset/ and extract the original tracks, tracksMeta and recordingMeta files into data/ind. Do not upload the restricted data, maps or derived identifiable trajectories to GitHub. Inspect recording IDs and site identifiers from the original metadata.

    python -m autosafe.cli --dataset ind --data data/ind --out runs/ind_observed.json

For transfer, add --source-site, --target-site and --transfer-speed with measured values from distinct locations. For simulation, add --holdout with a recording identifier not used for calibration. For actual LLM/RAG, install Ollama and a suitable local model, then add --llm-model with its installed model name. The program fails explicitly when inputs or the model are unavailable.

## Scope of current implementation
1. Rule formalization: TF-IDF retrieval of official traffic law, real local LLM call with evidence verification, narrow executable crossing proxy. Human legal review mandatory.
2. Scenario transfer: empirical speed quantile mapping between distinct sites. Full multi-agent geometry, lane matching and held-out site validation remain open.
3. Driver modelling: ridge regression on measured speed, closest-VRU separation and longitudinal acceleration. It is an exploratory association model, not an identified causal driver model.
4. Monte Carlo: repeated planar simulations using measured starting states and empirical acceleration residuals; comparison to a deliberately assumed braking baseline. Center-distance events are NOT collisions. Wilson intervals only quantify Monte Carlo sampling variation conditional on the fitted model and selected recordings; not population uncertainty.
5. LLM scenario generation: selects a measured candidate and records required map checks. Full novel scenario synthesis, validated regulation compliance and ASAM OpenSCENARIO/OpenDRIVE simulation integration are not implemented yet.
6. VRU prediction: constant-velocity endpoint-error baseline against actual future observations. A thesis model can replace this baseline after permission and interface verification.

No end-to-end execution of the Python package, simulator, local LLM or German dataset has been verified in the authoring session. Unit tests are included, not reported as passed. No safety claims. Next: map-based transfer, physically validated footprints, TTC/PET, independent controller, ASAM XML schema validation, simulation in SUMO/esmini/CARLA, ablations and recording/site-level uncertainty.
