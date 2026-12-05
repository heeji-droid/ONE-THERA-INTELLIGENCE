#!/usr/bin/env python3
"""저장소의 원자를 검색한다 — 스키마가 정의한 문자열 칸 '전부'에서.

왜 이 도구가 있는가
-------------------
'저장소에 N건'을 세는 셈법이 2026-11-26부터 12-05까지 **일곱 번** 좁았다.
매번 칸 목록을 손으로 골랐고 매번 짧았다(다섯 → 여섯 → 열 → 실제 스물셋).
짧은 칸 목록은 **언제나 작게 센다** — 0건은 없는 것처럼, 'N건 있다'는 적은 것처럼.
그래서 **고르지 않는다**: 칸 목록을 `schema/atomic_insight.schema.json`에서 만든다.
목록을 손으로 적을 자리가 없으면 짧아질 수 없다.

쓰는 법
-------
  python3 tools/grep_insights.py '0910-AI90'              # 부분문자열, 모든 칸
  python3 tools/grep_insights.py --regex '(?<![\d.])2\.5\s?%'
  python3 tools/grep_insights.py 트라넥 --by-field         # 어느 칸에서 걸렸는지
  python3 tools/grep_insights.py 선반 --fields observation,note   # 좁히려면 '명시적으로'
  python3 tools/grep_insights.py --list-fields            # 스키마의 칸 전부

명단을 찍는다. 합만 보지 않는다 — 반대 방향 오류 둘은 합에서 서로 지워진다(2026-12-02).
"""
import argparse, glob, json, os, re, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA = os.path.join(REPO, "schema", "atomic_insight.schema.json")


def schema_string_fields(path=SCHEMA):
    """스키마에서 문자열(및 문자열 배열) 칸의 경로를 전부 뽑는다."""
    with open(path, encoding="utf-8") as fh:
        props = json.load(fh).get("properties", {})

    def walk(p, prefix=""):
        out = []
        for key, spec in p.items():
            t, path_ = spec.get("type"), prefix + key
            if t == "string":
                out.append(path_)
            elif t == "object" and "properties" in spec:
                out += walk(spec["properties"], path_ + ".")
            elif t == "array" and spec.get("items", {}).get("type") == "string":
                out.append(path_)
        return out

    return walk(props)


def get_path(rec, dotted):
    cur = rec
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def as_text(v):
    if v is None:
        return ""
    if isinstance(v, list):
        return " ".join(str(x) for x in v)
    return str(v)


def load(patterns):
    recs = []
    for pat in patterns:
        for fn in sorted(glob.glob(os.path.join(REPO, pat))):
            with open(fn, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        recs.append(json.loads(line))
    return recs


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("term", nargs="?", help="찾을 부분문자열 (또는 --regex 와 함께 쓸 패턴)")
    ap.add_argument("--regex", action="store_true", help="term 을 정규식으로 쓴다")
    ap.add_argument("-i", "--ignore-case", action="store_true")
    ap.add_argument("--fields", help="쉼표로 구분한 칸 목록으로 좁힌다 (기본은 스키마의 전부)")
    ap.add_argument("--by-field", action="store_true", help="칸별로 어느 레코드가 걸렸는지 찍는다")
    ap.add_argument("--list-fields", action="store_true", help="스키마의 문자열 칸을 찍고 끝낸다")
    ap.add_argument("--files", nargs="*", default=["data/insights/*.jsonl"])
    args = ap.parse_args()

    fields = schema_string_fields()
    if args.list_fields:
        print(f"스키마가 정의한 문자열 칸 {len(fields)}개:")
        for f in fields:
            print("   ", f)
        return 0
    if not args.term:
        ap.error("찾을 말이 필요하다 (또는 --list-fields)")

    if args.fields:
        chosen = [f.strip() for f in args.fields.split(",")]
        unknown = [f for f in chosen if f not in fields]
        if unknown:
            print(f"스키마에 없는 칸: {unknown}\n스키마의 칸: {fields}", file=sys.stderr)
            return 2
        fields = chosen
        print(f"※ 칸을 {len(fields)}개로 좁혔다 — 좁힌 목록으로 센 0건은 전부가 아니다.\n")

    flags = re.IGNORECASE if args.ignore_case else 0
    pat = re.compile(args.term if args.regex else re.escape(args.term), flags)

    recs = load(args.files)
    hits, per_field = [], {}
    for rec in recs:
        where = [f for f in fields if pat.search(as_text(get_path(rec, f)))]
        if where:
            hits.append((rec["id"], where))
            for f in where:
                per_field.setdefault(f, []).append(rec["id"])

    print(f"레코드 {len(recs)}건 · 칸 {len(fields)}개 · 걸린 레코드 {len(hits)}건\n")
    for rid, where in hits:
        print(f"  {rid}  ({', '.join(where)})")
    if args.by_field and per_field:
        print("\n칸별:")
        for f in sorted(per_field, key=lambda k: -len(per_field[k])):
            print(f"  {f:24s} {len(per_field[f]):4d}  {' '.join(per_field[f])}")
    if hits:
        only = {f: ids for f, ids in per_field.items()
                if all(len(dict(hits)[i]) == 1 for i in ids)}
        if only:
            print("\n그 칸에만 있는 레코드 (칸을 빼면 사라진다):")
            for f, ids in sorted(only.items()):
                print(f"  {f:24s} {' '.join(ids)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
