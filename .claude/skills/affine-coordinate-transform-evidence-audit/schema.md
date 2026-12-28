# Input and output contract

One bounded UTF-8 JSON object; at most 512 KiB, no duplicate keys, unexpected fields, floating JSON numbers, nonfinite numbers, scientific notation or invalid UTF-8. Standard Python 3.10+ on POSIX. Reader rejects nonregular input and final-component symbolic links, uses nofollow/nonblocking open, bounds the byte read, and verifies identity, mode, length, timestamps before/open/after/final stat. It detects observed file changes but is not an adversarial filesystem snapshot or guarantee; don't use files actively being written.

Required fields:
- `matrix`: exactly two rows, each two decimal strings, row-major.
- `translation`: exactly two decimal strings.
- `precision`: JSON integer 0–8; no boolean.
- `rounding`: `half_even`, `half_up`, or `truncate` (toward zero).
- `points`: array of 1–2,000 point objects. Each requires unique literal `id` (1–80 Unicode code points, no C0 controls or surrogate code points) and two decimal-string `source` values. Optional `claimed` is an array of exactly two fixed-precision decimal strings. Omission leaves both coordinate claims REVIEW. No nulls, partial arrays, duplicate IDs, inferred points or unordered matching.

Optional `determinant_claim`: one fixed-precision decimal string. Omission is REVIEW.

Input decimals use ASCII digits, optional minus (not plus), 1–9 whole digits (no leading zero except 0), optionally decimal point followed by 1–9 fractional digits. Negative zero is inadmissible. Claims use the same syntax but at most 20 whole digits, and exactly `precision` fractional digits; precision 0 has no decimal point. Negative zero is inadmissible, and rounding to zero normalizes sign. Trailing decimal zeros in input are allowed. Arithmetic uses exact rational values from decimal strings, no intermediate rounding.

Convention: given source vector (x,y), matrix [[a,b],[c,d]], translation (tx,ty), expected output is (a*x+b*y+tx, c*x+d*y+ty). Determinant is a*d-b*c, independent of translation. Classification is singular (exact zero), preserving (positive), reversing (negative). A rounded zero does not imply singularity. Half-even ties select the even magnitude integer at requested scale; half-up ties away from zero; truncate toward zero.

Output keys: status, point_count, precision, rounding, matrix, translation, determinant, singular, orientation, points, findings. Exact rational values are objects {numerator,denominator} reduced with positive denominator. Matrix/translation report exact values. Each point has id, source (exact pair), coordinates (two entries), status. Each coordinate and determinant entry has expected (rounded string), claimed (string or null when absent), present (bool), exact (fraction), status. Findings count coordinate and determinant claims individually; total 2*point_count+1. PASS/FAIL/REVIEW indicate evaluated equality and claim presence; FAIL takes precedence. A malformed document is INVALID and emits only generic error, with no path or raw input copy. No physical-coordinate interpretation is inferred.

Exit code 0 PASS, 1 FAIL, 2 REVIEW, 3 INVALID.
