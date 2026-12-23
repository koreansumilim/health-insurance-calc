/* ==========================================================================
   건보나침반 — 2027 지역가입자 건강보험료 & 피부양자 자격 진단
   계산 로직 + UI
   --------------------------------------------------------------------------
   기준일: 2026-12-22
   - 2027년 건강보험료율 7.19% (2026.9.8. 제15차 건정심 동결)
   - 2027년 장기요양보험료율 0.9994% → 건강보험료 대비 13.90%
     (2026.10.30. 제5차 장기요양위원회 · 2026: 0.9448% / 13.14%)
   - 지역가입자 재산보험료 부과점수당 금액 211.5원 (동결)
   - 재산 기본공제 1억원 · 전월세 평가 (보증금 + 월세×40) × 30%
   - 소득 반영: 근로·연금 50%, 사업·기타·이자·배당 100%
     (이자·배당 합계 1,000만원 이하 합산 제외, 초과 시 전액)
   - 소득월액 28만원 이하 → 소득분 하한 20,160원
   - 월 보험료 하한 20,160원 / 상한 4,591,740원
     (보건복지부고시 제2025-222호 · 2026년 기준, 2027년 고시 전)
   - 피부양자: 소득 합계 연 2,000만원 · 사업소득(등록 0원/미등록 등 500만원)
     · 재산세 과세표준 5.4억(5.4~9억은 소득 1,000만원 이하) · 형제자매 1.8억
   ※ 금액 단위는 만원(원화 표기 시 ×10,000)입니다.
   ========================================================================== */
(function () {
  'use strict';

  var CFG = window.HEALTH_INSURANCE_CONFIG || {};

  var POLICY = {
    standardDate: '2026-12-22',
    year: 2027,
    rate: 0.0719,
    careRate: 0.009994,
    careRatio: 0.1390,
    careRatio2026: 0.1314,
    pointValue: 211.5,
    minPremium: 20160,
    maxPremium: 4591740,
    minIncomeMonthly: 280000,
    basicDeduction: 10000,
    rentRate: 0.30,
    rentMonths: 40,
    farmCut: 0.22,
    financialExempt: 1000,
    dependent: {
      incomeLimit: 2000,
      businessNoRegLimit: 500,
      propertyLimit: 54000,
      propertyMidLimit: 90000,
      propertyMidIncome: 1000,
      siblingProperty: 18000,
      spouseIncomeLimit: 2000
    },
    /* 재산등급별 점수 (국민건강보험법 시행령 별표 4) — 상한(만원), 점수 */
    gradeThresholds: [
      450, 900, 1350, 1800, 2250, 2700, 3150, 3600, 4050, 4500,
      5020, 5590, 6220, 6930, 7710, 8590, 9570, 10700, 11900, 13300,
      14800, 16400, 18300, 20400, 22700, 25300, 28100, 31300, 34900, 38800,
      43200, 48100, 53600, 59700, 66500, 74000, 82400, 91800, 103000, 114000,
      127000, 142000, 158000, 176000, 196000, 218000, 242000, 270000, 300000, 330000,
      363000, 399300, 439230, 483153, 531468, 584615, 643077, 707385, 778124, Infinity
    ],
    gradePoints: [
      22, 44, 66, 97, 122, 146, 171, 195, 219, 244,
      268, 294, 320, 344, 365, 386, 412, 439, 465, 490,
      516, 535, 559, 586, 611, 637, 659, 681, 706, 731,
      757, 785, 812, 841, 881, 921, 961, 1001, 1041, 1091,
      1141, 1191, 1241, 1291, 1341, 1391, 1451, 1511, 1571, 1641,
      1711, 1781, 1851, 1921, 1991, 2061, 2131, 2201, 2271, 2341
    ],
    standardDisclosure: '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.'
  };

  /* ------------------------------------------------------------------ *
   *  유틸
   * ------------------------------------------------------------------ */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function numOf(v) {
    var n = Number(String(v == null ? '' : v).replace(/[^0-9.\-]/g, ''));
    return isFinite(n) ? n : 0;
  }
  function clamp(v, min, max) { v = Number(v); if (!isFinite(v)) return min; return Math.max(min, Math.min(max, v)); }
  function floor10(x) { return Math.floor(x / 10 + 1e-9) * 10; }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function fmtWon(n) { return Math.round(Number(n) || 0).toLocaleString('ko-KR') + '원'; }
  function fmtMan(n) {
    n = Math.round(Number(n) || 0);
    var eok = Math.floor(n / 10000), man = n % 10000;
    if (eok > 0 && man > 0) return eok + '억 ' + man.toLocaleString('ko-KR') + '만원';
    if (eok > 0) return eok + '억원';
    return man.toLocaleString('ko-KR') + '만원';
  }

  /* ------------------------------------------------------------------ *
   *  순수 계산 로직
   * ------------------------------------------------------------------ */
  function gradeOf(netMan) {
    if (!(netMan > 0)) return { grade: 0, points: 0 };
    for (var i = 0; i < POLICY.gradeThresholds.length; i++) {
      if (netMan <= POLICY.gradeThresholds[i]) return { grade: i + 1, points: POLICY.gradePoints[i] };
    }
    return { grade: 60, points: POLICY.gradePoints[59] };
  }

  function calcRegional(raw) {
    raw = raw || {};
    var earned = Math.max(0, numOf(raw.earned));
    var business = Math.max(0, numOf(raw.business));
    var financial = Math.max(0, numOf(raw.financial));
    var property = Math.max(0, numOf(raw.property));
    var deposit = Math.max(0, numOf(raw.deposit));
    var rent = Math.max(0, numOf(raw.rent));
    var renter = raw.renter !== false;
    var farm = !!raw.farm;

    var financialIncluded = financial > POLICY.financialExempt ? financial : 0;
    var annualReflected = business + financialIncluded + earned * 0.5; // 만원
    var monthlyIncome = annualReflected * 10000 / 12;                    // 원
    var incomePart = monthlyIncome <= POLICY.minIncomeMonthly
      ? POLICY.minPremium
      : floor10(monthlyIncome * POLICY.rate);

    var rentEval = renter ? (deposit + rent * POLICY.rentMonths) * POLICY.rentRate : 0;
    var propertyNet = property + rentEval - POLICY.basicDeduction;
    var g = gradeOf(propertyNet);
    var propertyPart = floor10(g.points * POLICY.pointValue);

    var health = incomePart + propertyPart;
    if (health < POLICY.minPremium) health = POLICY.minPremium;
    if (health > POLICY.maxPremium) health = POLICY.maxPremium;

    var care = floor10(health * POLICY.careRatio);
    var care2026 = floor10(health * POLICY.careRatio2026);
    var total = health + care;
    var total2026 = health + care2026;
    var farmCut = 0;
    if (farm) farmCut = floor10(health * POLICY.farmCut) + floor10(care * POLICY.farmCut);

    return {
      input: { earned: earned, business: business, financial: financial, property: property, deposit: deposit, rent: rent, renter: renter, farm: farm },
      annualReflected: annualReflected,
      monthlyIncome: monthlyIncome,
      financialIncluded: financialIncluded,
      incomePart: incomePart,
      rentEval: rentEval,
      propertyNet: propertyNet,
      grade: g.grade,
      points: g.points,
      propertyPart: propertyPart,
      health: health,
      care: care,
      care2026: care2026,
      grossTotal: total,
      total: total - farmCut,
      total2026: total2026,
      diff: care - care2026,
      farmCut: farmCut,
      payTotal: total - farmCut,
      atMin: monthlyIncome <= POLICY.minIncomeMonthly,
      atMax: health >= POLICY.maxPremium
    };
  }

  function calcWorkplace(raw) {
    raw = raw || {};
    var payMan = Math.max(0, numOf(raw.pay));
    var payWon = payMan * 10000;
    var healthTotal = floor10(payWon * POLICY.rate);
    var employeeHealth = floor10(healthTotal / 2);
    var care = floor10(employeeHealth * POLICY.careRatio);
    var care2026 = floor10(employeeHealth * POLICY.careRatio2026);
    return {
      input: { pay: payMan },
      payWon: payWon,
      healthTotal: healthTotal,
      health: employeeHealth,
      care: care,
      care2026: care2026,
      employer: employeeHealth + care,
      total: employeeHealth + care,
      diff: care - care2026
    };
  }

  function evaluateDependent(raw) {
    raw = raw || {};
    var relation = raw.relation || 'spouse';
    var age = Math.round(clamp(numOf(raw.age), 0, 120));
    var earned = Math.max(0, numOf(raw.earned));
    var business = Math.max(0, numOf(raw.business));
    var financial = Math.max(0, numOf(raw.financial));
    var hasReg = !!raw.hasReg;
    var rental = !!raw.rental;
    var disabled = !!raw.disabled;
    var married = !!raw.married;
    var spouseIncome = Math.max(0, numOf(raw.spouseIncome));
    var property = Math.max(0, numOf(raw.property));
    var D = POLICY.dependent;

    var financialIncluded = financial > POLICY.financialExempt ? financial : 0;
    // 피부양자 판정: 금융소득(이자·배당) 합계 1,000만원 이하 합산 제외(시행규칙 제44조 단서 — 실무·다수 해설)
    var incomeSum = earned + business + financialIncluded;
    var reasons = [];

    /* 1) 사업소득 요건 */
    if (business > 0) {
      if (hasReg) {
        reasons.push('사업자등록이 있으면 사업소득이 0원이어야 해요 (현재 ' + fmtMan(business) + ')');
      } else if (rental) {
        reasons.push('주택임대소득이 있으면 사업소득 500만원 예외가 적용되지 않아요');
      } else if (business > D.businessNoRegLimit) {
        reasons.push('사업소득이 연 500만원을 넘어요 (현재 ' + fmtMan(business) + ')');
      }
    }
    /* 2) 소득 요건 */
    if (incomeSum > D.incomeLimit) {
      reasons.push('소득 합계가 연 2,000만원을 넘어요 (현재 ' + fmtMan(incomeSum) + ')');
    }
    if (married && spouseIncome > D.spouseIncomeLimit) {
      reasons.push('배우자 소득이 연 2,000만원을 넘어요 (현재 ' + fmtMan(spouseIncome) + ')');
    }
    /* 3) 재산 요건 */
    var propertyZone;
    if (relation === 'sibling') {
      if (property > D.siblingProperty) reasons.push('형제·자매는 재산세 과세표준 1억 8,000만원 이하여야 해요 (현재 ' + fmtMan(property) + ')');
      if (!(age < 30 || age >= 65 || disabled)) reasons.push('형제·자매 부양요건 미충족 — 만 30세 미만·65세 이상·장애인 등이어야 해요');
      propertyZone = property <= D.siblingProperty ? '형제·자매 재산 기준(1.8억 이하) 충족' : '형제·자매 재산 기준 초과';
    } else {
      if (property > D.propertyMidLimit) {
        reasons.push('재산세 과세표준이 9억원을 넘어요 (현재 ' + fmtMan(property) + ')');
        propertyZone = '9억원 초과 — 소득과 관계없이 탈락';
      } else if (property > D.propertyLimit) {
        if (incomeSum > D.propertyMidIncome) {
          reasons.push('재산 과표가 5.4억원을 넘는 구간에서는 연 소득이 1,000만원 이하여야 해요 (현재 ' + fmtMan(incomeSum) + ')');
          propertyZone = '5.4억 초과 ~ 9억 이하 — 소득 1,000만원 이하 조건 미충족';
        } else {
          propertyZone = '5.4억 초과 ~ 9억 이하 — 소득 1,000만원 이하 조건 충족';
        }
      } else {
        propertyZone = '5.4억원 이하 — 재산 요건 충족';
      }
    }

    return {
      input: { relation: relation, age: age, earned: earned, business: business, financial: financial, hasReg: hasReg, rental: rental, disabled: disabled, married: married, spouseIncome: spouseIncome, property: property },
      incomeSum: incomeSum,
      financialIncluded: financialIncluded,
      propertyZone: propertyZone,
      eligible: reasons.length === 0,
      reasons: reasons
    };
  }

  /* ------------------------------------------------------------------ *
   *  DOM
   * ------------------------------------------------------------------ */
  var activeTab = 'regional';

  function radioVal(name) { var el = document.querySelector('input[name="' + name + '"]'); return el ? el.value : ''; }

  function readRegional() {
    return {
      earned: $('#reg-earned') ? $('#reg-earned').value : 0,
      business: $('#reg-business') ? $('#reg-business').value : 0,
      financial: $('#reg-financial') ? $('#reg-financial').value : 0,
      property: $('#reg-property') ? $('#reg-property').value : 0,
      deposit: $('#reg-deposit') ? $('#reg-deposit').value : 0,
      rent: $('#reg-rent') ? $('#reg-rent').value : 0,
      renter: $('#reg-renter') ? $('#reg-renter').checked : true,
      farm: $('#reg-farm') ? $('#reg-farm').checked : false
    };
  }
  function readWorkplace() {
    return { pay: $('#wp-pay') ? $('#wp-pay').value : 0 };
  }
  function readDependent() {
    return {
      relation: $('#dep-relation') ? $('#dep-relation').value : 'spouse',
      age: $('#dep-age') ? $('#dep-age').value : 0,
      earned: $('#dep-earned') ? $('#dep-earned').value : 0,
      business: $('#dep-business') ? $('#dep-business').value : 0,
      financial: $('#dep-financial') ? $('#dep-financial').value : 0,
      hasReg: $('#dep-has-reg') ? $('#dep-has-reg').checked : false,
      rental: $('#dep-rental') ? $('#dep-rental').checked : false,
      disabled: $('#dep-disabled') ? $('#dep-disabled').checked : false,
      married: $('#dep-married') ? $('#dep-married').checked : false,
      spouseIncome: $('#dep-spouse-income') ? $('#dep-spouse-income').value : 0,
      property: $('#dep-property') ? $('#dep-property').value : 0
    };
  }
  function setText(sel, text) { var el = $(sel); if (el) el.textContent = text; }
  function bdRows(rows) {
    return rows.map(function (r) {
      return '<div class="bd-row"><dt>' + esc(r[0]) + '</dt><dd' + (r[2] ? ' id="' + r[2] + '"' : '') + '>' + esc(r[1]) + '</dd></div>';
    }).join('');
  }

  function renderRegional() {
    var res = calcRegional(readRegional());

    setText('#reg-total', fmtWon(res.payTotal));
    setText('#reg-health', fmtWon(res.health));
    setText('#reg-care', fmtWon(res.care));
    setText('#reg-diff', '+' + fmtWon(res.diff));

    var sub = $('#reg-sub');
    if (sub) {
      sub.innerHTML = '소득분 <strong>' + esc(fmtWon(res.incomePart)) + '</strong> + 재산분 <strong>' + esc(fmtWon(res.propertyPart)) + '</strong>' +
        (res.farm ? ' − 농어촌 경감 <strong>' + esc(fmtWon(res.farmCut)) + '</strong>' : '') +
        ' · 장기요양 <strong>' + esc(fmtWon(res.care)) + '</strong>';
    }

    var bd = $('#reg-breakdown');
    if (bd) {
      var rows = [
        ['반영 소득 (연)', fmtMan(res.annualReflected) + (res.input.earned || res.input.business || res.input.financial ? ' (' + (res.financialIncluded ? '금융소득 포함' : '금융소득 1,000만원 이하 제외') + ')' : '')],
        ['소득월액 (÷ 12)', fmtWon(res.monthlyIncome) + (res.atMin ? ' → 하한 적용' : '')],
        ['소득분 (소득월액 × 7.19%)', fmtWon(res.incomePart), 'reg-income-part'],
        ['전월세 평가액', res.input.renter ? fmtMan(res.rentEval) : '미반영 (유주택)'],
        ['재산 공제 후 금액 (1억원 공제)', fmtMan(Math.max(0, res.propertyNet))],
        ['재산 등급 · 점수', res.grade ? res.grade + '등급 · ' + res.points + '점' : '등급 없음 · 0점', 'reg-grade'],
        ['재산분 (점수 × 211.5원)', fmtWon(res.propertyPart), 'reg-property-part'],
        ['장기요양보험료 (건보료 × 13.90%)', fmtWon(res.care)],
        ['2026년(13.14%)이었다면', fmtWon(res.total2026)]
      ];
      bd.innerHTML = bdRows(rows);
    }

    var note = $('#reg-note');
    if (note) {
      note.textContent = res.atMax
        ? '건강보험료가 월 상한(4,591,740원, 2026년 고시)에 닿았어요. 2027년 상·하한은 연말 고시로 다시 정해집니다.'
        : (res.atMin
          ? '소득월액이 28만원 이하라 소득분은 하한 20,160원이 적용됐어요. 여기에 재산분이 더해집니다.'
          : '2027년 요율(건강보험 7.19% · 장기요양 13.90%)과 공단 공개 기준으로 계산한 참고용 모의계산이에요.');
    }
  }

  function renderWorkplace() {
    var res = calcWorkplace(readWorkplace());
    setText('#wp-total', fmtWon(res.total));
    setText('#wp-health', fmtWon(res.health));
    setText('#wp-care', fmtWon(res.care));
    setText('#wp-diff', '+' + fmtWon(res.diff));
    setText('#wp-employer', fmtWon(res.employer));

    var sub = $('#wp-sub');
    if (sub) sub.innerHTML = '보수월액 <strong>' + esc(fmtMan(res.input.pay)) + '</strong> 기준 · 건강보험료(본인) <strong>' + esc(fmtWon(res.health)) + '</strong> + 장기요양 <strong>' + esc(fmtWon(res.care)) + '</strong>';

    var bd = $('#wp-breakdown');
    if (bd) {
      bd.innerHTML = bdRows([
        ['월 보수액', fmtMan(res.input.pay)],
        ['건강보험료 (전체, 7.19%)', fmtWon(res.healthTotal)],
        ['건강보험료 (근로자 50%)', fmtWon(res.health)],
        ['장기요양보험료 (본인 몫 건강보험료 × 13.90%)', fmtWon(res.care)],
        ['2026년(13.14%)이었다면', fmtWon(res.health + res.care2026)]
      ]);
    }
  }

  function renderDependent() {
    var res = evaluateDependent(readDependent());
    var verdict = $('#dep-verdict');
    var badge = $('#dep-badge');
    if (verdict) verdict.textContent = res.eligible ? '피부양자 자격 유지 가능' : '피부양자 탈락 예상';
    if (badge) {
      badge.textContent = res.eligible ? '요건 충족' : '탈락 사유 ' + res.reasons.length + '건';
      badge.className = 'badge ' + (res.eligible ? 'badge-mint' : 'badge-coral');
    }
    var sum = $('#dep-summary');
    if (sum) {
      if (res.eligible) {
        sum.innerHTML = '소득 합계 <strong>' + esc(fmtMan(res.incomeSum)) + '</strong> · ' + esc(res.propertyZone) + ' — 소득·재산 요건을 모두 충족해요. 부양요건(가족관계·동거)도 함께 확인하세요.';
      } else {
        sum.innerHTML = '입력한 값 기준으로 소득·재산 요건 <strong>' + res.reasons.length + '가지</strong>가 맞지 않아요. 아래 사유를 확인해 보세요.';
      }
    }
    var reasonsEl = $('#dep-reasons');
    if (reasonsEl) {
      if (res.eligible) {
        reasonsEl.innerHTML = '<li class="is-ok">소득 합계 ' + esc(fmtMan(res.incomeSum)) + ' — 연 2,000만원 이하 ✓</li>' +
          '<li class="is-ok">' + (res.input.business > 0 ? '사업소득 ' + esc(fmtMan(res.input.business)) + ' — 예외 요건 충족 ✓' : '사업소득 없음 ✓') + '</li>' +
          '<li class="is-ok">' + esc(res.propertyZone) + ' ✓</li>';
      } else {
        reasonsEl.innerHTML = res.reasons.map(function (r) { return '<li class="is-bad">' + esc(r) + '</li>'; }).join('');
      }
    }
    var detail = $('#dep-detail');
    if (detail) {
      detail.innerHTML = bdRows([
        ['판정 소득 합계', fmtMan(res.incomeSum) + (res.input.financial > 0 && !res.financialIncluded ? ' (금융소득 1,000만원 이하 제외)' : '')],
        ['소득 기준', '연 2,000만원 이하'],
        ['재산세 과세표준', fmtMan(res.input.property)],
        ['재산 구간', res.propertyZone]
      ]);
    }
    var rule = $('#dep-rule');
    if (rule) {
      rule.innerHTML = '부양요건은 가족관계·동거 여부에 따라 달라요. 배우자는 동거·비동거 모두, 직계존속은 동거 시 인정(비동거 시 다른 직계비속과 함께 살지 않고 그 직계비속이 보수·소득이 없어야 함), 직계비속은 동거 시 인정(비동거 시 미혼), 형제·자매는 만 30세 미만·65세 이상·장애인 등만 인정돼요.';
    }
  }

  function renderAll() { renderRegional(); renderWorkplace(); renderDependent(); }

  function switchTab(name) {
    if (['regional', 'workplace', 'dependent'].indexOf(name) < 0) name = 'regional';
    activeTab = name;
    $all('.tab-pill').forEach(function (btn) {
      var on = btn.getAttribute('data-tab') === name;
      btn.classList.toggle('is-active', on);
      btn.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    ['regional', 'workplace', 'dependent'].forEach(function (k) {
      var panel = $('#panel-' + k);
      if (panel) panel.hidden = (k !== name);
    });
  }

  /* 공유 링크 */
  function bool(b) { return b ? '1' : '0'; }
  function setUrlQuery() {
    if (!history.replaceState) return;
    var r = readRegional(), w = readWorkplace(), d = readDependent();
    var q = [
      'tab=' + activeTab,
      're=' + Math.round(numOf(r.earned)), 'rb=' + Math.round(numOf(r.business)), 'rf=' + Math.round(numOf(r.financial)),
      'rp=' + Math.round(numOf(r.property)), 'rd=' + Math.round(numOf(r.deposit)), 'rr=' + Math.round(numOf(r.rent)),
      'rn=' + bool(r.renter), 'farm=' + bool(r.farm),
      'wp=' + Math.round(numOf(w.pay)),
      'rel=' + encodeURIComponent(d.relation), 'da=' + Math.round(numOf(d.age)),
      'de=' + Math.round(numOf(d.earned)), 'db=' + Math.round(numOf(d.business)), 'df=' + Math.round(numOf(d.financial)),
      'dh=' + bool(d.hasReg), 'dl=' + bool(d.rental), 'dd=' + bool(d.disabled), 'dm=' + bool(d.married),
      'ds=' + Math.round(numOf(d.spouseIncome)), 'dp=' + Math.round(numOf(d.property))
    ].join('&');
    try { history.replaceState(null, '', '?' + q + location.hash); } catch (e) { /* ignore */ }
  }

  function setVal(sel, v) { var el = $(sel); if (el && v != null) el.value = v; }
  function setChk(sel, v) { var el = $(sel); if (el) el.checked = (v === '1'); }
  function applyQuery() {
    var p = new URLSearchParams(location.search);
    if (!p.toString()) return;
    if (p.has('re')) setVal('#reg-earned', p.get('re'));
    if (p.has('rb')) setVal('#reg-business', p.get('rb'));
    if (p.has('rf')) setVal('#reg-financial', p.get('rf'));
    if (p.has('rp')) setVal('#reg-property', p.get('rp'));
    if (p.has('rd')) setVal('#reg-deposit', p.get('rd'));
    if (p.has('rr')) setVal('#reg-rent', p.get('rr'));
    if (p.has('rn')) setChk('#reg-renter', p.get('rn'));
    if (p.has('farm')) setChk('#reg-farm', p.get('farm'));
    if (p.has('wp')) setVal('#wp-pay', p.get('wp'));
    if (p.has('rel')) setVal('#dep-relation', p.get('rel'));
    if (p.has('da')) setVal('#dep-age', p.get('da'));
    if (p.has('de')) setVal('#dep-earned', p.get('de'));
    if (p.has('db')) setVal('#dep-business', p.get('db'));
    if (p.has('df')) setVal('#dep-financial', p.get('df'));
    if (p.has('dh')) setChk('#dep-has-reg', p.get('dh'));
    if (p.has('dl')) setChk('#dep-rental', p.get('dl'));
    if (p.has('dd')) setChk('#dep-disabled', p.get('dd'));
    if (p.has('dm')) setChk('#dep-married', p.get('dm'));
    if (p.has('ds')) setVal('#dep-spouse-income', p.get('ds'));
    if (p.has('dp')) setVal('#dep-property', p.get('dp'));
    if (p.has('tab')) switchTab(p.get('tab'));
  }

  var PRESETS = {
    retired: { earned: 1200, business: 0, financial: 0, property: 0, deposit: 20000, rent: 0, renter: true, farm: false },
    freelancer: { earned: 0, business: 3600, financial: 0, property: 0, deposit: 0, rent: 0, renter: true, farm: false },
    noincome: { earned: 0, business: 0, financial: 0, property: 0, deposit: 20000, rent: 0, renter: true, farm: false },
    owner: { earned: 0, business: 0, financial: 0, property: 25000, deposit: 0, rent: 0, renter: false, farm: false }
  };
  function applyPreset(key) {
    var p = PRESETS[key]; if (!p) return;
    setVal('#reg-earned', p.earned); setVal('#reg-business', p.business); setVal('#reg-financial', p.financial);
    setVal('#reg-property', p.property); setVal('#reg-deposit', p.deposit); setVal('#reg-rent', p.rent);
    setChk('#reg-renter', p.renter ? '1' : '0'); setChk('#reg-farm', p.farm ? '1' : '0');
    renderAll(); setUrlQuery();
  }

  function resetRegional() {
    applyPreset('retired');
  }
  function resetWorkplace() {
    setVal('#wp-pay', 300); renderAll(); setUrlQuery();
  }
  function resetDependent() {
    setVal('#dep-relation', 'spouse'); setVal('#dep-age', 58); setVal('#dep-earned', 0); setVal('#dep-business', 0);
    setVal('#dep-financial', 0); setChk('#dep-has-reg', '0'); setChk('#dep-rental', '0'); setChk('#dep-disabled', '0');
    setChk('#dep-married', '0'); setVal('#dep-spouse-income', 0); setVal('#dep-property', 0);
    renderAll(); setUrlQuery();
  }

  function toast(msg) {
    var el = $('#toast'); if (!el) return;
    el.textContent = msg; el.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.hidden = true; }, 2200);
  }
  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast(done); }, function () { fallbackCopy(text, done); });
    } else { fallbackCopy(text, done); }
  }
  function fallbackCopy(text, done) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      document.execCommand('copy'); document.body.removeChild(ta);
      toast(done);
    } catch (e) { toast('복사에 실패했어요. 직접 선택해 복사해 주세요.'); }
  }

  function summaryRegional() {
    var res = calcRegional(readRegional());
    return [
      '2027 지역가입자 건강보험료 — 건보나침반',
      '월 지역보험료 ' + fmtWon(res.payTotal) + ' (건강보험료 ' + fmtWon(res.health) + ' + 장기요양보험료 ' + fmtWon(res.care) + ')',
      '소득분 ' + fmtWon(res.incomePart) + ' · 재산분 ' + fmtWon(res.propertyPart) + (res.grade ? ' (' + res.grade + '등급 ' + res.points + '점)' : ''),
      '2026년(요양 13.14%) 대비 +' + fmtWon(res.diff)
    ].join('\n');
  }
  function summaryWorkplace() {
    var res = calcWorkplace(readWorkplace());
    return [
      '2027 직장가입자 건강보험료 — 건보나침반',
      '월 보수액 ' + fmtMan(res.input.pay) + ' → 본인 부담 ' + fmtWon(res.total) + ' (건강보험 ' + fmtWon(res.health) + ' + 장기요양 ' + fmtWon(res.care) + ')',
      '회사 부담 ' + fmtWon(res.employer) + ' · 2026년 대비 +' + fmtWon(res.diff)
    ].join('\n');
  }
  function summaryDependent() {
    var res = evaluateDependent(readDependent());
    var lines = ['2027 피부양자 자격 진단 — 건보나침반'];
    lines.push('판정: ' + (res.eligible ? '소득·재산 요건 충족 (부양요건 별도 확인)' : '탈락 사유 ' + res.reasons.length + '건'));
    lines.push('소득 합계 ' + fmtMan(res.incomeSum) + ' · ' + res.propertyZone);
    res.reasons.forEach(function (r) { lines.push('- ' + r); });
    return lines.join('\n');
  }

  /* 배너 슬롯 렌더 */
  function renderSlots() {
    /* 함께 보면 좋은 실전 가이드 — 2팀 전자책 (결과 영역 아래 · 자사 전자책 안내 카드) */
    var eg = CFG.ebookGuide || {};
    var egSlot = document.getElementById('ebook-guide-slot');
    if (egSlot) {
      var egUrl = String(eg.url || '');
      if (eg.enabled && /^https?:\/\//.test(egUrl)) {
        egSlot.hidden = false;
        egSlot.setAttribute('data-slot-state', 'active');
        var egPoints = Array.isArray(eg.points) && eg.points.length
          ? '<ul class="book-guide-points" aria-label="핵심 구성">' + eg.points.map(function (pt) { return '<li>' + esc(pt) + '</li>'; }).join('') + '</ul>'
          : '';
        egSlot.innerHTML =
          '<article class="book-guide" id="ebook-guide-card" aria-labelledby="ebook-guide-title">' +
            '<div class="book-guide-cover" aria-hidden="true">' +
              (eg.coverKicker ? '<span class="book-guide-cover-kicker">' + esc(eg.coverKicker) + '</span>' : '') +
              '<strong class="book-guide-cover-title">' + esc(eg.coverTitle || eg.title || '') + '</strong>' +
              (eg.coverAuthor ? '<span class="book-guide-cover-author">' + esc(eg.coverAuthor) + '</span>' : '') +
            '</div>' +
            '<div class="book-guide-body">' +
              '<span class="book-guide-kicker">' + esc(eg.kicker || '함께 보면 좋은 실전 가이드') + '</span>' +
              '<h2 class="book-guide-title" id="ebook-guide-title">' + esc(eg.title || '') + '</h2>' +
              '<p class="book-guide-desc">' + esc(eg.description || '') + '</p>' +
              egPoints +
              '<div class="book-guide-foot">' +
                '<p class="book-guide-meta">' +
                  (eg.price ? '<strong class="book-guide-price">' + esc(eg.price) + '</strong>' : '') +
                  (eg.priceNote ? '<span class="book-guide-note">' + esc(eg.priceNote) + '</span>' : '') +
                '</p>' +
                '<a class="btn btn-primary" id="ebook-guide-cta" href="' + esc(egUrl) + '" target="_blank" rel="' + esc(eg.rel || 'noopener') + '">' +
                  esc(eg.ctaLabel || '살펴보기') +
                '</a>' +
              '</div>' +
            '</div>' +
          '</article>';
      } else {
        egSlot.hidden = true;
        egSlot.setAttribute('data-slot-state', 'off');
        egSlot.innerHTML = '';
      }
    }

    var kit = CFG.paidKit || {};
    var kitSlot = document.getElementById('paid-kit-slot');
    if (kitSlot) {
      if (kit.enabled && kit.url) {
        kitSlot.hidden = false;
        kitSlot.setAttribute('data-slot-state', 'active');
        var bullets = Array.isArray(kit.bullets) && kit.bullets.length
          ? '<ul class="promo-bullets">' + kit.bullets.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '';
        kitSlot.innerHTML =
          '<aside class="promo-card promo-kit" id="paid-kit-card" aria-label="' + esc(kit.title || '연결 배너') + '">' +
            '<div class="promo-body">' +
              '<span class="promo-badge">' + esc(kit.badge || '추천') + '</span>' +
              '<h3 class="promo-title">' + esc(kit.title || '') + '</h3>' +
              '<p class="promo-desc">' + esc(kit.description || '') + '</p>' + bullets +
              (kit.note ? '<p class="promo-note">' + esc(kit.note) + '</p>' : '') +
            '</div>' +
            '<div class="promo-action">' +
              (kit.priceLabel ? '<p class="promo-price"><span>' + esc(kit.priceLabel) + '</span></p>' : '') +
              (kit.priceNote ? '<p class="promo-price-note">' + esc(kit.priceNote) + '</p>' : '') +
              '<a class="btn btn-primary" id="paid-kit-cta" href="' + esc(kit.url) + '" target="_blank" rel="' + esc(kit.rel || 'noopener') + '">' + esc(kit.ctaLabel || '보러 가기') + '</a>' +
            '</div>' +
          '</aside>';
      } else {
        kitSlot.hidden = true; kitSlot.setAttribute('data-slot-state', 'off'); kitSlot.innerHTML = '';
      }
    }

    var cp = CFG.coupangBanner || {};
    var cpSlot = document.getElementById('coupang-banner-slot');
    if (cpSlot) {
      if (cp.enabled && cp.url) {
        cpSlot.hidden = false; cpSlot.setAttribute('data-slot-state', 'active');
        cpSlot.innerHTML =
          '<aside class="promo-card promo-coupang" id="coupang-banner" aria-label="' + esc(cp.title || '쿠팡 파트너스 배너') + '">' +
            (cp.imageUrl ? '<img class="promo-image" src="' + esc(cp.imageUrl) + '" alt="" loading="lazy">' : '') +
            '<div class="promo-body">' +
              '<span class="promo-badge promo-badge-coupang">' + esc(cp.badge || '쿠팡 파트너스') + '</span>' +
              '<h3 class="promo-title">' + esc(cp.title || '') + '</h3>' +
              '<p class="promo-desc">' + esc(cp.description || '') + '</p>' +
              '<p class="promo-disclosure" id="coupang-disclosure">' + esc(cp.disclosure || '') + '</p>' +
            '</div>' +
            '<div class="promo-action"><a class="btn btn-primary" id="coupang-cta" href="' + esc(cp.url) + '" target="_blank" rel="noopener sponsored">' + esc(cp.ctaLabel || '보러 가기') + '</a></div>' +
          '</aside>';
      } else {
        cpSlot.hidden = true; cpSlot.setAttribute('data-slot-state', 'off'); cpSlot.innerHTML = '';
      }
    }

    var cm = CFG.coupangMidBanner || {};
    var cmSlot = document.getElementById('coupang-mid-slot');
    if (cmSlot) {
      if (cm.enabled && cm.url) {
        cmSlot.hidden = false; cmSlot.setAttribute('data-slot-state', 'active');
        cmSlot.innerHTML =
          '<a class="tip-pick" id="coupang-mid-card" href="' + esc(cm.url) + '" target="_blank" rel="noopener sponsored">' +
            (cm.kicker ? '<span class="tip-pick-kicker">' + esc(cm.kicker) + '</span>' : '') +
            '<span class="tip-pick-title">' + esc(cm.title || '') + '</span>' +
            '<span class="tip-pick-desc">' + esc(cm.description || '') + '</span>' +
            '<span class="tip-pick-more" id="coupang-mid-cta">' + esc(cm.ctaLabel || '자세히 보기') + ' <span aria-hidden="true">→</span></span>' +
            '<span class="tip-pick-foot"><span class="tip-pick-partner">쿠팡 파트너스</span><span id="coupang-mid-disclosure">' + esc(cm.disclosure || '') + '</span></span>' +
          '</a>';
      } else {
        cmSlot.hidden = true; cmSlot.setAttribute('data-slot-state', 'off'); cmSlot.innerHTML = '';
      }
    }
  }

  function init() {
    if (!$('#calc-form') && !$('#reg-form')) return;
    applyQuery();

    $all('.tab-pill').forEach(function (btn) {
      btn.addEventListener('click', function () { switchTab(btn.getAttribute('data-tab')); setUrlQuery(); });
    });

    ['reg-form', 'wp-form', 'dep-form'].forEach(function (id) {
      var form = document.getElementById(id);
      if (!form) return;
      form.addEventListener('submit', function (e) { e.preventDefault(); renderAll(); setUrlQuery(); });
      form.addEventListener('input', function () { renderAll(); setUrlQuery(); });
      form.addEventListener('change', function () { renderAll(); setUrlQuery(); });
    });

    $all('.chip-btn[data-preset]').forEach(function (btn) {
      btn.addEventListener('click', function () { switchTab('regional'); applyPreset(btn.getAttribute('data-preset')); });
    });
    $all('.chip-btn[data-pay]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        setVal('#wp-pay', btn.getAttribute('data-pay')); renderAll(); setUrlQuery();
      });
    });

    var rr = $('#reg-reset'); if (rr) rr.addEventListener('click', resetRegional);
    var wr = $('#wp-reset'); if (wr) wr.addEventListener('click', resetWorkplace);
    var dr = $('#dep-reset'); if (dr) dr.addEventListener('click', resetDependent);

    var c1 = $('#copy-reg'); if (c1) c1.addEventListener('click', function () { copyText(summaryRegional(), '결과를 복사했어요.'); });
    var c2 = $('#copy-wp'); if (c2) c2.addEventListener('click', function () { copyText(summaryWorkplace(), '결과를 복사했어요.'); });
    var c3 = $('#copy-dep'); if (c3) c3.addEventListener('click', function () { copyText(summaryDependent(), '결과를 복사했어요.'); });
    var cl = $('#copy-link'); if (cl) cl.addEventListener('click', function () { copyText(location.href.split('#')[0] + location.search, '링크를 복사했어요.'); });

    renderSlots();
    switchTab(activeTab);
    renderAll();
  }

  window.HealthInsuranceCalc = {
    POLICY: POLICY,
    gradeOf: gradeOf,
    calcRegional: calcRegional,
    calcWorkplace: calcWorkplace,
    evaluateDependent: evaluateDependent,
    fmtWon: fmtWon
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
