#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2027 지역가입자 건강보험료 계산기 & 피부양자 자격 진단 (건보나침반) — 로컬 Playwright 전수 검증

실행 (프로젝트 루트 기준):
    python3 tests/verify.py
"""
import json
import math
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PREVIEWS = os.path.join(ROOT, "previews")
REPORT_PATH = os.path.join(HERE, "report.json")
TODAY = "2026-12-22"
DEPLOY_URL = "https://koreansumilim.github.io/health-insurance-calc/"
AI_FINDER_URL = "https://koreansumilim.github.io/ai-income-finder/"
OFFICIAL_DISCLOSURE = "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
MOCK_MID_URL = "https://link.coupang.com/a/MOCKGUNBO1"
MOCK_BOTTOM_URL = "https://link.coupang.com/a/MOCKGUNBO2"
LIVE_MID_URL = "https://link.coupang.com/a/jFJAasLlOS"
LIVE_BOTTOM_URL = "https://link.coupang.com/a/jFJn97DjXw"
EBOOK_GUIDE_TITLE = "5060도 따라하는 국민연금 기초연금 가이드"
EBOOK_GUIDE_PRICE = "10,000원"
EBOOK_GUIDE_URL = "https://kmong.com/gig/933740"
EBOOK_GUIDE_CTA = "가이드 살펴보기"

BUNDLED_LIBS = "/workspace/.local/chromium-deps/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(BUNDLED_LIBS):
    cur = os.environ.get("LD_LIBRARY_PATH", "")
    if BUNDLED_LIBS not in cur:
        os.environ["LD_LIBRARY_PATH"] = BUNDLED_LIBS + (":" + cur if cur else "")

from playwright.sync_api import sync_playwright  # noqa: E402

KST = timezone(timedelta(hours=9))
results = []
metrics = {}


def check(cid, name, cond, detail=""):
    ok = bool(cond)
    results.append({"id": cid, "name": name, "ok": ok, "detail": str(detail)[:500]})
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} — {name}" + (f" :: {detail}" if detail else ""))
    return ok


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); return port


def start_server():
    port = free_port()
    proc = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.time() + 10
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return proc, f"http://127.0.0.1:{port}"
        time.sleep(0.1)
    raise RuntimeError("server did not start")


class ConsoleTracker:
    def __init__(self, base_origin):
        self.base_origin = base_origin
        self.console_errors = []; self.page_errors = []; self.external_requests = []; self.failed_requests = []

    def attach(self, page, label=""):
        def on_console(msg):
            if msg.type == "error":
                self.console_errors.append(f"{label}: {msg.text}")

        def on_pageerror(err):
            self.page_errors.append(f"{label}: {err}")

        def on_request(req):
            url = req.url
            if url.startswith("data:") or url.startswith("blob:"):
                return
            if not url.startswith(self.base_origin):
                (self.external_requests.append(f"{label}: {url}") if ("goatcounter" not in url and "gc.zgo.at" not in url) else None)

        def on_failed(req):
            if req.url.startswith("data:"):
                return
            self.failed_requests.append(f"{label}: {req.url}")

        page.on("console", on_console); page.on("pageerror", on_pageerror)
        page.on("request", on_request); page.on("requestfailed", on_failed)


def overflow_info(page):
    return page.evaluate("""() => {
        const de = document.documentElement; const win = window.innerWidth; const offenders = [];
        document.querySelectorAll('body *').forEach(el => {
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden') return;
            const r = el.getBoundingClientRect();
            if (r.width > 0 && (r.right > win + 1 || r.left < -1)) {
                offenders.push({tag: el.tagName, cls: el.className && String(el.className).slice(0, 60), left: Math.round(r.left), right: Math.round(r.right)});
            }
        });
        return {docScrollWidth: de.scrollWidth, innerWidth: win, offenders: offenders.slice(0, 8)};
    }""")


def hide_toast(page):
    page.evaluate("() => { const t = document.querySelector('#toast'); if (t) t.hidden = true; }")


def static_header(page, on):
    page.evaluate("(on) => { const h = document.querySelector('.site-header'); if (h) h.style.position = on ? 'static' : ''; }", on)


def make_og_image(browser, path):
    html = """<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>
      * { box-sizing: border-box; margin: 0; padding: 0; }
      body { width: 1200px; height: 630px; overflow: hidden; font-family: "Noto Sans CJK KR", "Liberation Sans", sans-serif; background: #FBF6EC; }
      .wrap { position: relative; width: 100%; height: 100%; padding: 50px 70px; display: flex; flex-direction: column; justify-content: space-between;
        background: radial-gradient(640px 430px at 100% 0%, #ECE8FB, transparent 66%), radial-gradient(600px 400px at 0% 100%, #DDF1EC, transparent 66%), #FBF6EC; }
      .topline { display:flex; justify-content:space-between; font-size:16px; font-weight:800; letter-spacing:1px; color:#6E847C; border-top:3px solid #24342F; border-bottom:1px solid #D9C8AC; padding:10px 0; }
      .brand { display:flex; align-items:center; gap:14px; font-weight:900; font-size:29px; color:#24342F; margin-top:18px; }
      .mark { width:56px; height:56px; border-radius:16px; background:#3D8F84; display:flex; align-items:center; justify-content:center; }
      .eyebrow { display:inline-block; margin-top:12px; padding:9px 18px; border-radius:999px; background:#FFFFFF; border:1px solid #EADFCB; color:#2C6F66; font-weight:800; font-size:19px; }
      h1 { font-weight:900; font-size:64px; line-height:1.14; letter-spacing:-3px; color:#24342F; margin-top:12px; }
      h1 em { font-style:normal; color:#3D8F84; }
      p.sub { margin-top:10px; font-size:22px; color:#40554E; font-weight:600; }
      .chips { display:flex; gap:11px; margin-top:16px; flex-wrap:wrap; }
      .chips span { font-size:18px; font-weight:800; padding:8px 16px; border-radius:999px; border:1px solid #EADFCB; background:#FFFFFF; color:#40554E; }
      .chips span:nth-child(1){ background:#DDF1EC; border-color:#BFE2D9; color:#2C6F66; }
      .chips span:nth-child(2){ background:#FDF0CF; border-color:#F0DBA8; color:#B57F1E; }
      .chips span:nth-child(3){ background:#FCE4DE; border-color:#F4C6BC; color:#B44E3E; }
      .chips span:nth-child(4){ background:#ECE8FB; border-color:#D3CAF3; color:#5F50A8; }
      .tiles { position:absolute; right:62px; top:152px; width:310px; display:grid; grid-template-columns:1fr 1fr; gap:10px; }
      .tiles div { background:#FFFFFF; border:1px solid #EADFCB; border-radius:16px; padding:14px 15px; box-shadow:0 18px 34px -24px rgba(60,50,20,.4); }
      .tiles small { display:block; font-size:12px; font-weight:700; color:#6E847C; }
      .tiles b { display:block; font-size:25px; font-weight:900; color:#24342F; margin-top:2px; letter-spacing:-1px; }
      .tiles div:nth-child(1) b { color:#2C6F66; } .tiles div:nth-child(2) b { color:#B57F1E; } .tiles div:nth-child(3) b { color:#B44E3E; } .tiles div:nth-child(4) b { color:#5F50A8; }
    </style></head><body><div class="wrap">
      <div>
        <div class="topline"><span>2027 지역가입자 건강보험료 계산기</span><span>피부양자 자격 진단</span><span>FREE TOOL</span></div>
        <div class="brand"><span class="mark"><svg width="36" height="36" viewBox="0 0 40 40" fill="none"><circle cx="20" cy="20" r="15" stroke="#FFF7E8" stroke-width="2.6"/><path d="M20 8l5 12-5 12-5-12z" fill="#F2B84B"/><circle cx="20" cy="20" r="2.5" fill="#FFF7E8"/></svg></span>건보나침반</div>
        <div class="eyebrow">건강보험 7.19% 동결 · 장기요양 0.9994% (13.90%)</div>
        <h1 style="max-width:720px">퇴직 후 건보료,<br><em>얼마</em> 나올까?</h1>
        <p class="sub">지역가입자 월 보험료 · 피부양자 탈락 조건 · 직장가입자 비교</p>
      </div>
      <div class="chips"><span>건강보험 7.19%</span><span>재산 점수 211.5원</span><span>피부양자 소득 2,000만</span><span>무료·회원가입 없음</span></div>
      <div class="tiles"><div><small>건강보험료율</small><b>7.19%</b></div><div><small>장기요양</small><b>0.9994%</b></div><div><small>피부양자 소득</small><b>2,000만</b></div><div><small>재산 과표</small><b>5.4억</b></div></div>
    </div></body></html>"""
    page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
    page.set_content(html, wait_until="load")
    page.wait_for_timeout(200)
    page.screenshot(path=path)
    page.close()


# ----------------------------------------------------------------------------
# Independent Python reference model
# ----------------------------------------------------------------------------
GRADE_T = [450, 900, 1350, 1800, 2250, 2700, 3150, 3600, 4050, 4500,
           5020, 5590, 6220, 6930, 7710, 8590, 9570, 10700, 11900, 13300,
           14800, 16400, 18300, 20400, 22700, 25300, 28100, 31300, 34900, 38800,
           43200, 48100, 53600, 59700, 66500, 74000, 82400, 91800, 103000, 114000,
           127000, 142000, 158000, 176000, 196000, 218000, 242000, 270000, 300000, 330000,
           363000, 399300, 439230, 483153, 531468, 584615, 643077, 707385, 778124, 10 ** 12]
GRADE_P = [22, 44, 66, 97, 122, 146, 171, 195, 219, 244,
           268, 294, 320, 344, 365, 386, 412, 439, 465, 490,
           516, 535, 559, 586, 611, 637, 659, 681, 706, 731,
           757, 785, 812, 841, 881, 921, 961, 1001, 1041, 1091,
           1141, 1191, 1241, 1291, 1341, 1391, 1451, 1511, 1571, 1641,
           1711, 1781, 1851, 1921, 1991, 2061, 2131, 2201, 2271, 2341]


def floor10(x):
    return math.floor(x / 10 + 1e-9) * 10


def grade_of(x):
    if not (x > 0):
        return 0, 0
    for i, t in enumerate(GRADE_T):
        if x <= t:
            return i + 1, GRADE_P[i]
    return 60, GRADE_P[59]


def ref_regional(c):
    earned = max(0, c.get("earned", 0)); business = max(0, c.get("business", 0)); financial = max(0, c.get("financial", 0))
    prop = max(0, c.get("property", 0)); deposit = max(0, c.get("deposit", 0)); rent = max(0, c.get("rent", 0))
    renter = c.get("renter", True); farm = bool(c.get("farm", False))
    fin_inc = financial if financial > 1000 else 0
    annual = business + fin_inc + earned * 0.5
    monthly = annual * 10000 / 12
    income_part = 20160 if monthly <= 280000 else floor10(monthly * 0.0719)
    rent_eval = (deposit + rent * 40) * 0.30 if renter else 0
    prop_net = prop + rent_eval - 10000
    g, pts = grade_of(prop_net)
    prop_part = floor10(pts * 211.5)
    health = min(4591740, max(20160, income_part + prop_part))
    care = floor10(health * 0.139)
    care26 = floor10(health * 0.1314)
    farm_cut = (floor10(health * 0.22) + floor10(care * 0.22)) if farm else 0
    return {"monthlyIncome": monthly, "annualReflected": annual, "incomePart": income_part, "rentEval": rent_eval,
            "propertyPart": prop_part, "grade": g, "points": pts, "health": health, "care": care,
            "diff": care - care26, "farmCut": farm_cut, "total": health + care - farm_cut, "financialIncluded": fin_inc}


def ref_workplace(c):
    pay = max(0, c.get("pay", 0)) * 10000
    health_total = floor10(pay * 0.0719)
    emp_health = floor10(health_total / 2)
    care = floor10(emp_health * 0.139)
    care26 = floor10(emp_health * 0.1314)
    return {"healthTotal": health_total, "health": emp_health, "care": care, "diff": care - care26,
            "employer": emp_health + care, "total": emp_health + care}


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def ref_dep(c):
    relation = c.get("relation", "spouse")
    age = round(clamp(c.get("age", 0), 0, 120))
    earned = max(0, c.get("earned", 0)); business = max(0, c.get("business", 0)); financial = max(0, c.get("financial", 0))
    has_reg = bool(c.get("hasReg", False)); rental = bool(c.get("rental", False)); disabled = bool(c.get("disabled", False))
    married = bool(c.get("married", False)); spouse = max(0, c.get("spouseIncome", 0)); prop = max(0, c.get("property", 0))
    fin_inc = financial if financial > 1000 else 0
    income_sum = earned + business + fin_inc
    reasons = []
    if business > 0:
        if has_reg:
            reasons.append("reg")
        elif rental:
            reasons.append("rental")
        elif business > 500:
            reasons.append("biz")
    if income_sum > 2000:
        reasons.append("income")
    if married and spouse > 2000:
        reasons.append("spouse")
    if relation == "sibling":
        if prop > 18000:
            reasons.append("sibProp")
        if not (age < 30 or age >= 65 or disabled):
            reasons.append("sibCare")
    else:
        if prop > 90000:
            reasons.append("prop9")
        elif prop > 54000 and income_sum > 1000:
            reasons.append("propMid")
    return {"incomeSum": income_sum, "eligible": len(reasons) == 0, "reasonCount": len(reasons), "codes": reasons}


REG_CASES = [
    {"earned": 1200, "business": 0, "financial": 0, "property": 0, "deposit": 20000, "rent": 0, "renter": True, "farm": False},
    {"earned": 0, "business": 3600, "financial": 0, "property": 0, "deposit": 0, "rent": 0, "renter": True, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 0, "deposit": 20000, "rent": 0, "renter": True, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 25000, "deposit": 0, "rent": 0, "renter": False, "farm": False},
    {"earned": 2400, "business": 0, "financial": 0, "property": 0, "deposit": 0, "rent": 0, "renter": True, "farm": False},
    {"earned": 0, "business": 2400, "financial": 0, "property": 20000, "deposit": 0, "rent": 0, "renter": False, "farm": False},
    {"earned": 0, "business": 3600, "financial": 1000, "property": 0, "deposit": 0, "rent": 0, "renter": True, "farm": False},
    {"earned": 0, "business": 3600, "financial": 1001, "property": 0, "deposit": 0, "rent": 0, "renter": True, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 0, "deposit": 30000, "rent": 100, "renter": True, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 0, "deposit": 20000, "rent": 0, "renter": True, "farm": True},
    {"earned": 0, "business": 3600, "financial": 0, "property": 0, "deposit": 0, "rent": 0, "renter": True, "farm": True},
    {"earned": 0, "business": 0, "financial": 0, "property": 10450, "deposit": 0, "rent": 0, "renter": False, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 10451, "deposit": 0, "rent": 0, "renter": False, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 15000, "deposit": 0, "rent": 0, "renter": False, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 100000, "deposit": 0, "rent": 0, "renter": False, "farm": False},
    {"earned": 0, "business": 999999, "financial": 0, "property": 0, "deposit": 0, "rent": 0, "renter": True, "farm": False},
    {"earned": 500000, "business": 500000, "financial": 1200, "property": 60000, "deposit": 10000, "rent": 50, "renter": False, "farm": False},
    {"earned": 300, "business": 0, "financial": 900, "property": 15000, "deposit": 0, "rent": 0, "renter": True, "farm": False},
    {"earned": 300, "business": 0, "financial": 1500, "property": 15000, "deposit": 0, "rent": 0, "renter": True, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 54000, "deposit": 0, "rent": 0, "renter": False, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 54001, "deposit": 0, "rent": 0, "renter": False, "farm": False},
    {"earned": 0, "business": 0, "financial": 0, "property": 0, "deposit": 0, "rent": 0, "renter": False, "farm": False},
]

WP_CASES = [{"pay": 250}, {"pay": 300}, {"pay": 400}, {"pay": 500}, {"pay": 600}, {"pay": 0}, {"pay": 1200}, {"pay": 37}]

DEP_BASE = {"relation": "spouse", "age": 58, "earned": 0, "business": 0, "financial": 0, "hasReg": False, "rental": False, "disabled": False, "married": False, "spouseIncome": 0, "property": 0}


def dcase(**kw):
    c = dict(DEP_BASE); c.update(kw); return c


DEP_CASES = [
    dcase(),
    dcase(earned=2400),
    dcase(earned=1999),
    dcase(earned=2000),
    dcase(financial=1000),
    dcase(financial=1001),
    dcase(financial=1200, earned=1200),
    dcase(property=60000),
    dcase(property=60000, earned=1200),
    dcase(property=60000, earned=1000),
    dcase(property=90000, earned=500),
    dcase(property=90001),
    dcase(business=400),
    dcase(business=400, hasReg=True),
    dcase(business=600),
    dcase(business=600, disabled=True),
    dcase(business=600, disabled=True, hasReg=True),
    dcase(business=400, rental=True),
    dcase(married=True, spouseIncome=2500),
    dcase(married=True, spouseIncome=2000),
    dcase(relation="sibling", age=58),
    dcase(relation="sibling", age=70),
    dcase(relation="sibling", age=25, property=18000),
    dcase(relation="sibling", age=25, property=18001),
    dcase(relation="sibling", age=40, disabled=True),
    dcase(relation="child", age=20, earned=500),
    dcase(relation="parent", property=54000, earned=1500),
]

MOCK_CFG = """window.HEALTH_INSURANCE_CONFIG = {
  siteName: '2027 지역가입자 건강보험료 계산기', publisherName: '건보나침반',
  siteUrl: 'https://koreansumilim.github.io/health-insurance-calc/',
  paidKit: { enabled: true, badge: '보험료 정리하고 한 숨 돌릴 때', title: 'AI 부수익 루트 1분 진단', description: '6문항으로 확인해 보세요.', bullets: [], priceLabel: '', priceNote: '', ctaLabel: '1분 무료 진단 해보기', url: 'https://koreansumilim.github.io/ai-income-finder/', note: '무료 · 회원가입 없음', rel: 'noopener' },
  coupangMidBanner: { enabled: true, kicker: '💡 건강검진·보험료 점검할 때 같이 챙기는 것', title: '지역가입자로 바뀌면 건강검진도 직접 챙겨야 하죠', description: '가정용 혈압계와 체중계처럼 평생 쓰는 건강용품을 미리 준비해 두세요.', ctaLabel: '건강용품 살펴보기', url: 'https://link.coupang.com/a/MOCKGUNBO1', disclosure: '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.' },
  coupangBanner: { enabled: true, badge: '쿠팡 파트너스', title: '건강보험료·노후 준비에 도움 되는 안내서', description: '지역가입자·프리랜서가 먼저 읽어 두면 좋은 안내서', imageUrl: '', ctaLabel: '쿠팡에서 보기', url: 'https://link.coupang.com/a/MOCKGUNBO2', disclosure: '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.' }
};"""


def main():
    started = datetime.now(KST)
    os.makedirs(PREVIEWS, exist_ok=True)
    server, base = start_server()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])

            def fetch(path):
                with urllib.request.urlopen(base + "/" + path, timeout=20) as r:
                    return r.status, r.headers.get("Content-Type", ""), r.read()

            st, ct, html_bytes = fetch("")
            html = html_bytes.decode("utf-8")
            check("static.root", "index.html HTTP 200 text/html", st == 200 and "text/html" in ct and len(html_bytes) > 20000, f"{st} {ct} {len(html_bytes)}b")
            for path, want in [("styles.css", "css"), ("app.js", "javascript"), ("config.js", "javascript"), ("robots.txt", "text/plain"), ("sitemap.xml", "xml")]:
                st, ct, body = fetch(path)
                check("static." + path, f"{path} HTTP 200 ({want})", st == 200 and want in ct, f"{st} {ct} {len(body)}b")
            check("static.nojekyll", ".nojekyll empty file", os.path.exists(os.path.join(ROOT, ".nojekyll")) and os.path.getsize(os.path.join(ROOT, ".nojekyll")) == 0)

            _, _, robots = fetch("robots.txt"); robots = robots.decode()
            check("seo.robots", "robots.txt Allow + Sitemap", "User-agent: *" in robots and "Allow: /" in robots and DEPLOY_URL + "sitemap.xml" in robots)
            _, _, sm = fetch("sitemap.xml"); smx = sm.decode()
            check("seo.sitemap", "sitemap.xml loc = deploy URL · lastmod 2026-12-22", f"<loc>{DEPLOY_URL}</loc>" in smx and "<lastmod>2026-12-22</lastmod>" in smx)

            title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
            check("seo.title", "title: 2027 지역가입자 건강보험료 계산기 · 피부양자 자격 진단 | 건보나침반", all(k in title for k in ["2027", "지역가입자", "건강보험료", "피부양자", "건보나침반"]), title)
            desc = re.search(r'<meta name="description" content="(.*?)"', html, re.S).group(1)
            check("seo.description", "description: 2027·7.19%·0.9994%·211.5원·피부양자 2,000만원/5.4억", all(k in desc for k in ["2027", "7.19%", "0.9994%", "211.5원", "피부양자", "2,000만원", "5.4억"]), f"{len(desc)}자")
            check("seo.canonical", "canonical = deploy URL", f'<link rel="canonical" href="{DEPLOY_URL}">' in html)
            check("seo.og", "OG title/description/url/image/type/locale ko_KR", all(x in html for x in ['property="og:title"', 'property="og:description"', f'property="og:url" content="{DEPLOY_URL}"', f'property="og:image" content="{DEPLOY_URL}previews/og.png"', 'property="og:type" content="website"', 'property="og:locale" content="ko_KR"']))
            check("seo.twitter", "twitter summary_large_image card", 'name="twitter:card" content="summary_large_image"' in html and 'name="twitter:image"' in html)
            check("seo.verify_meta", "google-site-verification meta tag", '<meta name="google-site-verification" content="mgAqCzNkf-Hafx-MFRhesnmiX5JUXHTx2pTtI01GIb0" />' in html)
            check("seo.lang", "html lang=ko + robots index,follow", '<html lang="ko">' in html and 'name="robots" content="index, follow"' in html)

            blocks = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', html, re.S)
            lds = [json.loads(b) for b in blocks]
            faq_ld = next((x for x in lds if x.get("@type") == "FAQPage"), None)
            app_ld = next((x for x in lds if x.get("@type") == "WebApplication"), None)
            check("seo.jsonld.faq", "JSON-LD FAQPage 10문항", faq_ld is not None and len(faq_ld["mainEntity"]) == 10, f"{len(faq_ld['mainEntity']) if faq_ld else 0}")
            check("seo.jsonld.app", "JSON-LD WebApplication + 무료 offer", app_ld is not None and app_ld.get("url") == DEPLOY_URL and app_ld.get("inLanguage") == "ko")
            faq_html = html.split('id="faq"')[1].split("</section>")[0]
            vis_q = re.findall(r"<summary>(.*?)</summary>", faq_html)
            ld_q = [q["name"] for q in faq_ld["mainEntity"]] if faq_ld else []
            check("seo.faq_match", "화면 FAQ 10문항 ↔ JSON-LD 질문 완전 일치", len(vis_q) == 10 and [v.replace("&amp;", "&") for v in vis_q] == ld_q, f"{len(vis_q)} vs {len(ld_q)}")

            # ---------------- desktop ----------------
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
            tracker = ConsoleTracker(base)
            page = ctx.new_page(); tracker.attach(page, "desktop")
            page.goto(base, wait_until="load"); page.wait_for_timeout(300)

            pol = page.evaluate("() => window.HealthInsuranceCalc.POLICY")
            check("policy.constants", "POLICY: 2027 7.19% · 장기요양 0.9994%/13.90% · 211.5원 · 하한 20,160 · 상한 4,591,740",
                  pol["rate"] == 0.0719 and pol["careRate"] == 0.009994 and pol["careRatio"] == 0.139 and pol["careRatio2026"] == 0.1314
                  and pol["pointValue"] == 211.5 and pol["minPremium"] == 20160 and pol["maxPremium"] == 4591740 and pol["standardDate"] == "2026-12-22",
                  f"rate={pol['rate']} care={pol['careRatio']}")
            check("policy.grade_table", "재산등급 60등급 표 길이 60 · 1등급 22점 · 60등급 2,341점 · 경계값 450/778,124",
                  len(pol["gradeThresholds"]) == 60 and len(pol["gradePoints"]) == 60 and pol["gradePoints"][0] == 22 and pol["gradePoints"][59] == 2341
                  and pol["gradeThresholds"][0] == 450 and pol["gradeThresholds"][58] == 778124,
                  f"len={len(pol['gradeThresholds'])} t58={pol['gradeThresholds'][58]} t59={pol['gradeThresholds'][59]}")
            dep_limits = pol["dependent"]
            check("policy.dependent_limits", "피부양자 기준: 소득 2,000 · 재산 5.4억/9억 · 형제 1.8억 · 사업 500만",
                  dep_limits["incomeLimit"] == 2000 and dep_limits["propertyLimit"] == 54000 and dep_limits["propertyMidLimit"] == 90000
                  and dep_limits["propertyMidIncome"] == 1000 and dep_limits["siblingProperty"] == 18000 and dep_limits["businessNoRegLimit"] == 500)
            grades = page.evaluate("() => [[0,450,451,15000,25000,100000,900000].map(x => window.HealthInsuranceCalc.gradeOf(x))]")[0]
            exp_grades = [grade_of(x) for x in [0, 450, 451, 15000, 25000, 100000, 900000]]
            got_grades = [(g["grade"], g["points"]) for g in grades]
            check("policy.grade_eval", "gradeOf(0→0점, 450→1등급22, 451→2등급44, 15000→22등급535, 25000→26등급637, 100000→38등급1001, 900000→60등급2341)",
                  got_grades == exp_grades, f"{got_grades}")

            # engine vs python
            ok_cnt = 0; bad = ""
            for i, c in enumerate(REG_CASES):
                ref = ref_regional(c)
                js = page.evaluate("(c) => window.HealthInsuranceCalc.calcRegional(c)", c)
                same = (js["incomePart"] == ref["incomePart"] and js["propertyPart"] == ref["propertyPart"] and js["health"] == ref["health"]
                        and js["care"] == ref["care"] and js["diff"] == ref["diff"] and js["grade"] == ref["grade"] and js["points"] == ref["points"]
                        and js["total"] == ref["total"] and js["farmCut"] == ref["farmCut"] and abs(js["monthlyIncome"] - ref["monthlyIncome"]) < 0.01
                        and js["financialIncluded"] == ref["financialIncluded"])
                ok_cnt += 1 if same else 0
                if not same:
                    bad = f"case {i}: js={ {k: js[k] for k in ['incomePart','propertyPart','health','care','total','grade','points']} } ref={ref}"
                    check(f"engine.reg.{i}", f"calcRegional case {i}", False, bad + f" case={c}")
            check("engine.reg_cases", f"calcRegional 독립 Python 대조 {len(REG_CASES)}케이스", ok_cnt == len(REG_CASES), f"{ok_cnt}/{len(REG_CASES)} {bad}")

            ok_wp = 0; bad_wp = ""
            for i, c in enumerate(WP_CASES):
                ref = ref_workplace(c)
                js = page.evaluate("(c) => window.HealthInsuranceCalc.calcWorkplace(c)", c)
                same = all(js[k] == ref[k] for k in ["healthTotal", "health", "care", "diff", "employer", "total"])
                ok_wp += 1 if same else 0
                if not same:
                    bad_wp = f"case {i}: js={js} ref={ref}"
            check("engine.wp_cases", f"calcWorkplace 독립 Python 대조 {len(WP_CASES)}케이스", ok_wp == len(WP_CASES), f"{ok_wp}/{len(WP_CASES)} {bad_wp}")

            ok_dep = 0; bad_dep = ""
            for i, c in enumerate(DEP_CASES):
                ref = ref_dep(c)
                js = page.evaluate("(c) => window.HealthInsuranceCalc.evaluateDependent(c)", c)
                same = js["eligible"] == ref["eligible"] and js["incomeSum"] == ref["incomeSum"] and len(js["reasons"]) == ref["reasonCount"]
                ok_dep += 1 if same else 0
                if not same:
                    bad_dep = f"case {i}: js={js['eligible']},{js['incomeSum']},reasons={len(js['reasons'])} ref={ref} case={c}"
                    check(f"engine.dep.{i}", f"evaluateDependent case {i}", False, bad_dep)
            check("engine.dep_cases", f"evaluateDependent 독립 Python 대조 {len(DEP_CASES)}케이스", ok_dep == len(DEP_CASES), f"{ok_dep}/{len(DEP_CASES)} {bad_dep}")

            # default DOM (regional tab)
            check("dom.default_tab", "기본 탭 = 지역가입자 보험료 · 패널 노출", page.get_attribute("#tab-regional", "aria-selected") == "true" and page.locator("#panel-regional").is_visible() and not page.locator("#panel-workplace").is_visible() and not page.locator("#panel-dependent").is_visible())
            check("dom.default_total", "기본값(국민연금 연 1,200만·전세 2억) → 월 지역보험료 40,940원", page.inner_text("#reg-total") == "40,940원", page.inner_text("#reg-total"))
            check("dom.default_parts", "건강보험료 35,950원 · 장기요양 4,990원 · 2026년 대비 +270원", page.inner_text("#reg-health") == "35,950원" and page.inner_text("#reg-care") == "4,990원" and page.inner_text("#reg-diff") == "+270원", f"{page.inner_text('#reg-health')} / {page.inner_text('#reg-care')} / {page.inner_text('#reg-diff')}")
            check("dom.default_sub", "요약: 소득분 35,950원 + 재산분 0원 · 장기요양 4,990원", all(t in page.inner_text("#reg-sub") for t in ["35,950원", "0원", "4,990원"]), page.inner_text("#reg-sub"))
            bd = page.inner_text("#reg-breakdown").replace("\n", " ")
            check("dom.default_breakdown", "내역: 반영 소득 600만원·소득월액 50만원·소득분 35,950원·재산 0원·등급 없음 0점·재산분 0원",
                  all(t in bd for t in ["600만원", "500,000원", "35,950원", "등급 없음 · 0점", "0원", "40,670원"]), bd[:300])
            check("dom.default_note", "기본 안내: 2027년 요율·공단 공개 기준 참고용 모의계산 문구", "참고용 모의계산" in page.inner_text("#reg-note") and "13.90%" in page.inner_text("#reg-note"), page.inner_text("#reg-note"))

            # presets
            page.click('.chip-btn[data-preset="freelancer"]'); page.wait_for_timeout(120)
            check("dom.preset_freelancer", "프리랜서 사업소득 3,600만 → 건강보험료 215,700원 · 장기요양 29,980원 · 합계 245,680원",
                  page.inner_text("#reg-total") == "245,680원" and page.inner_text("#reg-health") == "215,700원" and page.inner_text("#reg-care") == "29,980원" and page.inner_text("#reg-diff") == "+1,640원",
                  f"{page.inner_text('#reg-total')} / {page.inner_text('#reg-health')} / {page.inner_text('#reg-care')} / {page.inner_text('#reg-diff')}")
            page.click('.chip-btn[data-preset="noincome"]'); page.wait_for_timeout(120)
            check("dom.preset_noincome", "무소득·전세 2억 → 하한 20,160원 + 장기요양 2,800원 = 22,960원", page.inner_text("#reg-total") == "22,960원" and page.inner_text("#reg-health") == "20,160원" and page.inner_text("#reg-care") == "2,800원", f"{page.inner_text('#reg-total')} {page.inner_text('#reg-health')} {page.inner_text('#reg-care')}")
            check("dom.min_note", "소득월액 28만원 이하 → 하한 20,160원 안내 문구", "28만원 이하" in page.inner_text("#reg-note") and "20,160원" in page.inner_text("#reg-note"), page.inner_text("#reg-note"))
            page.click('.chip-btn[data-preset="owner"]'); page.wait_for_timeout(120)
            check("dom.preset_owner", "집 과표 2.5억 → 재산 1.5억(22등급 535점) → 재산분 113,150원 · 합계 151,840원",
                  page.inner_text("#reg-grade") == "22등급 · 535점" and page.inner_text("#reg-property-part") == "113,150원" and page.inner_text("#reg-total") == "151,840원" and page.inner_text("#reg-health") == "133,310원",
                  f"{page.inner_text('#reg-grade')} / {page.inner_text('#reg-property-part')} / {page.inner_text('#reg-total')}")

            # farm cut & financial floor & cap & reset
            page.click('.chip-btn[data-preset="freelancer"]'); page.wait_for_timeout(100)
            page.check("#reg-farm"); page.wait_for_timeout(120)
            check("dom.farm_cut", "농어촌 22% 경감 → 245,680원 − 54,040원 = 191,640원", page.inner_text("#reg-total") == "191,640원", page.inner_text("#reg-total"))
            page.uncheck("#reg-farm"); page.wait_for_timeout(80)
            page.fill("#reg-financial", "1000"); page.wait_for_timeout(120)
            check("dom.financial_1000_excluded", "이자·배당 1,000만원 → 합산 제외 → 245,680원 유지", page.inner_text("#reg-total") == "245,680원", page.inner_text("#reg-total"))
            page.fill("#reg-financial", "1001"); page.wait_for_timeout(120)
            check("dom.financial_1001_included", "이자·배당 1,001만원 → 전액 합산 → 313,980원", page.inner_text("#reg-total") == "313,980원" and page.inner_text("#reg-health") == "275,670원", f"{page.inner_text('#reg-total')} / {page.inner_text('#reg-health')}")
            page.fill("#reg-financial", "0"); page.fill("#reg-business", "999999"); page.wait_for_timeout(120)
            check("dom.cap", "소득 10억 → 건강보험료 상한 4,591,740원 · 장기요양 638,250원 · 합계 5,229,990원", page.inner_text("#reg-health") == "4,591,740원" and page.inner_text("#reg-care") == "638,250원" and page.inner_text("#reg-total") == "5,229,990원" and "상한" in page.inner_text("#reg-note"), f"{page.inner_text('#reg-total')} / {page.inner_text('#reg-note')}")
            page.click("#reg-reset"); page.wait_for_timeout(120)
            check("dom.reg_reset", "초기화 → 기본 40,940원 복귀 · 근로·연금 1200", page.inner_text("#reg-total") == "40,940원" and page.input_value("#reg-earned") == "1200")

            # copy result / link
            page.click("#copy-reg"); page.wait_for_timeout(200)
            clip = page.evaluate("() => navigator.clipboard.readText()")
            check("dom.copy_result", "결과 복사 → 월 지역보험료 40,940원·건강보험료·장기요양·소득분/재산분 포함", all(t in clip for t in ["건보나침반", "40,940원", "35,950원", "4,990원", "35,950원"]), clip[:140].replace("\n", " | "))
            hide_toast(page)
            page.fill("#reg-earned", "2400"); page.wait_for_timeout(120)
            page.click("#copy-link"); page.wait_for_timeout(200)
            link_clip = page.evaluate("() => navigator.clipboard.readText()")
            check("dom.copy_link", "링크 복사 → tab=regional·re=2400 포함", "tab=regional" in link_clip and "re=2400" in link_clip, link_clip[-140:])
            hide_toast(page)

            # workplace tab
            page.click("#tab-workplace"); page.wait_for_timeout(150)
            check("dom.wp_tab", "직장가입자 탭 클릭 → 패널 전환", page.locator("#panel-workplace").is_visible() and not page.locator("#panel-regional").is_visible() and page.get_attribute("#tab-workplace", "aria-selected") == "true")
            check("dom.wp_default", "보수월액 300만원 → 본인 122,840원 (건강 107,850 + 장기요양 14,990) · 2026년 대비 +820원",
                  page.inner_text("#wp-total") == "122,840원" and page.inner_text("#wp-health") == "107,850원" and page.inner_text("#wp-care") == "14,990원" and page.inner_text("#wp-diff") == "+820원",
                  f"{page.inner_text('#wp-total')} / {page.inner_text('#wp-health')} / {page.inner_text('#wp-care')} / {page.inner_text('#wp-diff')}")
            check("dom.wp_employer", "회사 부담 동일 122,840원 · 내역에 전체 건보료 215,700원", page.inner_text("#wp-employer") == "122,840원" and "215,700원" in page.inner_text("#wp-breakdown"), page.inner_text("#wp-employer"))
            page.click('.chip-btn[data-pay="500"]'); page.wait_for_timeout(120)
            check("dom.wp_500", "보수월액 500만원 → 204,730원 (건강 179,750 + 장기요양 24,980) · +1,370원", page.inner_text("#wp-total") == "204,730원" and page.inner_text("#wp-health") == "179,750원" and page.inner_text("#wp-care") == "24,980원" and page.inner_text("#wp-diff") == "+1,370원", f"{page.inner_text('#wp-total')} / {page.inner_text('#wp-care')} / {page.inner_text('#wp-diff')}")
            page.click("#wp-reset"); page.wait_for_timeout(100)
            check("dom.wp_reset", "직장가입자 초기화 → 300만원 122,840원", page.inner_text("#wp-total") == "122,840원" and page.input_value("#wp-pay") == "300")

            # dependent tab
            page.click("#tab-dependent"); page.wait_for_timeout(150)
            check("dom.dep_default", "피부양자 기본(소득·재산 0) → 자격 유지 가능 · 요건 충족", page.inner_text("#dep-verdict") == "피부양자 자격 유지 가능" and page.inner_text("#dep-badge") == "요건 충족" and "badge-mint" in page.get_attribute("#dep-badge", "class"), f"{page.inner_text('#dep-verdict')} / {page.inner_text('#dep-badge')}")
            check("dom.dep_ok_reasons", "충족 사유 3건 표시 (소득·사업·재산)", page.locator("#dep-reasons li.is-ok").count() == 3, page.locator("#dep-reasons li").count())
            page.fill("#dep-earned", "2400"); page.wait_for_timeout(120)
            check("dom.dep_income_over", "근로·연금 2,400만원 → 탈락 · 사유에 '2,000만원' · 배지 badge-coral", page.inner_text("#dep-verdict") == "피부양자 탈락 예상" and "2,000만원" in page.inner_text("#dep-reasons") and "badge-coral" in page.get_attribute("#dep-badge", "class"), page.inner_text("#dep-reasons").replace("\n", " | ")[:120])
            page.fill("#dep-earned", "0"); page.fill("#dep-property", "60000"); page.wait_for_timeout(120)
            check("dom.dep_prop_mid_ok", "재산 과표 6억·소득 0 → 5.4억 초과~9억 이하 · 소득 1,000만원 이하 조건 충족 → 유지 가능", page.inner_text("#dep-verdict") == "피부양자 자격 유지 가능" and "5.4억 초과 ~ 9억 이하" in page.inner_text("#dep-detail"), page.inner_text("#dep-detail").replace("\n", " | ")[:140])
            page.fill("#dep-earned", "1200"); page.wait_for_timeout(120)
            check("dom.dep_prop_mid_fail", "같은 재산 구간에서 소득 1,200만원 → 탈락 · 사유 '1,000만원 이하'", page.inner_text("#dep-verdict") == "피부양자 탈락 예상" and "1,000만원 이하" in page.inner_text("#dep-reasons"), page.inner_text("#dep-reasons").replace("\n", " | ")[:140])
            page.fill("#dep-property", "95000"); page.fill("#dep-earned", "0"); page.wait_for_timeout(120)
            check("dom.dep_prop_over9", "재산 과표 9.5억 → 소득 무관 탈락 · 사유 '9억원을 넘어요'", page.inner_text("#dep-verdict") == "피부양자 탈락 예상" and "9억원을 넘어요" in page.inner_text("#dep-reasons"), page.inner_text("#dep-reasons").replace("\n", " | ")[:120])
            page.click("#dep-reset"); page.wait_for_timeout(100)
            page.fill("#dep-business", "400"); page.wait_for_timeout(100)
            check("dom.dep_biz_noreg_ok", "사업자등록 없음 + 사업소득 400만원 → 500만원 예외로 유지 가능", page.inner_text("#dep-verdict") == "피부양자 자격 유지 가능", page.inner_text("#dep-reasons").replace("\n", " | ")[:120])
            page.check("#dep-has-reg"); page.wait_for_timeout(100)
            check("dom.dep_biz_reg_fail", "사업자등록 체크 → 탈락 · 사유 '사업자등록이 있으면'", page.inner_text("#dep-verdict") == "피부양자 탈락 예상" and "사업자등록이 있으면" in page.inner_text("#dep-reasons"), page.inner_text("#dep-reasons").replace("\n", " | ")[:120])
            page.uncheck("#dep-has-reg"); page.check("#dep-rental"); page.wait_for_timeout(100)
            check("dom.dep_rental_fail", "주택임대소득 체크 → 사업소득 500만원 예외 없음 → 탈락", page.inner_text("#dep-verdict") == "피부양자 탈락 예상" and "주택임대소득" in page.inner_text("#dep-reasons"), page.inner_text("#dep-reasons").replace("\n", " | ")[:120])
            page.uncheck("#dep-rental"); page.fill("#dep-business", "600"); page.wait_for_timeout(100)
            check("dom.dep_biz_over500", "사업소득 600만원 → 탈락 · 사유 '500만원을 넘어요'", page.inner_text("#dep-verdict") == "피부양자 탈락 예상" and "500만원을 넘어요" in page.inner_text("#dep-reasons"))
            page.check("#dep-disabled"); page.wait_for_timeout(100)
            check("dom.dep_biz_disabled500", "장애인도 600만원은 예외 초과 → 탈락 유지", page.inner_text("#dep-verdict") == "피부양자 탈락 예상")
            page.click("#dep-reset"); page.wait_for_timeout(100)
            page.select_option("#dep-relation", "sibling"); page.wait_for_timeout(100)
            check("dom.dep_sibling_age", "형제·자매 58세 → 부양요건 미충족 탈락 (만 30세 미만·65세 이상·장애인 아님)", page.inner_text("#dep-verdict") == "피부양자 탈락 예상" and "형제·자매 부양요건" in page.inner_text("#dep-reasons"), page.inner_text("#dep-reasons").replace("\n", " | ")[:140])
            page.fill("#dep-age", "70"); page.wait_for_timeout(100)
            check("dom.dep_sibling_ok", "형제·자매 70세 → 부양요건 충족 · 유지 가능", page.inner_text("#dep-verdict") == "피부양자 자격 유지 가능")
            page.fill("#dep-age", "40"); page.check("#dep-disabled"); page.wait_for_timeout(100)
            check("dom.dep_sibling_disabled_ok", "형제·자매 40세 장애인 → 부양요건 충족 · 유지 가능", page.inner_text("#dep-verdict") == "피부양자 자격 유지 가능")
            page.click("#dep-reset"); page.wait_for_timeout(100)
            page.check("#dep-married"); page.fill("#dep-spouse-income", "2500"); page.wait_for_timeout(120)
            check("dom.dep_spouse_over", "기혼 · 배우자 소득 2,500만원 → 탈락 · 사유 '배우자 소득'", page.inner_text("#dep-verdict") == "피부양자 탈락 예상" and "배우자 소득" in page.inner_text("#dep-reasons"), page.inner_text("#dep-reasons").replace("\n", " | ")[:140])
            page.click("#dep-reset"); page.wait_for_timeout(100)
            page.click("#copy-dep"); page.wait_for_timeout(200)
            clip2 = page.evaluate("() => navigator.clipboard.readText()")
            check("dom.copy_dep", "피부양자 결과 복사 → 판정·소득 합계·재산 구간 포함", "피부양자" in clip2 and "소득 합계" in clip2 and "재산" in clip2, clip2[:120].replace("\n", " | "))
            hide_toast(page)

            # query restore
            page.goto(base + "/?tab=workplace&wp=500", wait_until="load"); page.wait_for_timeout(250)
            check("dom.query_workplace", "쿼리 복원: tab=workplace&wp=500 → 직장가입자 탭 · 204,730원", page.locator("#panel-workplace").is_visible() and page.inner_text("#wp-total") == "204,730원" and page.input_value("#wp-pay") == "500", f"{page.locator('#panel-workplace').is_visible()} / {page.inner_text('#wp-total')}")
            page.goto(base + "/?tab=dependent&de=2400&dp=60000&rel=parent", wait_until="load"); page.wait_for_timeout(250)
            ref_q = ref_dep({"earned": 2400, "property": 60000, "relation": "parent"})
            check("dom.query_dependent", "쿼리 복원: tab=dependent&de=2400 → 피부양자 탈락 · 독립 모델 일치", page.locator("#panel-dependent").is_visible() and (page.inner_text("#dep-verdict") == ("피부양자 탈락 예상" if not ref_q["eligible"] else "피부양자 자격 유지 가능")), f"{page.inner_text('#dep-verdict')} vs ref eligible={ref_q['eligible']}")
            page.goto(base, wait_until="load"); page.wait_for_timeout(250)

            # ---------------- slots default ----------------
            check("slots.paidkit_default", "기본: AI 부수익 진단기 배너 활성 · CTA = ai-income-finder · target _blank rel noopener",
                  page.locator("#paid-kit-card").is_visible() and page.get_attribute("#paid-kit-cta", "href") == AI_FINDER_URL and page.get_attribute("#paid-kit-cta", "target") == "_blank" and page.get_attribute("#paid-kit-cta", "rel") == "noopener",
                  page.get_attribute("#paid-kit-cta", "href"))
            cfg_src = open(os.path.join(ROOT, "config.js"), encoding="utf-8").read()
            cm_m = re.search(r"coupangMidBanner:\s*\{([\s\S]*?)\n  \}", cfg_src)
            cp_m = re.search(r"coupangBanner:\s*\{([\s\S]*?)\n  \}", cfg_src)
            cm_block = cm_m.group(1) if cm_m else ""
            cp_block = cp_m.group(1) if cp_m else ""
            check("config.coupang_mid_ready", "config.js coupangMidBanner: 라이브 활성 · 발급 단축 링크 · 건강 일지 팁 카피 · 공식 대가성 문구",
                  bool(cm_block) and "enabled: true" in cm_block and ("url: '" + LIVE_MID_URL + "'") in cm_block and ("disclosure: '" + OFFICIAL_DISCLOSURE + "'") in cm_block and "kicker:" in cm_block and "title:" in cm_block and "ctaLabel:" in cm_block and "건강 일지" in cm_block)
            check("config.coupang_bottom_ready", "config.js coupangBanner: 라이브 활성 · 발급 단축 링크 · 공식 대가성 문구",
                  bool(cp_block) and "enabled: true" in cp_block and ("url: '" + LIVE_BOTTOM_URL + "'") in cp_block and ("disclosure: '" + OFFICIAL_DISCLOSURE + "'") in cp_block)
            eg_m = re.search(r"ebookGuide:\s*\{([\s\S]*?)\n  \}", cfg_src)
            eg_block = eg_m.group(1) if eg_m else ""
            check("config.ebook_guide_active", "config.js ebookGuide 라이브 활성(enabled:true) + 2팀 전자책 제목·가격·링크·CTA·noopener(비스폰서)",
                  bool(eg_block) and "enabled: true" in eg_block
                  and ("title: '" + EBOOK_GUIDE_TITLE + "'") in eg_block
                  and ("price: '" + EBOOK_GUIDE_PRICE + "'") in eg_block
                  and ("url: '" + EBOOK_GUIDE_URL + "'") in eg_block
                  and ("ctaLabel: '" + EBOOK_GUIDE_CTA + "'") in eg_block
                  and "rel: 'noopener'" in eg_block and "sponsored" not in eg_block
                  and "disclosure:" not in eg_block,
                  "ebookGuide → " + EBOOK_GUIDE_URL)
            check("slots.live_active", "기본: 쿠팡 중간·하단 슬롯 활성 · 발급 단축 링크 2건 · rel noopener sponsored · 공식 문구",
                  page.get_attribute("#coupang-mid-slot", "data-slot-state") == "active" and page.locator("#coupang-mid-card").is_visible()
                  and page.get_attribute("#coupang-mid-card", "href") == LIVE_MID_URL and page.get_attribute("#coupang-mid-card", "rel") == "noopener sponsored"
                  and "건강 일지" in page.inner_text("#coupang-mid-card") and page.inner_text("#coupang-mid-disclosure").strip() == OFFICIAL_DISCLOSURE
                  and page.get_attribute("#coupang-banner-slot", "data-slot-state") == "active" and page.locator("#coupang-banner").is_visible()
                  and page.get_attribute("#coupang-cta", "href") == LIVE_BOTTOM_URL and page.get_attribute("#coupang-cta", "rel") == "noopener sponsored"
                  and page.inner_text("#coupang-disclosure").strip() == OFFICIAL_DISCLOSURE)
            eg = page.evaluate("""() => {
              const q=(s)=>document.querySelector(s);
              const el=q('#ebook-guide-card');
              const r=el?el.getBoundingClientRect():null;
              const mid=q('#coupang-mid-card'); const mr=mid?mid.getBoundingClientRect():null;
              const guide=q('#guide'); const gr=guide?guide.getBoundingClientRect():null;
              const cont=q('#calc .container'); const cr=cont?cont.getBoundingClientRect():null;
              return {
                state: q('#ebook-guide-slot') ? q('#ebook-guide-slot').getAttribute('data-slot-state') : '',
                hidden: q('#ebook-guide-slot') ? q('#ebook-guide-slot').hidden : true,
                tag: el ? el.tagName : '',
                kicker: el && q('.book-guide-kicker') ? q('.book-guide-kicker').textContent : '',
                title: q('#ebook-guide-title') ? q('#ebook-guide-title').textContent : '',
                desc: el && q('.book-guide-desc') ? q('.book-guide-desc').textContent : '',
                points: Array.from(document.querySelectorAll('#ebook-guide-card .book-guide-points li')).map(x => x.textContent),
                price: el && q('.book-guide-price') ? q('.book-guide-price').textContent : '',
                note: el && q('.book-guide-note') ? q('.book-guide-note').textContent : '',
                cta: q('#ebook-guide-cta') ? q('#ebook-guide-cta').textContent.trim() : '',
                href: q('#ebook-guide-cta') ? q('#ebook-guide-cta').getAttribute('href') : '',
                target: q('#ebook-guide-cta') ? q('#ebook-guide-cta').getAttribute('target') : '',
                rel: q('#ebook-guide-cta') ? q('#ebook-guide-cta').getAttribute('rel') : '',
                text: el ? el.textContent : '',
                rect: r ? {top: Math.round(r.top + window.scrollY), bottom: Math.round(r.bottom + window.scrollY), x: Math.round(r.x), w: Math.round(r.width), h: Math.round(r.height)} : null,
                midBottom: mr ? Math.round(mr.bottom + window.scrollY) : null,
                guideTop: gr ? Math.round(gr.top + window.scrollY) : null,
                contX: cr ? Math.round(cr.x) : null, contW: cr ? Math.round(cr.width) : null
              };
            }""")
            check("slots.ebook_guide_active", "기본 상태에서 ebookGuide(2팀 전자책) 활성: 카드형<article> · 지정 kicker·제목·가격·구성칩·CTA · 새 창 noopener(비스폰서) · 쿠팡 파트너스 문구 없음",
                  eg["hidden"] is False and eg["state"] == "active" and eg["tag"] == "ARTICLE"
                  and eg["kicker"] == "함께 보면 좋은 실전 가이드"
                  and eg["title"] == EBOOK_GUIDE_TITLE and len(eg["desc"]) > 40
                  and len(eg["points"]) == 3 and all(len(p) > 3 for p in eg["points"])
                  and eg["price"] == EBOOK_GUIDE_PRICE and "크몽" in eg["note"]
                  and eg["cta"] == EBOOK_GUIDE_CTA and eg["href"] == EBOOK_GUIDE_URL
                  and eg["target"] == "_blank" and eg["rel"] == "noopener"
                  and "쿠팡 파트너스" not in eg["text"],
                  f"{eg['title']} · {eg['href']} · {eg['rel']}")
            check("slots.ebook_guide_position", "전자책 가이드 카드는 중간 쿠팡 카드 아래·기준 가이드 섹션(#guide) 위 · 계산기 컨테이너와 같은 폭",
                  eg["rect"] and eg["midBottom"] is not None and eg["guideTop"] is not None
                  and eg["rect"]["top"] >= eg["midBottom"] - 1
                  and eg["rect"]["bottom"] <= eg["guideTop"]
                  and eg["rect"]["x"] == eg["contX"] and eg["rect"]["w"] == eg["contW"]
                  and eg["rect"]["h"] > 120,
                  f"mid bottom={eg['midBottom']} / ebook top={eg['rect']['top'] if eg['rect'] else None} / guide top={eg['guideTop']}")

            # ---------------- layout desktop ----------------
            def layout_checks(pg, label, expected_w):
                ov = overflow_info(pg)
                metrics[label + "_landing"] = ov
                check(f"layout.{label}.landing", f"{label} 초기 화면 가로 스크롤 0 ({expected_w}px)", ov["docScrollWidth"] <= expected_w and ov["innerWidth"] == expected_w and not ov["offenders"], f"scrollWidth={ov['docScrollWidth']} / inner={ov['innerWidth']} / 넘침={len(ov['offenders'])}")
                pg.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
                pg.wait_for_timeout(100)
                ov2 = overflow_info(pg)
                check(f"layout.{label}.faq_open", f"{label} FAQ 모두 펼침 가로 스크롤 0", ov2["docScrollWidth"] <= expected_w and not ov2["offenders"], f"scrollWidth={ov2['docScrollWidth']} / 넘침={len(ov2['offenders'])}")
                pg.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = false)")

            page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(100)
            layout_checks(page, "desktop", 1280)
            page.screenshot(path=os.path.join(PREVIEWS, "landing.png"))
            page.locator("#reg-result-card").screenshot(path=os.path.join(PREVIEWS, "result.png"))
            page.click("#tab-workplace"); page.wait_for_timeout(120)
            page.locator("#wp-result-card").screenshot(path=os.path.join(PREVIEWS, "result_workplace.png"))
            page.click("#tab-dependent"); page.wait_for_timeout(120)
            page.locator("#dep-result-card").screenshot(path=os.path.join(PREVIEWS, "result_dependent.png"))
            page.click("#tab-regional"); page.wait_for_timeout(100)

            # ---------------- mobile ----------------
            mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            mtracker = ConsoleTracker(base)
            mp = mctx.new_page(); mtracker.attach(mp, "mobile")
            mp.goto(base, wait_until="load"); mp.wait_for_timeout(250)
            static_header(mp, True)
            layout_checks(mp, "mobile", 390)
            check("layout.mobile.best", "모바일 기본 결과 40,940원", mp.inner_text("#reg-total") == "40,940원")
            mob_eg = mp.evaluate("""() => {
              const a = document.querySelector('#ebook-guide-card');
              if (!a) return null;
              const r = a.getBoundingClientRect();
              return {w: Math.round(r.width), h: Math.round(r.height), href: document.getElementById('ebook-guide-cta').getAttribute('href'), overflow: document.documentElement.scrollWidth};
            }""")
            check("slots.mobile_ebook_guide", "모바일 390px: 전자책 가이드 카드 노출(폭 390px 이내 · 링크 유지 · 가로 스크롤 0)",
                  mob_eg and mob_eg["w"] <= 390 and mob_eg["h"] > 200
                  and mob_eg["href"] == EBOOK_GUIDE_URL and mob_eg["overflow"] <= 390,
                  mob_eg)
            mp.screenshot(path=os.path.join(PREVIEWS, "mobile_landing.png"))
            mp.locator("#reg-result-card").scroll_into_view_if_needed(); mp.wait_for_timeout(120)
            mp.screenshot(path=os.path.join(PREVIEWS, "mobile_result.png"))
            ov_after = overflow_info(mp)
            check("layout.mobile.result_overflow", "모바일 결과 카드 후 가로 스크롤 0", ov_after["docScrollWidth"] <= 390 and not ov_after["offenders"], f"scrollWidth={ov_after['docScrollWidth']} / 넘침={len(ov_after['offenders'])}")
            pill_h = mp.locator("#tab-regional").bounding_box()["height"]
            btn_h = mp.locator("#reg-submit").bounding_box()["height"]
            check("layout.mobile.tap_target", "모바일 탭·계산 버튼 높이 44px 이상", pill_h >= 44 and btn_h >= 44, f"pill {pill_h:.0f}px btn {btn_h:.0f}px")
            mp.click("#tab-workplace"); mp.wait_for_timeout(100)
            ov_w = overflow_info(mp)
            mp.click("#tab-dependent"); mp.wait_for_timeout(100)
            ov_d = overflow_info(mp)
            check("layout.mobile.tabs", "모바일 3개 탭 전환 후 가로 스크롤 0", ov_w["docScrollWidth"] <= 390 and not ov_w["offenders"] and ov_d["docScrollWidth"] <= 390 and not ov_d["offenders"], f"wp={len(ov_w['offenders'])} dep={len(ov_d['offenders'])}")

            # ---------------- slots mock-enabled (mid + bottom) ----------------
            cctx = browser.new_context(viewport={"width": 1280, "height": 900})
            ctracker = ConsoleTracker(base)
            cp = cctx.new_page(); ctracker.attach(cp, "slots")
            cp.route("**/config.js", lambda route: route.fulfill(status=200, content_type="application/javascript", body=MOCK_CFG))
            cp.goto(base, wait_until="load"); cp.wait_for_timeout(300)
            static_header(cp, True)
            check("slots.mock_mid_visible_first_load", "중간 쿠팡 팁 카드: 첫 로드부터 상시 노출(계산·입력 전) · 활성 상태", cp.locator("#coupang-mid-card").is_visible() and cp.get_attribute("#coupang-mid-slot", "data-slot-state") == "active")
            check("slots.mock_mid_link", "중간 카드 전체가 단축 URL 링크 · target _blank · rel noopener sponsored", cp.get_attribute("#coupang-mid-card", "href") == MOCK_MID_URL and cp.get_attribute("#coupang-mid-card", "target") == "_blank" and cp.get_attribute("#coupang-mid-card", "rel") == "noopener sponsored")
            check("slots.mock_mid_copy", "중간 카드: kicker·title·desc·CTA·쿠팡 파트너스 표기", all(t in cp.inner_text("#coupang-mid-card") for t in ["💡 건강검진·보험료 점검할 때 같이 챙기는 것", "지역가입자로 바뀌면", "건강용품 살펴보기", "쿠팡 파트너스"]))
            mid_disc_size = cp.evaluate("() => getComputedStyle(document.querySelector('#coupang-mid-disclosure')).fontSize")
            check("slots.mock_mid_disclosure", "대가성 문구 공식 원문 그대로 + 11px 회색 캡션", cp.inner_text("#coupang-mid-disclosure").strip() == OFFICIAL_DISCLOSURE and mid_disc_size == "11px", f"{mid_disc_size}")
            card_box = cp.locator(".calc-card").bounding_box()
            mid_box = cp.locator("#coupang-mid-card").bounding_box()
            kit_box = cp.locator("#paid-kit-card").bounding_box()
            bot_box = cp.locator("#coupang-banner").bounding_box()
            check("slots.mock_mid_position", "중간 카드가 계산기 카드 바로 아래(첫 화면 동선) · 결과 카드와 겹치지 않음", mid_box and card_box and mid_box["y"] >= card_box["y"] + card_box["height"] - 1 and mid_box["y"] < 1650, f"card bottom={card_box['y'] + card_box['height']:.0f} mid y={mid_box['y']:.0f}")
            check("slots.mock_bottom_link", "하단 쿠팡 배너: 활성 · 단축 URL · rel noopener sponsored · 공식 대가성 문구", cp.locator("#coupang-banner").is_visible() and cp.get_attribute("#coupang-cta", "href") == MOCK_BOTTOM_URL and cp.get_attribute("#coupang-cta", "rel") == "noopener sponsored" and cp.inner_text("#coupang-disclosure").strip() == OFFICIAL_DISCLOSURE)
            check("slots.mock_stack", "결과 하단: AI 진단기 배너(위) → 쿠팡 배너(아래) 위아래 스택 · 겹침 없음", kit_box and bot_box and kit_box["y"] + kit_box["height"] <= bot_box["y"] + 1 and kit_box["y"] < bot_box["y"], f"kit y={kit_box['y']:.0f} h={kit_box['height']:.0f} / coupang y={bot_box['y']:.0f}")
            check("slots.mock_order", "순서: 중간 카드 → 진단기 배너 → 하단 쿠팡 배너", mid_box["y"] < kit_box["y"] < bot_box["y"])
            ov_cp = overflow_info(cp)
            check("slots.mock_overflow", "배너 3종 활성 상태 데스크톱 가로 스크롤 0", ov_cp["docScrollWidth"] <= 1280 and not ov_cp["offenders"], f"scrollWidth={ov_cp['docScrollWidth']} / 넘침={len(ov_cp['offenders'])}")
            cp.locator("#coupang-mid-slot").screenshot(path=os.path.join(PREVIEWS, "coupang_mid_card.png"))
            cp.evaluate("() => window.scrollTo(0, document.body.scrollHeight)"); cp.wait_for_timeout(150)
            cp.locator(".slot-stack").screenshot(path=os.path.join(PREVIEWS, "slots_stacked.png"))

            cmctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            cmtracker = ConsoleTracker(base)
            cmp_ = cmctx.new_page(); cmtracker.attach(cmp_, "slots_mobile")
            cmp_.route("**/config.js", lambda route: route.fulfill(status=200, content_type="application/javascript", body=MOCK_CFG))
            cmp_.goto(base, wait_until="load"); cmp_.wait_for_timeout(250)
            static_header(cmp_, True)
            ov_cm = overflow_info(cmp_)
            check("slots.mock_mobile", "모바일: 중간 카드 첫 로드부터 노출 · 가로 스크롤 0", cmp_.locator("#coupang-mid-card").is_visible() and ov_cm["docScrollWidth"] <= 390 and not ov_cm["offenders"], f"scrollWidth={ov_cm['docScrollWidth']} / 넘침={len(ov_cm['offenders'])}")
            check("slots.custom_config_ebook_off", "ebookGuide 미설정 시 전자책 가이드 슬롯은 숨겨짐(slot-state=off)",
                  cp.get_attribute("#ebook-guide-slot", "data-slot-state") == "off" and cp.locator("#ebook-guide-slot").is_hidden() and cp.inner_html("#ebook-guide-slot") == "",
                  f"state={cp.get_attribute('#ebook-guide-slot', 'data-slot-state')}")
            cmctx.close(); cctx.close()

            # ---------------- runtime ----------------
            all_console = tracker.console_errors + mtracker.console_errors + ctracker.console_errors + cmtracker.console_errors
            all_pageerr = tracker.page_errors + mtracker.page_errors + ctracker.page_errors + cmtracker.page_errors
            all_ext = tracker.external_requests + mtracker.external_requests + ctracker.external_requests + cmtracker.external_requests
            all_fail = tracker.failed_requests + mtracker.failed_requests + ctracker.failed_requests + cmtracker.failed_requests
            metrics.update({"console_errors": all_console, "page_errors": all_pageerr, "external_requests": all_ext, "failed_requests": all_fail})
            check("runtime.console", "콘솔 에러 0", len(all_console) == 0, str(all_console[:5]))
            check("runtime.pageerror", "페이지 예외 0", len(all_pageerr) == 0, str(all_pageerr[:5]))
            check("runtime.external", "외부 네트워크 요청 0", len(all_ext) == 0, str(all_ext[:5]))
            check("runtime.failed", "리소스 로드 실패 0", len(all_fail) == 0, str(all_fail[:5]))

            og_path = os.path.join(PREVIEWS, "og.png")
            make_og_image(browser, og_path)
            check("preview.og", "OG 이미지 previews/og.png 생성 (1200×630)", os.path.exists(og_path) and os.path.getsize(og_path) > 8000, f"{os.path.getsize(og_path)}b")

            mctx.close(); ctx.close(); browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except Exception:
            server.kill()

    passed = sum(1 for r in results if r["ok"])
    failed = len(results) - passed
    finished = datetime.now(KST)
    report = {"generated_at": finished.isoformat(), "today": TODAY, "deploy_url": DEPLOY_URL, "passed": passed, "failed": failed, "total": len(results), "metrics": metrics, "results": results}
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("\n" + "=" * 70)
    print(f"결과: {passed} / {len(results)} 통과 · 실패 {failed} · 소요 {(finished - started).total_seconds():.1f}s")
    if failed:
        print("실패 목록:")
        for r in results:
            if not r["ok"]:
                print(f" - {r['id']}: {r['name']} :: {r['detail']}")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
