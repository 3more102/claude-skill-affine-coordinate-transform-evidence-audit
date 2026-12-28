# Affine Coordinate Transform Evidence Audit

A Claude Code skill and deterministic Python helper for checking explicitly declared 2D affine transformations and supplied arithmetic claims. Exact rational output, fixed rounding, determinant orientation, singularity, and independent missing/contradicted evidence statuses. Synthetic educational and data-processing checks only; not a transform estimator or physical validation.

Project skill installation:

```sh
git clone https://github.com/3more102/claude-skill-affine-coordinate-transform-evidence-audit.git
cd claude-skill-affine-coordinate-transform-evidence-audit
```

Project discovery uses the nested .claude/skills directory. Inspect files first. For a personal install, avoid overwriting existing skill:

```sh
src=.claude/skills/affine-coordinate-transform-evidence-audit
dest="$HOME/.claude/skills/affine-coordinate-transform-evidence-audit"
test ! -e "$dest" && test ! -L "$dest" && mkdir -p "$(dirname "$dest")" && cp -R "$src" "$dest"
```

Run `/affine-coordinate-transform-evidence-audit` in Claude Code and specify the approved synthetic input. No broad tool permissions requested. For direct offline CLI and tests (POSIX Python 3.10+):

```sh
S=.claude/skills/affine-coordinate-transform-evidence-audit
python3 "$S/scripts/audit.py" "$S/examples/complete.json"
python3 -m unittest discover -s "$S/tests" -v
```

See the [schema](.claude/skills/affine-coordinate-transform-evidence-audit/schema.md) and three synthetic cases with output. PASS0 FAIL1 REVIEW2 INVALID3. No network, training, inference, file mutation, physical validation or live Claude invocation claimed.

Skill format guidance: [Claude Code skills](https://code.claude.com/docs/en/skills) and [Agent Skills specification](https://agentskills.io/specification).

## Verification

14 native test groups and 240 independent CLI scenarios replayed twice, with
exact Decimal references for 1,200 synthetic point pairs and determinants.
See `evidence/` for the native tests, independent oracle and summary.
The format validator was run; this is not a live Claude Code-session evaluation.
