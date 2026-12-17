# OpenX and cross-site evidence

## DriveInsight empirical transfer

Source: https://github.com/Drive1nsight/driveinsightD, pinned commit 84ae26819cd727d2a0c3a139a5ed09bd63f91c1e. The authors describe CCTV-derived trajectories, not raw GPS measurements. Review source permissions; this repo does not redistribute the underlying XOSC or road maps.

Run after reviewing source terms:

    node experiments/driveinsight_transfer.mjs

The experiment was executed in the authoring session on six actual files. It extracts per-track mean travel speed (path length divided by duration), not instantaneous velocities. It fits an empirical quantile mapping to two files per location and evaluates against a third. The observed adapted quantile MAE worsened in both directions. The files share timestamp metadata within each location; this is a file-disjoint exploratory check, NOT independent recording-level validation. File-size selection and mixed classes are confounders. No evidence of successful geometric or scenario-level transfer.

## ASAM OpenSCENARIO validation

The Python validator obtains the ASAM 1.0 XSD from a pinned esmini commit (refer to ASAM license terms). It reports the exact input and schema SHA-256, schema errors, and optionally trajectory proximity replay.

    python -m autosafe.openx data/example.xosc --schema data/OpenSCENARIOv1.0.xsd --fetch-schema --out runs/openx_validation.json

Only use --replay after checking that trajectory time references share a common clock; the replay is an interpolation of source trajectories, not a simulator or physical footprint test. Source XML may fail schema validation. Do not repair it silently. This authoring environment could not access the source via Python networking, so the validator has not been executed against the real files. Full OpenDRIVE lane geometry validation, esmini closed-loop simulation, and physical safety metrics remain open.

## Next experiment design

Use independently recorded time windows and distinct road locations, with class-aware distributions, matched turning movements, and lane-relative coordinates. Compare no-adaptation, quantile mapping, and geometry-aware transport. Report held-out distribution errors and map feasibility; retain negative outcomes.
