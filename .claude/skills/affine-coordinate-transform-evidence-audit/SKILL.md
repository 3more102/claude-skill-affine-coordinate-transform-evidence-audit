---
name: affine-coordinate-transform-evidence-audit
description: Audit explicitly declared rational 2D affine maps and translation against supplied coordinate-pair claims, including exact determinant, orientation and a fixed rounding policy. Use for synthetic map arithmetic evidence reconciliation, not inferred transforms or physical simulation.
---

# Affine coordinate transform evidence audit

Use this workflow when a user supplies a synthetic 2D affine transform and wants to verify coordinate and determinant claims.

1. Obtain a user-approved local JSON document with the declared 2-by-2 row-major matrix, translation vector, source points, reported outputs, determinant claim, decimal precision and rounding policy. Do not infer a transform, a missing point, a unit conversion, or a coordinate convention. Read [schema.md](schema.md) and [examples/complete.json](examples/complete.json).
2. Inspect and run the deterministic helper: `python3 "${CLAUDE_SKILL_DIR}/scripts/audit.py" "/path/to/input.json"`. Use an approved local synthetic file; no network or external data sharing. The input is not modified.
3. Report each exact rational coordinate and determinant, final rounded value, claimed value and discrepancy status in input order. Preserve signed orientation classification from the exact determinant even if rounded determinant displays zero. Singular maps are valid declared affine maps, not necessarily errors. Do not imply invertibility of a singular map.
4. Exit PASS 0: every requested claim present and matches. FAIL 1: at least one contradicted claim. REVIEW 2: incomplete claims without contradictions. INVALID 3: malformed, unreadable or observably changing input. FAIL prevails over REVIEW. Explain each mismatch; ask the user for missing claim evidence, never silently fill it as observed data.

Do not use this skill for geolocation, real-world tracking, weapon trajectories, calibration or performance certification, model training, estimating transforms, non-affine mapping, homogeneous/projective maps, or numerical tolerance fitting. The audit checks arithmetic only; a PASS is not physical accuracy or correctness of a coordinate model. Synthetic examples and offline tests are provided. 
