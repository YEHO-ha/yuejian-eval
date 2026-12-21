"""Local HuggingFace relation backend.

Torch/transformers are imported lazily so `import local_backend` never requires ML libs.
The core label mapping is positional: model output index -> label_order[index].
This is intentional (see project memory: g05 v4/v5 config.id2label is stale; true order is
positional [supports, refutes, insufficient]).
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

    The model has no localization/citation capability, so outputs carry evidence_ids=[] and
    spans=[]; `capabilities()['citation']=False` lets validate_output accept that legally.
    """

    def __init__(self, model_dir, label_order=LABEL_ORDER_DEFAULT, max_length=512, device=None):
        self.model_dir = model_dir
        self.label_order = tuple(label_order)
        self.max_length = max_length
        self.device = device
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

    def _text(self, sample):
        evidence = " ".join(e.get("text", "") for e in sample.get("evidence", []))
        return "问题：%s\n证据：%s\n回答：%s" % (sample["question"], evidence, sample["answer"])

    def _infer_logits(self, text):
        if self._model is None:
            self._load()
        encoded = self._tok(text, truncation=True, max_length=self.max_length, return_tensors="pt")
        encoded = {k: v.to(self.device) for k, v in encoded.items()}
        with self._torch.no_grad():
            return self._model(**encoded).logits[0].tolist()

    def predict(self, sample):
        logits = self._infer_logits(self._text(sample))
        relation = relation_from_logits(logits, self.label_order)
        return {"status": "completed", "relation": relation,
                "evidence_ids": [], "spans": [], "scores": softmax(logits)}
