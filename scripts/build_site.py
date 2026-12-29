# -*- coding: utf-8 -*-
"""우아공장 정적 사이트 생성기 → _site/.  사용: python scripts/build_site.py  (data/items.json.gz 필요)
개별 페이지는 용량(1GB) 때문에 종업원이 많은 공장부터 PAGE_CAP 곳만 만들고, 나머지는 지역 목록에 싣는다."""
import sys, json, gzip, re, shutil, time, collections, pathlib, hashlib, urllib.parse
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

PAGE_CAP = 65000
D = json.loads(gzip.decompress((ROOT / "data" / "items.json.gz").read_bytes()).decode("utf-8"))
F = D["fields"]
ASOF = (ROOT / "data" / "asof.txt").read_text().strip()

KSIC = {"10": "식료품", "11": "음료", "12": "담배", "13": "섬유제품", "14": "의복·모피", "15": "가죽·가방·신발", "16": "목재·나무제품",
        "17": "펄프·종이", "18": "인쇄·기록매체", "19": "코크스·석유정제", "20": "화학물질·화학제품", "21": "의약품", "22": "고무·플라스틱",
        "23": "비금속 광물제품", "24": "1차 금속", "25": "금속 가공제품", "26": "전자부품·컴퓨터·통신장비", "27": "의료·정밀·광학기기",
        "28": "전기장비", "29": "기타 기계·장비", "30": "자동차·트레일러", "31": "기타 운송장비", "32": "가구", "33": "기타 제품",
        "34": "산업용 기계 수리"}
SIDO = {"서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천", "광주광역시": "광주", "대전광역시": "대전",
        "울산광역시": "울산", "세종특별자치시": "세종", "경기도": "경기", "강원특별자치도": "강원", "강원도": "강원", "충청북도": "충북",
        "충청남도": "충남", "전북특별자치도": "전북", "전라북도": "전북", "전라남도": "전남", "경상북도": "경북", "경상남도": "경남",
        "제주특별자치도": "제주", "전남광주통합특별시": "전남광주"}


def region(addr):
    t = addr.split()
    if not t:
        return "", ""
    sido = SIDO.get(t[0], t[0] if t[0] in SIDO.values() else "")
    if not sido:
        return "", ""
    if sido == "세종":
        return sido, "세종시"
    city = t[1] if len(t) > 1 else ""
    return sido, city if re.fullmatch(r"[가-힣]{1,6}[시군구]", city) else ""


def day(s):
    return "%s.%s.%s" % (s[:4], s[4:6], s[6:8]) if re.fullmatch(r"\d{8}", s) else ""


class F_:
    __slots__ = ("no", "name", "addr", "tel", "emp", "reg", "code", "ind", "prod", "home", "cpx", "sido", "city", "major", "url", "rank", "peers")


ITEMS = []
for raw in D["items"]:
    r = dict(zip(F, raw))
    name = re.sub(r"\s+", " ", r["cmpnyNm"]).strip()
    addr = re.sub(r"\s+", " ", r["rnAdres"]).strip()
    if not name or not addr:
        continue
    x = F_()
    x.no, x.name, x.addr, x.tel = r["fctryManageNo"], name, addr, r["cmpnyTelno"]
    x.emp = int(r["allEmplyCo"]) if r["allEmplyCo"].isdigit() else 0
    x.reg = day(r["frstFctryRegistDe"])
    x.code = r["rprsntvIndutyCode"]
    x.ind = re.sub(r"\s*외\s*\d+\s*종\s*$", "", r["indutyNm"]).strip()
    x.prod = re.sub(r"\s+", " ", r["mainProductCn"]).strip(" ,")[:200]
    h = r["hmpadr"].strip()
    x.home = h if re.fullmatch(r"(?:https?://)?[A-Za-z0-9가-힣.-]+\.[A-Za-z가-힣]{2,}(?:/[^\s\"'<>]*)?", h) else ""
    x.cpx = r["irsttNm"].strip()
    x.sido, x.city = region(addr)
    x.major = x.code[:2] if x.code[:2] in KSIC else ""
    x.url = x.rank = x.peers = None
    ITEMS.append(x)

# 개별 페이지 대상: 생산품·지역이 있는 공장을 종업원 많은 순
paged_list = sorted((x for x in ITEMS if x.prod and x.sido), key=lambda x: (-x.emp, x.no))[:PAGE_CAP]
for x in paged_list:
    x.url = "/factory/%s-%s/" % (sl(x.name, 30), x.no.lstrip("0") or "0")


def by(key):
    d = collections.defaultdict(list)
    for x in ITEMS:
        k = key(x)
        if k:
            d[k].append(x)
    for v in d.values():
        v.sort(key=lambda x: (-x.emp, x.name, x.no))
    return d


SI = by(lambda x: x.sido or None)
CT = by(lambda x: (x.sido, x.city) if x.city else None)
CM = by(lambda x: (x.sido, x.city, x.major) if x.city and x.major else None)
MJ = by(lambda x: x.major or None)
IN = by(lambda x: x.code if x.ind else None)
CX = by(lambda x: x.cpx or None)

ISL, CXSL = Slugger(), Slugger()
INAME = {c: collections.Counter(x.ind for x in v).most_common(1)[0][0] for c, v in IN.items() if len(v) >= 5}
IURL = {c: "/industry/%s/" % ISL("%s-%s" % (INAME[c], c), 40) for c in sorted(INAME)}
CURL = {n: "/complex/%s/" % CXSL(n, 40) for n in sorted(CX) if len(CX[n]) >= 5}
def surl(s): return "/region/%s/" % s
def curl_(k): return "/region/%s/%s/" % k
def cmurl(k): return "/region/%s/%s/%s/" % (k[0], k[1], sl(KSIC[k[2]]))
CM_PAGED = {k for k, v in CM.items() if len(v) >= 5}

for k, v in CM.items():
    for i, x in enumerate(v):
        if x.url:
            x.rank, x.peers = i + 1, v


def alink(u, t): return '<a href="%s">%s</a>' % (u, esc(t))
def namecell(x): return alink(x.url, x.name) if x.url else esc(x.name)
def row(x): return [namecell(x), esc(x.prod[:60]) or "-", esc(x.ind) or "-", esc(" ".join(x.addr.split()[:3])), num(x.emp) if x.emp else "-", esc(x.tel) or "-"]
HEADS = ["공장", "주요 생산품", "업종", "소재지", "종업원", "전화"]
def top(lst, key, n=12): return collections.Counter(k for k in (key(x) for x in lst) if k).most_common(n)


def listing(path, title, h1, sub, intro, lst, desc, crumbs, prio, cap=None, extra=""):
    shown = lst[:cap] if cap else lst

    def render(part, i, tot, nav, pth):
        body = head(h1, sub)
        if i == 1:
            body += lead(intro) + extra
        body += ad() + table(HEADS, [row(x) for x in part], (4,)) + nav
        if len(shown) < len(lst):
            body += '<p class="note">종업원이 많은 순 %s곳만 표시합니다. 지역별 목록에서는 전체를 볼 수 있습니다.</p>' % num(len(shown))
        body += note()
        page(pth, "%s%s" % (title, "" if i == 1 else " (%d쪽)" % i), desc, body, crumbs=crumbs, prio=prio if i == 1 else "0.3")
    paged(path, shown, 150, render)


def summary(lst):
    emp = sum(x.emp for x in lst)
    prods = [p for p, _ in top(lst, lambda x: x.ind, 3)]
    return "종업원 합계는 약 %s명이고, 많은 업종은 %s입니다." % (num(emp), ", ".join(prods) or "-")


def page_factory(x):
    where = "%s %s" % (x.sido, x.city or "")
    body = head(esc(x.name), "%s · %s" % (esc(where.strip()), esc(x.ind or "제조업")))
    intro = "<b>%s</b>은(는) %s에 등록된 <b>%s</b> 공장입니다. 주요 생산품은 <b>%s</b>입니다." % (esc(x.name), esc(x.addr), esc(x.ind or "제조업"), esc(x.prod))
    if x.emp:
        intro += " 등록된 종업원 수는 %s명" % num(x.emp) + (("이며 최초 공장등록일은 %s입니다." % x.reg) if x.reg else "입니다.")
    elif x.reg:
        intro += " 최초 공장등록일은 %s입니다." % x.reg
    if x.peers and len(x.peers) > 1 and x.emp:
        intro += " %s의 %s 분야 공장 %s곳 가운데 종업원 수로 %s번째입니다." % (esc(x.city), KSIC[x.major], num(len(x.peers)), num(x.rank))
    info = [["회사명", esc(x.name)], ["소재지", esc(x.addr)], ["대표 업종", (alink(IURL[x.code], x.ind) if x.code in IURL else esc(x.ind)) or "-"],
            ["주요 생산품", esc(x.prod)]]
    if x.emp:
        info.append(["종업원 수", "%s명" % num(x.emp)])
    if x.reg:
        info.append(["최초 등록일", x.reg])
    if x.cpx:
        info.append(["산업단지", alink(CURL[x.cpx], x.cpx) if x.cpx in CURL else esc(x.cpx)])
    if x.tel:
        info.append(["전화", esc(x.tel)])
    if x.home:
        u = x.home if x.home.startswith("http") else "http://" + x.home
        info.append(["홈페이지", '<a href="%s" target="_blank" rel="nofollow noopener">%s</a>' % (esc(u), esc(x.home))])
    info.append(["지도", '<a href="https://map.kakao.com/link/search/%s">카카오맵에서 위치 보기</a>' % urllib.parse.quote(x.addr.split("(")[0].strip())])
    body += lead(intro) + ad() + table(["항목", "내용"], info)
    links = []
    if x.peers and len(x.peers) > 1:
        j = x.rank - 1
        near = [x.peers[(j + d) % len(x.peers)] for d in range(1, min(len(x.peers), 9))]
        body += h2("🔁 %s %s 분야의 다른 공장" % (esc(x.city), KSIC[x.major])) + table(HEADS[:4], [row(y)[:4] for y in near])
        if (x.sido, x.city, x.major) in CM_PAGED:
            links.append(("%s %s 공장 %d곳" % (x.city, KSIC[x.major], len(x.peers)), cmurl((x.sido, x.city, x.major))))
    if x.city:
        links.append(("%s %s 전체 공장" % (x.sido, x.city), curl_((x.sido, x.city))))
    if x.code in IURL:
        links.append(("%s 전국" % INAME[x.code], IURL[x.code]))
    if x.cpx in CURL:
        links.append((x.cpx, CURL[x.cpx]))
    body += chips(links) + note()
    crumbs = [("홈", "/"), (x.sido, surl(x.sido))] + ([(x.city, curl_((x.sido, x.city)))] if x.city else []) + [(x.name, x.url)]
    page(x.url, "%s — %s %s 공장, 생산품 %s" % (x.name, (x.city or x.sido), x.ind or "제조업", x.prod[:24]),
         "%s(%s)의 주요 생산품 %s, 업종 %s, 종업원 수와 연락처." % (x.name, x.addr[:40], x.prod[:40], x.ind), body, crumbs=crumbs, prio="0.4")


def hubs():
    for s, v in SI.items():
        cities = sorted((k for k in CT if k[0] == s), key=lambda k: -len(CT[k]))
        extra = h2("🏙️ 시·군·구") + chips([("%s %s" % (k[1], num(len(CT[k]))), curl_(k)) for k in cities])
        listing(surl(s), "%s 공장 현황 %s곳 — 시군구·업종별" % (s, num(len(v))), "%s 등록공장 %s곳" % (esc(s), num(len(v))), "%s 기준" % ASOF,
                "%s에 등록된 공장은 %s곳입니다. %s" % (esc(s), num(len(v)), esc(summary(v))), v,
                "%s 등록공장 %s곳의 생산품, 업종, 소재지." % (s, num(len(v))), [("홈", "/"), ("지역별", "/region/"), (s, surl(s))], "0.8", 1500, extra)
    for k, v in CT.items():
        s, c = k
        majors = sorted((m for m in CM_PAGED if m[:2] == k), key=lambda m: -len(CM[m]))
        extra = h2("🏭 업종별") + chips([("%s %s" % (KSIC[m[2]], num(len(CM[m]))), cmurl(m)) for m in majors]) if majors else ""
        listing(curl_(k), "%s %s 공장 목록 %s곳" % (s, c, num(len(v))), "%s %s 공장 %s곳" % (esc(s), esc(c), num(len(v))), "종업원 많은 순",
                "%s %s의 등록공장 %s곳입니다. %s" % (esc(s), esc(c), num(len(v)), esc(summary(v))), v,
                "%s %s 공장 %s곳의 생산품, 업종, 전화번호." % (s, c, num(len(v))), [("홈", "/"), (s, surl(s)), (c, curl_(k))], "0.7", None, extra)
    for k in CM_PAGED:
        s, c, m = k
        v = CM[k]
        listing(cmurl(k), "%s %s 공장 %s곳 — %s" % (c, KSIC[m], num(len(v)), s), "%s %s %s 공장 %s곳" % (esc(s), esc(c), KSIC[m], num(len(v))), "종업원 많은 순",
                "%s %s에서 %s 분야로 등록된 공장은 %s곳입니다. %s" % (esc(s), esc(c), KSIC[m], num(len(v)), esc(summary(v))), v,
                "%s %s %s 공장 %s곳 목록." % (s, c, KSIC[m], num(len(v))), [("홈", "/"), (s, surl(s)), (c, curl_((s, c))), (KSIC[m], cmurl(k))], "0.6")
    for code, url in IURL.items():
        v, n = IN[code], INAME[code]
        extra = h2("🌍 지역 분포") + chips([("%s %s" % (s, num(c)), surl(s)) for s, c in top(v, lambda x: x.sido, 17)])
        listing(url, "%s 업체 %s곳 — 전국 공장 목록" % (n, num(len(v))), "%s 공장 %s곳" % (esc(n), num(len(v))), "업종코드 %s" % code,
                "전국에 <b>%s</b>(으)로 등록된 공장은 %s곳입니다." % (esc(n), num(len(v))), v,
                "%s 공장 %s곳의 회사명, 생산품, 소재지." % (n, num(len(v))), [("홈", "/"), ("업종별", "/industry/"), (n, url)], "0.6", 900, extra)
    for n, url in CURL.items():
        v = CX[n]
        listing(url, "%s 입주기업 %s곳 — 공장 목록" % (n, num(len(v))), "%s 입주 공장 %s곳" % (esc(n), num(len(v))), "산업단지",
                "<b>%s</b>에 등록된 공장은 %s곳입니다. %s" % (esc(n), num(len(v)), esc(summary(v))), v,
                "%s 입주기업 %s곳의 생산품과 업종." % (n, num(len(v))), [("홈", "/"), ("산업단지", "/complex/"), (n, url)], "0.7", 3000)

    body = head("지역별 공장", "%s 기준" % ASOF) + ad() + table(["시·도", "공장 수"], [[alink(surl(s), s), num(len(v))] for s, v in sorted(SI.items(), key=lambda kv: -len(kv[1]))], (1,)) + note()
    page("/region/", "지역별 공장 현황 — 시도·시군구 공장 수", "시·도, 시·군·구별 등록공장 수와 목록.", body, crumbs=[("홈", "/"), ("지역별", "/region/")], prio="0.8")
    body = head("업종별 공장", "한국표준산업분류") + ad()
    for m in sorted(KSIC):
        codes = sorted((c for c in IURL if c[:2] == m), key=lambda c: -len(IN[c]))
        if codes:
            body += h2("%s (%s곳)" % (KSIC[m], num(len(MJ[m])))) + chips([("%s %s" % (INAME[c], num(len(IN[c]))), IURL[c]) for c in codes])
    page("/industry/", "업종별 공장 목록 — 제조업 분류별 업체", "제조업 업종별 등록공장 수와 업체 목록.", body + note(), crumbs=[("홈", "/"), ("업종별", "/industry/")], prio="0.8")
    cx = sorted(CURL, key=lambda n: (-len(CX[n]), n))

    def rc(part, i, tot, nav, pth):
        body = head("산업단지 %s곳 입주기업" % num(len(cx)), "공장이 많은 순") + ad() + table(["산업단지", "공장 수"], [[alink(CURL[n], n), num(len(CX[n]))] for n in part], (1,)) + nav + note()
        page(pth, "산업단지 입주기업 현황%s" % ("" if i == 1 else " (%d쪽)" % i), "산업단지별 등록공장 수와 입주기업 목록.", body, crumbs=[("홈", "/"), ("산업단지", "/complex/")], prio="0.8" if i == 1 else "0.3")
    paged("/complex/", cx, 300, rc)


GUIDE = [("공장등록이란?", "일정 규모 이상의 제조시설을 갖춘 사업장은 시·군·구에 공장등록을 합니다. 등록 정보에는 회사명, 소재지, 업종, 생산품, 종업원 수 등이 포함됩니다."),
         ("목록에 없는 업체가 있는 이유", "소규모 작업장은 공장등록 의무가 없어 빠질 수 있고, 새로 등록했거나 폐업한 곳은 반영이 늦을 수 있습니다."),
         ("거래처를 찾을 때 확인할 점", "생산품과 업종으로 후보를 좁힌 뒤, 실제 생산 가능 품목과 최소 주문 수량, 사업자 상태는 해당 업체와 국세청 조회로 직접 확인하세요.")]


def guide():
    body = head("공장등록 정보 안내") + ad() + "".join(h2(t) + lead(x) for t, x in GUIDE) + note()
    page("/guide/", "공장등록 정보 보는 법", "공장등록의 뜻과 목록을 활용할 때 확인할 점.", body, faq=GUIDE, crumbs=[("홈", "/"), ("안내", "/guide/")], prio="0.6")


def home():
    body = ('<div class="hero"><h1>%s 전국 등록공장 %s곳 검색</h1><p>회사명으로 생산품, 업종, 소재지를 찾아보세요.</p></div>' % (EMOJI, num(len(ITEMS)))) + \
        search_box("회사명 검색") + ad() + \
        '<div class="card-grid">' + "".join('<a class="card" href="%s"><b>%s</b><span>%s곳</span></a>' % (surl(s), esc(s), num(len(v)))
                                            for s, v in sorted(SI.items(), key=lambda kv: -len(kv[1]))[:8]) + '</div>' + \
        h2("🏭 많은 업종") + chips([("%s %s" % (INAME[c], num(len(IN[c]))), IURL[c]) for c in sorted(IURL, key=lambda c: -len(IN[c]))[:24]]) + \
        h2("🏗️ 큰 산업단지") + chips([("%s %s" % (n, num(len(CX[n]))), CURL[n]) for n in sorted(CURL, key=lambda n: -len(CX[n]))[:20]]) + \
        lead("한국산업단지공단 공장등록 공공데이터를 정리했습니다(%s 수집)." % ASOF) + note()
    page("/", "우아공장 — 전국 공장·제조업체 검색", "전국 등록공장 %s곳의 회사명, 주요 생산품, 업종, 산업단지를 지역별로 찾아보세요." % num(len(ITEMS)), body,
         faq=GUIDE[:2], prio="1.0", coupang=True)


def main():
    t0 = time.time()
    print("factories", len(ITEMS), "paged", len(paged_list), "city", len(CT), "cm", len(CM_PAGED), "industry", len(IURL), "complex", len(CURL), flush=True)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    hubs(); home(); guide()
    for i, x in enumerate(paged_list):
        page_factory(x)
        if i % 10000 == 0:
            print(" factory", i, round(time.time() - t0), "s", flush=True)
    index = [[x.name, "%s %s · %s" % (x.sido, x.city, x.prod[:20]), x.url] for x in paged_list[:30000]] + \
        [[n, "산업단지 · %d곳" % len(CX[n]), u] for n, u in CURL.items()] + [[INAME[c], "업종", u] for c, u in IURL.items()]
    static_files(index, h2("📚 출처") + lead("한국산업단지공단 ‘전국 공장등록 생산정보’(공공데이터포털 15087611)를 %s에 수집했습니다." % ASOF) +
                 h2("🧭 정리 방법") + lead("공장관리번호를 기준으로 합쳤습니다. 개별 페이지는 생산품 정보가 있는 공장 중 종업원이 많은 곳부터 만들었고, 나머지는 지역별 목록에 실었습니다. 대표자 이름, 팩스 번호, 휴대전화 번호는 싣지 않습니다.") +
                 h2("⚠️ 한계") + lead(DISCLAIMER))
    write_sitemaps()
    print("pages", len(WRITTEN), "elapsed", round(time.time() - t0), "s")
    verify()


if __name__ == "__main__":
    main()
