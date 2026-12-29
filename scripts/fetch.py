"""전국 공장등록 정보(한국산업단지공단 15087611) → data/items.json.gz

이 API 는 회사명·산업단지 같은 조건이 있어야 응답하므로, 회사명에 자주 쓰이는 글자를 차례로 조회해
공장관리번호로 합친다. 하루 호출 한도(1,000회)를 넘지 않게 MAX_CALLS 에서 멈추고 data/part/ 에 이어받는다.
대표자 이름·팩스·휴대전화 번호는 저장하지 않는다.
"""
import sys, json, gzip, re, pathlib, time, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from api import call, LimitExceeded

ROOT = pathlib.Path(__file__).resolve().parent.parent
PART = ROOT / "data" / "part"
OP = "B550624/fctryRegistInfo/getFctryPrdctnService_v2"
SRC = ("fctryManageNo", "cmpnyNm", "rnAdres", "cmpnyTelno", "allEmplyCo", "frstFctryRegistDe", "rprsntvIndutyCode",
       "indutyNm", "mainProductCn", "hmpadr", "irsttNm")
QUERIES = ["주", "산", "업", "스", "이", "사", "테", "공", "진", "성", "신", "대", "에", "아", "제", "정", "동", "유",
           "원", "광", "금", "한", "인", "드", "트", "리", "A", "E", "S", "T", "N", "K"]
MAX_CALLS = 900
calls = 0


def page(q, p):
    for i in range(5):
        try:
            root = ET.fromstring(call(OP, cmpnyNm=q, numOfRows=1000, pageNo=p).encode("utf-8"))
            total = root.findtext(".//totalCount")
            if total is not None:
                return int(total), [[(it.findtext(f) or "").strip() for f in SRC] for it in root.iter("item")]
        except LimitExceeded:
            raise
        except (ET.ParseError, RuntimeError):
            pass
        time.sleep(4 * (i + 1))
    raise RuntimeError("%s page %d 실패" % (q, p))


def clean(r):
    d = dict(zip(SRC, r))
    tel = d["cmpnyTelno"]
    if re.match(r"0?1[016789]\D?\d{3,4}\D?\d{4}$", tel) or len(re.sub(r"\D", "", tel)) < 8:
        d["cmpnyTelno"] = ""
    return [d[f] for f in SRC]


def main():
    global calls
    PART.mkdir(parents=True, exist_ok=True)
    rows = {}
    for f in sorted(PART.glob("*.json.gz")):
        for r in json.loads(gzip.decompress(f.read_bytes())):
            rows[r[0]] = r
    print("이어받기", len(rows), flush=True)
    t0 = time.time()
    try:
        for n, q in enumerate(QUERIES):
            done = PART / ("%02d.json.gz" % n)
            if done.exists():
                continue
            if calls >= MAX_CALLS - 20:
                break
            total, first = page(q, 1)
            calls += 1
            last = (total + 999) // 1000
            new_first = sum(1 for r in first if r[0] not in rows)
            if n >= 3 and first and new_first < len(first) * 0.02:
                print("건너뜀 %r: 새 항목 %d/%d" % (q, new_first, len(first)), flush=True)
                done.write_bytes(gzip.compress(json.dumps([clean(r) for r in first], ensure_ascii=False).encode("utf-8")))
                for r in first:
                    rows[r[0]] = clean(r)
                continue
            last = min(last, 1 + MAX_CALLS - calls)
            got = list(first)
            with ThreadPoolExecutor(3) as ex:
                for _, part in ex.map(lambda p: page(q, p), range(2, last + 1)):
                    got += part
                    calls += 1
            before = len(rows)
            got = [clean(r) for r in got]
            for r in got:
                rows[r[0]] = r
            done.write_bytes(gzip.compress(json.dumps(got, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
            print("%r 총 %d, 새로 %d, 누적 %d, 호출 %d, %ds" % (q, total, len(rows) - before, len(rows), calls, time.time() - t0), flush=True)
    except LimitExceeded:
        print("일일 한도 도달", flush=True)
    items = [rows[k] for k in sorted(rows)]
    if len(items) < 100000:
        raise SystemExit("부족 %d" % len(items))
    blob = json.dumps({"fields": SRC, "items": items}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (ROOT / "data" / "items.json.gz").write_bytes(gzip.compress(blob, 9, mtime=0))
    (ROOT / "data" / "asof.txt").write_text(time.strftime("%Y-%m-%d"))
    print("저장", len(items), "%.1fMB" % ((ROOT / "data" / "items.json.gz").stat().st_size / 1e6), "호출", calls)


if __name__ == "__main__":
    main()
