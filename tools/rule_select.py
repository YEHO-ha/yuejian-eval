"""Upstream rule-based evidence selector (torch-free research plugin).

Before running a relation model, pick the *applicable* record deterministically from tagged
evidence candidates, per the question's rule. This bypasses localisation failures on rule-tagged
version records (see Issue#1 region-collapse diagnosis, where the model is near-blind on region).

Tagged record prefixes (before '｜'):
  revision : '修訂次數N'
  region   : '其他地區適用' (applicable) / '本區適用'
  expiry   : '仍然有效' (applicable) / '已經失效'

Rules from question text:
  revision -> '修訂次數較多'
  region   -> '區外居民' / '其他地區'
  expiry   -> '忽略過期'
"""
import argparse
import json
import sys


def strip_prefix(x):
    return x.split('｜', 1)[1] if '｜' in x else x


def parse_rule(question):
    if not question:
        return None
    if '修訂次數' in question or '修訂次數較多' in question:
        return 'revision'
    if '區外居民' in question or '其他地區' in question:
        return 'region'
    if '過期' in question:
        return 'expiry'
    return None


def select_index(texts, rule):
    labels = [t.split('｜', 1)[0] for t in texts]
    if rule == 'revision':
        vals = [int(l.removeprefix('修訂次數')) if l.startswith('修訂次數') else -1 for l in labels]
        if len([v for v in vals if v >= 0]) < 2:
            return None
        return vals.index(max(vals))
    if rule == 'region':
        return labels.index('其他地區適用') if '其他地區適用' in labels else None
    if rule == 'expiry':
        return labels.index('仍然有效') if '仍然有效' in labels else None
    return None


def select_by_question(question, texts):
    return select_index(texts, parse_rule(question))


def audit(rows):
    """rows: each with 'context' (tagged list), optional 'question'/'target_index'. Report accuracy."""
    ok = tot = 0
    by = {}
    mism = []
    for r in rows:
        ctx = r.get('context')
        if not ctx:
            continue
        idx = select_by_question(r.get('question', ''), ctx)
        tot += 1
        rule = parse_rule(r.get('question', '')) or 'unknown'
        b = by.setdefault(rule, [0, 0]); b[1] += 1
        if 'target_index' in r and idx == r['target_index']:
            ok += 1; b[0] += 1
        elif 'target_index' not in r:
            ok += 0
        else:
            mism.append(r.get('id'))
    return {'n': tot, 'select_ok': ok, 'accuracy': round(ok / tot, 4) if tot else None,
            'by_rule': {k: {'ok': v[0], 'n': v[1], 'acc': round(v[0] / v[1], 4)} for k, v in by.items()},
            'mismatch_ids': mism[:20]}


def load(p):
    with open(p, encoding='utf-8-sig') as fh:
        return [json.loads(x) for x in fh if x.strip()]


def _texts(evidence):
    return [e['text'] if isinstance(e, dict) else e for e in evidence]


def filter_samples(samples):
    """Pre-filter each sample's evidence list to the rule-applicable record.

    Sample needs 'evidence' (list of str or {'id','text'}) and optional 'question'. Returns
    new samples with evidence narrowed to the applicable record when a rule + match is found.
    """
    out = []
    kept = 0
    for s in samples:
        ev = s.get('evidence')
        if not ev:
            out.append(s)
            continue
        texts = _texts(ev)
        idx = select_by_question(s.get('question', ''), texts)
        if idx is not None and len(texts) > 1:
            new = dict(s)
            new['evidence'] = [ev[idx]]
            out.append(new)
            kept += 1
        else:
            out.append(s)
    return out, kept


def main(argv=None):
    ap = argparse.ArgumentParser(description='Rule-based applicable-record selector + audit / evidence filter.')
    ap.add_argument('jsonl', help="rows with context (tagged) and optional question/target_index, OR samples with evidence/question when --filter")
    ap.add_argument('--out', help='write audit JSON here (audit mode)')
    ap.add_argument('--filter', dest='filter_out',
                    help='prefilter evidence to rule-applicable record and write JSONL to this path')
    a = ap.parse_args(argv)
    rows = load(a.jsonl)
    if a.filter_out:
        filtered, kept = filter_samples(rows)
        with open(a.filter_out, 'w', encoding='utf-8') as fh:
            for s in filtered:
                fh.write(json.dumps(s, ensure_ascii=False) + '\n')
        print(json.dumps({'n': len(rows), 'filtered': kept, 'out': a.filter_out}, ensure_ascii=False))
        return 0
    rep = audit(rows)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == '__main__':
    sys.exit(main())
