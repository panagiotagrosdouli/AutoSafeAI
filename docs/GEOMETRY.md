# Geometry-aware transfer and simulator execution

The actual OpenDRIVE maps from DriveInsight contain 19 roads and 97 reference segments (Zlín) and 27 roads and 138 reference segments (Taitō). The executed experiment is reproduced with:

    node experiments/opendrive_transfer.mjs

See reports/opendrive_transfer.json for source blob hashes, matched examples and measured numerical consistency. Of the candidate trajectories, one in Zlín and two in Taitō satisfy our exploratory single-road, monotonic-progress and heading filters. The selected transfer uses observed target extent and median lateral offset; it is not an independent test and does not establish a lane-level fit. Generated positions are counterfactual, not measurements. No full junction traversal or multi-agent transfer is claimed.

## Actual simulator runner

Obtain esmini from https://github.com/esmini/esmini/releases/tag/v3.12.2 and review dataset permissions before downloading source scenario and corresponding OpenDRIVE map. Ensure all references in the scenario resolve locally. The runner does not silently rewrite maps or XML.

    python -m autosafe.esmini_runner --engine /path/to/esmini --scenario data/example.xosc --schema data/OpenSCENARIOv1.0.xsd --out runs/esmini_001

It validates XML, calls the real executable with documented headless options, records the return code, output hashes and log, and rejects stale output. The wrapper has not yet been executed against esmini in this session. A successful process and CSV alone are not evidence of physical correctness or safety. No restricted raw or replay data are committed.

Reference: https://esmini.github.io/command-reference.html
