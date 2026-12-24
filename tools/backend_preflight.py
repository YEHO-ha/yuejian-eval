"""Local ML backend preflight: fail loud instead of silently scoring nothing (I06 gap B).

Root cause seen in deployment: the shipped wheel pulled a `transformers` that requires torch>=2.6 while
the server had torch 2.4; transformers then *silently disabled* PyTorch, the model never loaded, and the
run reported coverage 0.0 / match false while still writing a report - easily mistaken for "it ran".

`assert_backend_available()` is meant to be called before a real-backend run: if torch is missing or
disabled by transformers, or the model classes are unavailable, it raises RuntimeError with the reason.
"""
import os


def check(torch_available=None):
    """Return a list of human-readable problems (empty == backend looks usable).

    `torch_available` is injectable for testing (True/False); when None, it is probed for real,
    including transformers' own is_torch_available() which is False when torch is too old.
    """
    problems = []
    ok = torch_available
    if ok is None:
        try:
            import torch  # noqa: F401
            ok = True
        except Exception:
            ok = False
        if ok:
            try:
                from transformers.utils import is_torch_available
                ok = bool(is_torch_available())
            except Exception:
                pass
    if not ok:
        problems.append(
            "PyTorch unavailable or disabled by transformers "
            "(a transformers that needs a newer torch disables torch silently)")
    try:
        from transformers import AutoModelForSequenceClassification  # noqa: F401
    except Exception as error:
        problems.append("transformers model classes unavailable: %r" % (error,))
    return problems


def assert_backend_available():
    problems = check()
    if problems:
        raise RuntimeError(
            "local ML backend not available: " + "; ".join(problems) +
            " -- refusing to run (this would silently score nothing, coverage 0)")
    return True
