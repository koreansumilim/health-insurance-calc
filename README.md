# 건보나침반 — 2027 지역가입자 건강보험료 계산기 & 피부양자 자격 진단

- 라이브: https://koreansumilim.github.io/health-insurance-calc/
- 영문 슬러그: `health-insurance-calc`
- 2026-12-22 배포 · 2027년 1월분 기준

## 기능

1. **① 지역가입자 보험료** — 근로·연금(50%) / 사업·기타(100%) / 이자·배당(1,000만원 초과 시 전액) 소득과
   재산세 과세표준·전월세 평가[(보증금 + 월세×40)×30% − 1억 공제]를 넣고 월 건강보험료·장기요양보험료를 계산.
   - 2027년 건강보험료율 7.19% 동결 · 장기요양보험료율 0.9994%(건보료의 13.90%) · 재산 점수당 211.5원
   - 재산 60등급 점수표(국민건강보험법 시행령 별표 4) 내장, 소득월액 28만원 이하 하한 20,160원,
     월 상한 4,591,740원(보건복지부고시 제2025-222호 · 2026년 고시, 2027년 고시 전)
   - 빠른 예시 4종(퇴직·프리랜서·무소득·집 과표) · 농어촌 22% 경감 옵션 · 2026년(13.14%) 대비 증가액
2. **② 직장가입자 비교** — 보수월액 → 근로자 3.595% + 장기요양 13.90%, 회사 부담 동일 금액. 2026년 대비 증가액.
3. **③ 피부양자 자격 진단** — 소득 합계 연 2,000만원, 사업소득(등록 0원/미등록 등 500만원), 재산 과세표준
   5.4억(5.4~9억은 소득 1,000만원 이하)·9억 초과 탈락, 형제·자매 1.8억 및 부양요건을 자가진단.

## 화면 구성

- 레이아웃: **필 탭형 3모드 워크스페이스** (지역가입자 / 직장가입자 / 피부양자)
- 팔레트: 크림 · 민트 · 버터 · 코랄 · 라일락
- 배너 슬롯(한국어 웹툴 규칙):
  - 결과 하단 `paidKit` → `https://koreansumilim.github.io/ai-income-finder/` (`enabled: true`)
  - 계산기 카드 아래 `coupangMidBanner`(에디터 추천 팁 카드, 11px 회색 대가성 캡션) — **현재 `enabled: false`, url 대기 (1팀 단축 링크 발급 대기)**
  - 하단 `coupangBanner` — **현재 `enabled: false`, url 대기**
- SEO: title/description/keywords, canonical, OG/Twitter, JSON-LD FAQPage(10)·WebApplication,
  `google-site-verification`, `robots.txt`, `sitemap.xml`

## 파일 구조

```
index.html   · 정적 페이지 (FAQ/가이드/출처/면책 포함)
styles.css   · 크림 파스텔 필 탭 스타일
app.js       · POLICY(2027 기준) · calcRegional / calcWorkplace / evaluateDependent · 슬롯 렌더
config.js    · 배너·링크 설정 (빌드 없음)
tests/verify.py · 로컬 Playwright 검증 (93/93)
previews/    · og.png 및 화면 캡처
```

## 검증

```bash
python3 tests/verify.py   # 93/93 통과 (2026-12-22)
```

## 배너 켜기 (1팀 링크 수령 후)

`config.js`의 `coupangMidBanner.url` / `coupangBanner.url`에 단축 링크를 넣고 `enabled: true`로 바꾼 뒤 커밋·푸시.

## 기준 출처

- 국민건강보험공단 피부양자 자격 인정기준: https://www.nhis.or.kr/nhis/policy/wbhada07400m01.do
- 국민건강보험공단 지역가입자 부과체계·재산등급별 점수: https://www.nhis.or.kr/nhis/policy/wbhada07910p01.do
- 국민건강보험공단 지역보험료 모의계산: https://www.nhis.or.kr/nhis/minwon/retrieveLocalCalcView.do
- 보건복지부 2027년 건강보험료율 7.19% 동결(2026-09-08)·장기요양 0.9994%(2026-10-30)
- 연합뉴스: https://www.yna.co.kr/view/AKR20260908089851530
- 국가법령정보센터 국민건강보험법 시행령 제44조·별표 4 / 시행규칙 제44조
