"""Local HuggingFace relation backend.

Torch/transformers are imported lazily so `import local_backend` never requires ML libs.
The core label mapping is positional: model output index -> label_order[index].
This is intentional (project memory: g05 v4/v5 config.id2label is stale; true order is
positional [supports, refutes, insufficient]).

Input formatting is pluggable via `format_fn(sample) -> (premise, hypothesis)`. The default
premise = space-joined evidence texts, hypothesis = answer, which matches the G05 tristate
training template `tokenizer(premise=evidence, hypothesis=claim, max_length=256)`.
"""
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
