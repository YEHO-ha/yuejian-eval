"""Quickstart self-check for the v7 pairwise adapter core logic. No torch/transformers needed.

Run: python tools/quickstart_check.py
Prints PASS lines and exits 0 if the pure helpers behave correctly and the package imports.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from local_backend import combine_pairwise_scores, pairwise_relation  # noqa: E402


def main():
    # score combination order [supports, refutes, insufficient]
    s = combine_pairwise_scores(0.2, 0.7, 0.3)
    assert abs(s[0] - 0.56) < 1e-9 and abs(s[1] - 0.24) < 1e-9 and abs(s[2] - 0.2) < 1e-9, s
    assert abs(sum(s) - 1.0) < 1e-9, s
    print("PASS combine_pairwise_scores order+mass")

    assert pair_relation_safe(1.0, 0.5, 0.5) == "insufficient"
    print("PASS pure-insufficient routing")

    assert pairwise_relation(0.1, 0.8, 0.2, 0.5) == "supports"
    assert pairwise_relation(0.1, 0.3, 0.7, 0.5) == "refutes"
    assert pairwise_relation(0.5, 0.9, 0.1, 0.5) == "insufficient"
    print("PASS stage1-threshold routing")

    print("ALL CHECKS PASSED - v7 pairwise core logic OK (models not required for this check)")
    return 0


def pair_relation_safe(p_ins, p_sup, p_ref):
    return pairwise_relation(p_ins, p_sup, p_ref, 0.5)


if __name__ == "__main__":
    raise SystemExit(main())
