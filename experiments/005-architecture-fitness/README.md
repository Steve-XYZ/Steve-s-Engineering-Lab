# 005: Executable architecture boundaries

Question: can dependency rules reject syntactically valid changes that violate a small ports-and-adapters architecture?

The domain imports neither application nor infrastructure; application imports no infrastructure; internal cycles and unresolved imports are forbidden. A composition root may wire adapters. Compare node --check with dependency-cruiser on one clean graph and five faults, each with an expected rule. Fixtures are generated in temporary directories and deleted. A parser failure is not an architecture-rule detection.

    node experiments/005-architecture-fitness/run.mjs

Requires npm install. These rules cover static import graphs only. Dynamic imports and runtime dependencies need separate treatment.
