#!/usr/bin/env python3
"""Audit declared rational 2-D affine point claims and determinant locally."""
import argparse
import json
import os
import re
import stat
import sys
from collections import Counter
from fractions import Fraction

MAX_BYTES = 512 * 1024
MAX_POINTS = 2000
MODES = ("half_even", "half_up", "truncate")
EXIT = {"PASS": 0, "FAIL": 1, "REVIEW": 2, "INVALID": 3}
INPUT_PATTERN = re.compile(r"-?(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,9})?")


class Invalid(ValueError):
    pass


def signature(s):
    return s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def read_stable(path):
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_NONBLOCK"):
        raise Invalid("required POSIX flags unavailable")
    pre = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(pre.st_mode) or pre.st_size > MAX_BYTES:
        raise Invalid("bounded regular input required")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if signature(pre) != signature(before):
            raise Invalid("input changed before read")
        chunks, remain = [], MAX_BYTES + 1
        while remain:
            block = os.read(fd, min(65536, remain))
            if not block:
                break
            chunks.append(block)
            remain -= len(block)
        raw = b"".join(chunks)
        after = os.fstat(fd)
        final = os.stat(path, follow_symlinks=False)
        if len(raw) > MAX_BYTES or len(raw) != before.st_size or signature(before) != signature(after) or signature(after) != signature(final):
            raise Invalid("input changed during read")
        return raw.decode("utf-8", errors="strict")
    finally:
        os.close(fd)


def object_pairs(pairs):
    obj = {}
    for key, val in pairs:
        if key in obj:
            raise Invalid("duplicate JSON key")
        obj[key] = val
    return obj


def parse_integer(s):
    if len(s) > 10:
        raise Invalid("integer literal too long")
    return int(s)


def reject_numeric(_):
    raise Invalid("floating or nonfinite JSON number")


def exact_keys(obj, required, optional=()):
    if type(obj) is not dict or not set(required) <= obj.keys() or not obj.keys() <= set(required) | set(optional):
        raise Invalid("missing or unexpected object fields")


def identifier(s):
    return type(s) is str and 1 <= len(s) <= 80 and not any(ord(x) < 32 or 0xD800 <= ord(x) <= 0xDFFF for x in s)


def decimal_input(s):
    if type(s) is not str or INPUT_PATTERN.fullmatch(s) is None:
        raise Invalid("input decimal syntax or size invalid")
    val = Fraction(s)
    if val == 0 and s.startswith("-"):
        raise Invalid("negative zero is not canonical")
    return val


def claim_value(s, digits):
    pattern = r"-?(?:0|[1-9][0-9]{0,19})" + ("" if digits == 0 else r"\.[0-9]{" + str(digits) + "}")
    if type(s) is not str or re.fullmatch(pattern, s) is None:
        raise Invalid("claim must be fixed-precision decimal string")
    if s.startswith("-") and Fraction(s) == 0:
        raise Invalid("negative zero is not canonical")
    return s


def vec(obj, convert):
    if type(obj) is not list or len(obj) != 2:
        raise Invalid("2-component array required")
    return tuple(convert(x) for x in obj)


def parse(obj):
    exact_keys(obj, ("matrix", "translation", "precision", "rounding", "points"), ("determinant_claim",))
    digits, mode = obj["precision"], obj["rounding"]
    if type(digits) is not int or not 0 <= digits <= 8 or mode not in MODES:
        raise Invalid("invalid precision or rounding")
    matrix = vec(obj["matrix"], lambda row: vec(row, decimal_input))
    translation = vec(obj["translation"], decimal_input)
    points = obj["points"]
    if type(points) is not list or not 1 <= len(points) <= MAX_POINTS:
        raise Invalid("point array size invalid")
    seen, parsed = set(), []
    claim = lambda v: claim_value(v, digits)
    for row in points:
        exact_keys(row, ("id", "source"), ("claimed",))
        name = row["id"]
        if not identifier(name) or name in seen:
            raise Invalid("point id invalid or duplicate")
        seen.add(name)
        source = vec(row["source"], decimal_input)
        supplied = vec(row["claimed"], claim) if "claimed" in row else None
        parsed.append((name, source, supplied))
    det_claim = claim(obj["determinant_claim"]) if "determinant_claim" in obj else None
    return matrix, translation, digits, mode, parsed, det_claim


def rounded(value, digits, mode):
    sign = -1 if value < 0 else 1
    scale = 10 ** digits
    abs_value = abs(value)
    q, rem = divmod(abs_value.numerator * scale, abs_value.denominator)
    twice = rem * 2
    if mode != "truncate" and (twice > abs_value.denominator or (twice == abs_value.denominator and (mode == "half_up" or q % 2))):
        q += 1
    prefix = "-" if sign < 0 and q else ""
    if not digits:
        return prefix + str(q)
    return f"{prefix}{q // scale}.{q % scale:0{digits}d}"


def exact(v):
    return {"numerator": v.numerator, "denominator": v.denominator}


def compare(value, supplied, digits, mode):
    expected = rounded(value, digits, mode)
    return {"expected": expected, "claimed": supplied, "present": supplied is not None,
            "exact": exact(value), "status": "REVIEW" if supplied is None else "PASS" if supplied == expected else "FAIL"}


def audit(obj):
    M, t, digits, mode, points, det_claim = parse(obj)
    det = M[0][0]*M[1][1] - M[0][1]*M[1][0]
    determinant = compare(det, det_claim, digits, mode)
    findings = Counter({determinant["status"]: 1})
    rows = []
    for name, source, claimed in points:
        expected = tuple(M[i][0]*source[0] + M[i][1]*source[1] + t[i] for i in range(2))
        coords = [compare(value, None if claimed is None else claimed[i], digits, mode) for i, value in enumerate(expected)]
        findings.update(c["status"] for c in coords)
        status = "FAIL" if any(c["status"] == "FAIL" for c in coords) else "REVIEW" if claimed is None else "PASS"
        rows.append({"id": name, "source": [exact(x) for x in source], "coordinates": coords, "status": status})
    status = "FAIL" if findings["FAIL"] else "REVIEW" if findings["REVIEW"] else "PASS"
    return {"status": status, "point_count": len(points), "precision": digits, "rounding": mode,
            "matrix": [[exact(x) for x in row] for row in M], "translation": [exact(x) for x in t],
            "determinant": determinant, "singular": det == 0,
            "orientation": "singular" if det == 0 else "preserving" if det > 0 else "reversing",
            "points": rows, "findings": {key: findings[key] for key in ("PASS", "FAIL", "REVIEW")}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="approved synthetic local JSON regular file")
    args = parser.parse_args(argv)
    try:
        obj = json.loads(read_stable(args.input), object_pairs_hook=object_pairs,
                         parse_int=parse_integer, parse_float=reject_numeric, parse_constant=reject_numeric)
        report = audit(obj)
    except (ValueError, TypeError, UnicodeError, OSError, RecursionError):
        report = {"status": "INVALID", "error": "invalid, unreadable, or changed input"}
    print(json.dumps(report, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False))
    return EXIT[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
