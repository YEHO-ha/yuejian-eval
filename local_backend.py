"""Local HuggingFace relation backend.

Torch/transformers are imported lazily so `import local_backend` never requires ML libs.
The core label mapping is positional: model output index -> label_order[index].
This is intentional (project memory: g05 v4/v5 config.id2label is stale; true order is
positional [supports, refutes, insufficient]).

Input formatting is pluggable via `format_fn(sample) -> (premise, hypothesis)`. The default
premise = space-joined evidence texts, hypothesis = answer, which matches the G05 tristate
training template `tokenizer(premise=evidence, hypothesis=claim, max_length=256)`.
"""

__version__ = "0.6.0rc1"

LABEL_ORDER_DEFAULT = ("supports", "refutes", "insufficient")


def relation_from_logits(logits, label_order=LABEL_ORDER_DEFAULT):
    """Return the label at the argmax position (positional, NOT config.id2label name)."""
    if not logits:
        raise ValueError("empty logits")
    if len(logits) != len(label_order):
        raise ValueError("logits length %d != label_order %d" % (len(logits), len(label_order)))
    index = max(range(len(logits)), key=lambda i: logits[i])
    return label_order[index]


def softmax(logits):
    import math
    top = max(logits)
    exps = [math.exp(x - top) for x in logits]
    total = sum(exps)
    return [e / total for e in exps]


class LocalRelationAdapter:
    """Wrap a HuggingFace sequence-classification model that outputs three relation classes.

    No localization/citation capability -> evidence_ids=[] and spans=[]; `capabilities()`
    reports citation=False so validate_output accepts it legally.
    """

    def __init__(self, model_dir, label_order=LABEL_ORDER_DEFAULT, max_length=512,
                 device=None, format_fn=None):
        self.model_dir = model_dir
        self.label_order = tuple(label_order)
        self.max_length = max_length
        self.device = device
        self.format_fn = format_fn
        self._model = None
        self._tok = None
        self._torch = None

    def capabilities(self):
        return {"relation": True, "localization": False, "citation": False,
                "continuous_scores": True, "source": "local"}

    def _load(self):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self._tok = AutoTokenizer.from_pretrained(self.model_dir)
        self._model = AutoModelForSequenceClassification.from_pretrained(self.model_dir)
        self._model.eval()
        self._torch = torch
        self.device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")
        self._model.to(self.device)

    @staticmethod
    def _default_format(sample):
        premise = " ".join(e.get("text", "") for e in sample.get("evidence", []))
        return premise, sample["answer"]

    def _infer_logits(self, sample):
        if self._model is None:
            self._load()
        premise, hypothesis = (self.format_fn or self._default_format)(sample)
        encoded = self._tok(premise, hypothesis, truncation=True, max_length=self.max_length,
                            return_tensors="pt")
        encoded = {k: v.to(self.device) for k, v in encoded.items()}
        with self._torch.no_grad():
            return self._model(**encoded).logits[0].tolist()

    def predict(self, sample):
        logits = self._infer_logits(sample)
        relation = relation_from_logits(logits, self.label_order)
        return {"status": "completed", "relation": relation,
                "evidence_ids": [], "spans": [], "scores": softmax(logits)}


def combine_pairwise_scores(p_insufficient, p_sup_given_evid, p_ref_given_evid):
    """Combine a Stage-1 insufficient probability with Stage-2 sup/ref distribution
    (given has-evidence) into a 3-class score vector in order [supports, refutes, insufficient].
    p_sup_given_evid + p_ref_given_evid should sum to ~1."""
    p_sup = (1.0 - p_insufficient) * p_sup_given_evid
    p_ref = (1.0 - p_insufficient) * p_ref_given_evid
    return [p_sup, p_ref, p_insufficient]


def soft_band(scores, hi=0.70, lo=0.30, weak_refutes=False):
    """Optional 4-band soft annotation over combined 3-class scores [sup, ref, insuff].
    Evidence-strength ladder shows support/refute strength weakens continuously, so expose a
    'partially_supported' (and optional 'partially_refutes') band instead of a hard cut.
    Returns: supports / refutes / insufficient / partially_supported [/ partially_refutes] / abstain.
    NOTE: auxiliary experimental annotation - does NOT change gold 3-class metrics."""
    p_sup, p_ref, p_ins = scores[0], scores[1], scores[2]
    if p_ins >= hi:
        return "insufficient"
    if p_sup >= hi:
        return "supports"
    if p_ref >= hi:
        return "refutes"
    if p_sup >= lo and p_sup >= p_ref and p_sup >= p_ins:
        return "partially_supported"
    if weak_refutes and p_ref >= lo and p_ref >= p_sup and p_ref >= p_ins:
        return "partially_refutes"
    return "abstain"


def pairwise_relation(p_insufficient, p_sup_given_evid, p_ref_given_evid, threshold=0.5):
    """Stage-1 threshold route: >= threshold -> insufficient, else Stage-2 sup-vs-ref argmax."""
    if p_insufficient >= threshold:
        return "insufficient"
    return "supports" if p_sup_given_evid >= p_ref_given_evid else "refutes"


class PairwiseTwoStageAdapter:
    """Two-stage adapter (YuJian v7 candidate): Stage-1 insufficient-vs-has-evidence binary,
    Stage-2 supports-vs-refutes binary. Reduces sup->ref confusion vs single 3-class.
    Positional assumption: stage1 probs[1]=P(insufficient); stage2 probs[0]=P(supports), probs[1]=P(refutes).
    No localization/citation capability -> citation=False. Lazy import of torch/transformers."""

    def __init__(self, stage1_dir, stage2_dir, threshold=0.5, max_length=256, device=None, format_fn=None):
        self.stage1_dir = stage1_dir
        self.stage2_dir = stage2_dir
        self.threshold = threshold
        self.max_length = max_length
        self.device = device
        self.format_fn = format_fn
        self._m1 = self._m2 = self._tok = self._torch = None

    def capabilities(self):
        return {"relation": True, "localization": False, "citation": False,
                "continuous_scores": True, "source": "local-pairwise", "two_stage": True}

    def _load(self):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self._tok = AutoTokenizer.from_pretrained(self.stage1_dir)
        self._m1 = AutoModelForSequenceClassification.from_pretrained(self.stage1_dir).eval()
        self._m2 = AutoModelForSequenceClassification.from_pretrained(self.stage2_dir).eval()
        self._torch = torch
        self.device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")
        self._m1.to(self.device); self._m2.to(self.device)

    @staticmethod
    def _default_format(sample):
        premise = " ".join(e.get("text", "") for e in sample.get("evidence", []))
        return premise, sample["answer"]

    def _probs(self, model, premise, hypothesis):
        enc = self._tok(premise, hypothesis, truncation=True, max_length=self.max_length,
                        return_tensors="pt")
        enc = {k: v.to(self.device) for k, v in enc.items()}
        with self._torch.no_grad():
            return softmax(model(**enc).logits[0].tolist())

    def predict(self, sample):
        if self._m1 is None:
            self._load()
        premise, hypothesis = (self.format_fn or self._default_format)(sample)
        p1 = self._probs(self._m1, premise, hypothesis)   # [has_evidence, insufficient]
        p2 = self._probs(self._m2, premise, hypothesis)   # [supports, refutes]
        p_ins = p1[1]
        relation = pairwise_relation(p_ins, p2[0], p2[1], self.threshold)
        scores = combine_pairwise_scores(p_ins, p2[0], p2[1])
        return {"status": "completed", "relation": relation,
                "evidence_ids": [], "spans": [], "scores": scores}
