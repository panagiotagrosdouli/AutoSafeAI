# AutoSafeAI

Research prototype for integrated traffic-rule formalization, data-driven intersection scenario transfer, driver modelling, LLM scenario generation and Monte Carlo safety assessment, with VRU trajectory prediction.

**Scientific integrity:** No invented observations, no precomputed fake metrics, no safety certification claims. Simulated counterfactual trajectories are labelled as simulations. Source datasets must be obtained under their own terms; raw data and run outputs must not be committed.

The first implementation targets Germany's inD dataset and StVO, with a separate DUT empirical-data adapter for methodological experiments (not German legal compliance). See the implementation and documentation as they are added.

Sources:
- inD: https://levelxdata.com/ind-dataset/ — Bock et al., IEEE IV 2020, DOI 10.1109/IV47402.2020.9304839. Access requires approval; redistribution prohibited.
- DUT: https://github.com/dongfang-steven-yang/vci-dataset-dut — Yang et al., IEEE IV 2019. Check dataset permissions before use; no redistribution assumed.
- German StVO: https://www.gesetze-im-internet.de/stvo_2013/
- ASAM OpenSCENARIO XML: https://www.asam.net/standards/detail/openscenario-xml/

Status: initial research implementation, not independently validated.
