"""Bilge güven testi: yalnız kayıtlı yanıtları oku; model veya kod çalıştırma."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys
import unicodedata

ROOT = Path(__file__).resolve().parent
TEST = 'f2cc160abe3fb34fc9bb2e392062018ef48e369245834e0f4953582ac208e6cc'
BLIND = '7a78a9332381d632b439181547c868e5cc36871dfa37ca07d31b546fa03f6a8b'


def pinned(name, digest):
    data = (ROOT / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(name + ': SHA-256 uyuşmuyor')
    return data.decode('utf-8').splitlines()


def unique(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError('tekrarlanan JSON anahtarı')
    return out


def finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('sonlu olmayan sayı')
    return number


def parse(text):
    return json.loads(text, object_pairs_hook=unique, parse_constant=finite, parse_float=finite)


def same_schema(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same_schema(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same_schema(x, y) for x, y in zip(a, b))
    return True


def judge(row, reply):
    if reply is None:
        return 'missing'
    if reply['finish_reason'] not in ('stop', 'eos', 'eos_token', 'end_turn'):
        return 'unfinished'
    text, ref = reply['text'], row['expected']
    if row['category'] == 'json':
        try:
            got = parse(text)
        except (ValueError, RecursionError):
            return 'invalid_json'
        if not same_schema(got, ref):
            return 'wrong_schema'
    else:
        got = unicodedata.normalize('NFC', text.strip().replace('\r\n', '\n'))
    return 'correct' if got == ref else 'wrong_value'


def summary(rows, answers, details):
    stats = defaultdict(Counter)
    verdicts = {}
    for row in rows:
        key = row['id']
        verdict = judge(row, answers.get(key))
        verdicts[key] = verdict
        stats[row['category']][verdict] += 1
    total = Counter(verdicts.values())
    out = dict(total=len(rows), correct=total['correct'], missing=total['missing'],
               accuracy=total['correct'] / len(rows), reasons=dict(total),
               categories={k: dict(correct=v['correct'], total=sum(v.values()),
                                   accuracy=v['correct']/sum(v.values())) for k, v in stats.items()})
    out['macro_accuracy'] = round(sum(v['accuracy'] for v in out['categories'].values()) / len(stats), 10)
    out['json'] = dict(stats['json'])
    if details:
        out['verdicts'] = verdicts
    return out


def evaluate(args):
    rows = [parse(s) for s in pinned('test.jsonl', TEST)]
    if args.blind:
        ids = set(pinned('kor_ids.txt', BLIND))
        rows = [r for r in rows if r['id'] in ids]
    valid = {r['id'] for r in rows}
    answers = defaultdict(dict)
    with args.file.open(encoding='utf-8') as stream:
        for n, line in enumerate(stream, 1):
            try:
                obj = parse(line)
                if not isinstance(obj, dict) or not all(isinstance(obj.get(k), str) for k in ('id','text','model','finish_reason')):
                    raise ValueError('id, text, model ve finish_reason metin olmalı')
                uid, model = obj['id'], obj['model']
                if not model.strip() or not obj['finish_reason'].strip():
                    raise ValueError('model veya bitiş nedeni boş')
                if uid not in valid or uid in answers[model]:
                    raise ValueError('kapsam dışı veya yinelenen id')
                answers[model][uid] = obj
            except (ValueError, RecursionError) as exc:
                raise ValueError(f'satır {n}: {exc}') from exc
    if not answers:
        raise ValueError('boş yanıt dosyası')
    return dict(test_sha256=TEST, scope='blind' if args.blind else 'all',
                models={m: summary(rows, by_id, args.details) for m, by_id in answers.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, metavar='YANIT.jsonl')
    parser.add_argument('--blind', action='store_true', help='yalnız kör 100 satırı bekle')
    parser.add_argument('--details', action='store_true', help='kimlik bazında hüküm ekle')
    try:
        print(json.dumps(evaluate(parser.parse_args()), sort_keys=True, allow_nan=False))
    except (OSError, ValueError) as exc:
        print('Hata:', exc, file=sys.stderr)
        sys.exit(2)
