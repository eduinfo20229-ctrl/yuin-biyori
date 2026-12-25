"""Stage official landscape-postmark facts for human/agent review, never publish.

Usage: python tools/stage_landscape.py --catalog public/updates.json \
  --details review/details.jsonl --output-dir /tmp/yuin-review
Review candidate-feed.json and review-report.json before manually publishing.
"""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import re
import unicodedata

PREFS = "北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県".split()
ROOT = "https://www.post.japanpost.jp/enjoy/culture/stamp/fuke/"
DETAIL = re.compile(re.escape(ROOT) + r"detail\.php\?id=([1-9][0-9]*)$")
INDEX = re.compile(re.escape(ROOT) + r"result_pre\.php\?pref_id=([1-9][0-9]*)$")

def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", str(value or "")).split())

def comparable(value):
    return re.sub(r"[‐‑‒–—―−－]", "-", re.sub(r"\s+", "", normalized(value)))

def strip_duplicate_prefecture(address, pref):
    """Remove only a duplicated leading prefecture, not any city or district."""
    if pref in PREFS and address.startswith(pref + pref) and len(address)>2*len(pref):
        return address[len(pref):]
    return address

def parse_date(value):
    v = normalized(value)
    if not v or v in ("-", "不明"):
        return ""
    m = re.fullmatch(r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日(?:\s*\([月火水木金土日]\))?", v)
    if not m:
        raise ValueError("unsupported date format")
    return date(*(int(x) for x in m.groups())).isoformat()

# Some historical official pages reuse the date field for publication or last use.
# Never infer that date as the design's first use when the remarks say otherwise.
START_METADATA = re.compile(r"使用開始(?:年月日|日)[^。※・]{0,24}(?:掲載(?:開始)?日|廃止日|最終押印日|使用終了日|最終使用日)")
def start_is_metadata(note):
    return bool(START_METADATA.search(normalized(note)))

def facts(rec, *, allow_named_variant=False):
    source = rec.get("source", "")
    m = DETAIL.fullmatch(source)
    if not m:
        raise ValueError("not an official detail URL")
    f = rec.get("fields")
    if not isinstance(f, dict):
        raise ValueError("missing official fields")
    name = normalized(f.get("郵便局名"))
    if (not name.endswith("郵便局") and not allow_named_variant) or name not in [normalized(x) for x in rec.get("headings", [])]:
        raise ValueError("office name and heading differ")
    address = next((normalized(f.get(k)) for k in ("開設場所", "郵便局住所", "住所", "所在地") if f.get(k)), "")
    address = re.sub(r"^〒?\s*\d{3}-\d{4}\s*", "", address)
    pref = next((p for p in PREFS if address.startswith(p)), "")
    if not pref or len(address) <= len(pref):
        raise ValueError("unknown prefecture/address")
    if rec.get("prefecture_ids") and {str(PREFS.index(pref) + 1)} != {str(x) for x in rec["prefecture_ids"]}:
        raise ValueError("index prefecture and address differ")
    address = strip_duplicate_prefecture(address, pref)
    note = normalized(f.get("備考"))
    if start_is_metadata(note):
        raise ValueError("official start field is not first-use date")
    start_unknown = bool(re.search(r"使用開始日(?:は|が)?\s*不明", note)) or normalized(f.get("使用開始日")) == "不明"
    start = "" if start_unknown else parse_date(f.get("使用開始日"))
    # Do not equate a cancellation date with the last day of postal use.
    if any(f.get(k) for k in ("廃止日", "廃止年月日", "最終使用日", "使用期間")) or re.search(r"(?:使用を終了|廃止します|廃止いたしました|廃止とな|取扱いを終了)", note):
        raise ValueError("end-of-use or period requires review")
    end = parse_date(f.get("使用終了日"))
    if start and end and start > end:
        raise ValueError("reversed use dates")
    row = {"id": "jp-fuke-" + m.group(1), "name": name, "kind": "風景印",
           "pref": pref, "address": address, "start": start, "end": end,
           "status": "不明", "source": source}
    return row, start_unknown

def stage(catalog, records):
    original = catalog["marks"]
    if len(original) != len({x["id"] for x in original}):
        raise ValueError("duplicate IDs in existing catalog")
    output = deepcopy(catalog)
    rows = output["marks"]
    report = {"added": [], "updated": [], "unchanged": [], "review": []}
    seen = set()
    for record in records:
        source = record.get("source", "")
        try:
            if source in seen:
                raise ValueError("duplicate incoming official source")
            seen.add(source)
            row, unknown = facts(record)
            same_source = [x for x in rows if x.get("source") == source or x.get("id") == row["id"]]
            same_office = [x for x in rows if x.get("kind") == "風景印" and normalized(x.get("name")) == row["name"] and x.get("pref") == row["pref"]]
            if len(same_source) > 1:
                raise ValueError("ambiguous existing ID/source")
            if same_source:
                target = same_source[0]
                if target.get("source") != source or normalized(target.get("name")) != row["name"] or target.get("pref") != row["pref"] or target.get("kind") != row["kind"]:
                    raise ValueError("existing ID/source identity conflict")
            else:
                legacy = [x for x in same_office if not DETAIL.fullmatch(x.get("source", ""))]
                # A legacy listing may be upgraded ONLY when its office, prefecture and known date match.
                exact = [x for x in legacy if row["start"] and x.get("start") == row["start"] and INDEX.fullmatch(x.get("source", ""))]
                if len(exact) == 1 and len(legacy) == 1:
                    target = exact[0]
                elif legacy or any(not row["start"] or not x.get("start") or row["start"] == x["start"] for x in same_office):
                    raise ValueError("possible duplicate or unconfirmed office version")
                else:
                    rows.append(dict(row, tags="", owned=False))
                    report["added"].append({"id":row["id"],"source":source})
                    continue
            # Never reassign an existing ID, overwrite collection fields or replace a known date.
            if unknown and target.get("start"):
                raise ValueError("existing date conflicts with official unknown date")
            for key in ("start", "end"):
                if row[key] and target.get(key) and row[key] != target[key]:
                    raise ValueError("existing " + key + " differs")
            existing_address = strip_duplicate_prefecture(normalized(target.get("address")), row["pref"])
            if row["address"] and target.get("address") and comparable(existing_address) != comparable(row["address"]):
                raise ValueError("existing address differs")
            if target.get("status") == "使用終了" and row["start"] and not target.get("end"):
                raise ValueError("ended existing version needs manual review")
            if (row["start"] or target.get("start")) and (row["end"] or target.get("end")) and (row["start"] or target["start"]) > (row["end"] or target["end"]):
                raise ValueError("combined dates reversed")
            patch = {k:row[k] for k in ("address", "start", "end") if row[k] and not target.get(k)}
            if target.get("address") and existing_address != normalized(target["address"]) and comparable(existing_address) == comparable(row["address"]):
                patch["address"] = row["address"]
            if not DETAIL.fullmatch(target.get("source", "")):
                patch["source"] = source
            if patch:
                target.update(patch)
                report["updated"].append({"id":target["id"],"fields":sorted(patch),"source":source})
            else:
                report["unchanged"].append({"id":target["id"],"source":source})
        except (ValueError, TypeError, KeyError) as exc:
            report["review"].append({"source":source,"reason":str(exc)})
    assert {x["id"] for x in original} <= {x["id"] for x in rows}
    assert len(rows) == len({x["id"] for x in rows})
    report["counts"] = {k:len(v) for k,v in report.items()}
    return output, report

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog", required=True, type=Path)
    p.add_argument("--details", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    args = p.parse_args()
    if args.output_dir.resolve() == args.catalog.parent.resolve() or "public" in args.output_dir.resolve().parts:
        p.error("output must be a review directory outside public")
    a, b = stage(json.loads(args.catalog.read_text(encoding="utf-8")),
                 (json.loads(line) for line in args.details.read_text(encoding="utf-8").splitlines() if line.strip()))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in (("candidate-feed.json", a), ("review-report.json", b)):
        (args.output_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(b["counts"]))

if __name__ == "__main__":
    main()
