// 04_build_report.js — Word 보고서 생성 (docx-js)
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, AlignmentType, HeadingLevel,
  WidthType, ShadingType, BorderStyle, PageBreak, Header, Footer, PageNumber, LevelFormat, TableOfContents,
} = require("docx");

const BASE = path.resolve(__dirname, "..");
const FIG = (f) => path.join(BASE, "figures", f);
const T = JSON.parse(fs.readFileSync(path.join(BASE, "results", "report_tables.json"), "utf8"));
const OUT = process.argv[2] || path.join(BASE, "report.docx");

const FONT = { ascii: "맑은 고딕", eastAsia: "맑은 고딕", hAnsi: "맑은 고딕", cs: "맑은 고딕" };
const INK2 = "52514E";
const KR = "2A78D6", JP = "EB6834";
const CONTENT_W = 9638; // A4, 좌우 여백 2cm

// ---------- 헬퍼 ----------
function runs(text, base = {}) {
  // **굵게** 표기 지원
  const parts = text.split(/(\*\*[^*]+\*\*)/g).filter(Boolean);
  return parts.map((p) => p.startsWith("**") ? new TextRun({ text: p.slice(2, -2), bold: true, font: FONT, ...base }) : new TextRun({ text: p, font: FONT, ...base }));
}
const P = (text, opt = {}) => new Paragraph({ children: runs(text, opt.run || {}), spacing: { after: 120, line: 300 }, alignment: opt.align || AlignmentType.JUSTIFIED, ...(opt.para || {}) });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const BUL = (t) => new Paragraph({ numbering: { reference: "bul", level: 0 }, children: runs(t), spacing: { after: 80, line: 290 } });
const NUM = (t) => new Paragraph({ numbering: { reference: "num", level: 0 }, children: runs(t), spacing: { after: 100, line: 300 } });
const CAP = (t) => new Paragraph({ children: [new TextRun({ text: t, font: FONT, size: 18, color: INK2 })], alignment: AlignmentType.CENTER, spacing: { before: 60, after: 220 } });
const PB = () => new Paragraph({ children: [new PageBreak()] });

function pngSize(file) {
  const b = fs.readFileSync(file);
  if (b.slice(1, 4).toString() === "PNG") return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), type: "png" };
  // jpg
  let i = 2;
  while (i < b.length) {
    if (b[i] !== 0xff) { i++; continue; }
    const m = b[i + 1], len = b.readUInt16BE(i + 2);
    if (m >= 0xc0 && m <= 0xc3) return { h: b.readUInt16BE(i + 5), w: b.readUInt16BE(i + 7), type: "jpg" };
    i += 2 + len;
  }
}
function FIGP(file, widthIn, caption) {
  const s = pngSize(file);
  const wpx = Math.round(widthIn * 96), hpx = Math.round(wpx * s.h / s.w);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 0 }, keepNext: true,
      children: [new ImageRun({ type: s.type, data: fs.readFileSync(file), transformation: { width: wpx, height: hpx },
        altText: { title: caption, description: caption, name: path.basename(file) } })] }),
    CAP(caption),
  ];
}
const border = { style: BorderStyle.SINGLE, size: 4, color: "C3C2B7" };
const borders = { top: border, bottom: border, left: border, right: border };
function TABLE(headers, rows, widths, opt = {}) {
  const sum = widths.reduce((a, b) => a + b, 0);
  const W = widths.map((w) => Math.round(w / sum * CONTENT_W));
  W[W.length - 1] += CONTENT_W - W.reduce((a, b) => a + b, 0);
  const cell = (txt, i, head, shade) => new TableCell({
    borders, width: { size: W[i], type: WidthType.DXA },
    shading: head ? { fill: "EAF2FC", type: ShadingType.CLEAR, color: "auto" } : (shade ? { fill: shade, type: ShadingType.CLEAR, color: "auto" } : undefined),
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({ alignment: (i === 0 || opt.leftAll) ? AlignmentType.LEFT : AlignmentType.CENTER,
      children: runs(String(txt), { size: 18, bold: head }) })],
  });
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: W,
    rows: [new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, i, true)) }),
      ...rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, i, false, (opt.highlight && opt.highlight(r, ri)) ? "FFF6E0" : null)) }))],
  });
}
const TCAP = (t) => new Paragraph({ children: [new TextRun({ text: t, font: FONT, size: 19, bold: true })], spacing: { before: 200, after: 80 }, keepNext: true });
const f3 = (x) => Number(x).toFixed(3), f2 = (x) => Number(x).toFixed(2), f1 = (x) => Number(x).toFixed(1);
const sgn = (x) => (x > 0 ? "+" : "") + Number(x).toFixed(3);
const CN = { KR: "한국", JP: "일본", ALL: "전체" };

// ---------- 표지 ----------
const cover = [
  new Paragraph({ spacing: { before: 2600 }, children: [] }),
  new Paragraph({ alignment: AlignmentType.LEFT, children: [new TextRun({ text: "머신러닝 과제 보고서", font: FONT, size: 24, color: KR, bold: true })] }),
  new Paragraph({ spacing: { before: 200, after: 200 }, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: KR, space: 8 } },
    children: [new TextRun({ text: "한국·일본 지역별 합계출산율 비교와 머신러닝 예측", font: FONT, size: 44, bold: true })] }),
  new Paragraph({ spacing: { after: 1400 }, children: [new TextRun({ text: "17개 시도·47개 도도부현 패널 데이터(2000~2025)를 이용한 요인 분석과 2026~2030년 예측", font: FONT, size: 24, color: INK2 })] }),
  new Paragraph({ children: [new TextRun({ text: "작성자  전정재", font: FONT, size: 22 })], spacing: { after: 80 } }),
  new Paragraph({ children: [new TextRun({ text: "작성일  2026년 11월 10일", font: FONT, size: 22 })], spacing: { after: 80 } }),
  new Paragraph({ children: [new TextRun({ text: "사용 도구  Python(pandas, scikit-learn, XGBoost, SHAP, statsmodels) · Power BI · MySQL", font: FONT, size: 22 })], spacing: { after: 80 } }),
  new Paragraph({ children: [new TextRun({ text: "데이터  KOSIS 국가통계포털, e-Stat 통계 대시보드(일본 총무성), World Bank WDI", font: FONT, size: 22 })] }),
  PB(),
];

// ---------- 요약 ----------
const summary = [
  H1("요약"),
  P("이 보고서는 한국 17개 시도와 일본 47개 도도부현의 출산·혼인·인구·경제 지표를 연도별로 모아 패널 데이터를 만들고, 머신러닝으로 두 나라 출산율의 결정 요인을 비교한 뒤 2026년 지역별 출산율과 2030년까지의 국가 출산율을 예측한 결과를 정리한 것이다. 핵심 결과는 다음과 같다."),
  NUM("**2025년 합계출산율은 한국 0.80, 일본 1.14다.** 한국은 2023년 0.72를 바닥으로 2년 연속 올랐고, 일본은 역대 최저를 다시 경신했다. 한국에서 출산율이 가장 높은 전남(1.09)도 일본 전국 평균보다 낮다."),
  NUM("**한국 출산율은 '결혼을 하느냐, 언제 하느냐'에 크게 좌우된다.** XGBoost와 SHAP으로 변수 중요도를 계산하면 한국은 조혼인율(27%), 여성 평균초혼연령(27%), 인구밀도(24%) 세 변수가 설명력의 78%를 차지했다. 일본은 고령인구 비율(21%), 보육시설(19%), 조혼인율(17%) 등으로 비교적 고르게 나뉘었다."),
  NUM("**초혼 연령에는 '꺾이는 지점'이 있다.** 여성 평균초혼연령이 한국은 약 30.5세, 일본은 약 29.3세를 넘는 구간에서 출산율에 대한 기여도가 빠르게 마이너스로 바뀌었다."),
  NUM("**내년 출산율 예측 모델은 단순 예측보다 오차를 19% 줄였다.** 시차 변수를 쓴 XGBoost는 2022~2025년 백테스트에서 RMSE 0.045로, '올해 값이 내년에도 그대로'라고 보는 방법(0.056)보다 정확했다. 이 모델은 2026년에 한국 17개 시도 중 10곳의 출산율이 오르고, 일본 47개 도도부현은 모두 소폭 내릴 것으로 예측했다."),
  NUM("**국가 시계열 모델은 완만한 하락을 예측했다.** 출산율 값만 쓰는 ETS·ARIMA 앙상블은 2030년 한국 0.77, 일본 1.04를 예측했다. 혼인 증가를 반영하는 머신러닝 모델과 한국의 방향이 엇갈리므로, 결혼 반등이 이어지는지가 앞으로의 출산율을 가르는 변수다."),
  PB(),
];

// ---------- 1. 배경 ----------
const s1 = [
  H1("1. 분석 배경과 목적"),
  P("한국과 일본은 세계에서 출산율이 가장 낮은 나라에 속하지만 최근 흐름은 다르다. 한국 합계출산율은 2023년 0.72로 역대 최저를 기록한 뒤 2024년 0.75, 2025년 0.80으로 올랐다. 반면 일본은 2025년 출생아 수가 67만 1천 명으로 10년 연속 줄었고, 합계출산율도 1.14로 역대 최저를 기록했다. 출산율 수준은 일본이 더 높지만 방향은 한국이 먼저 돌아선 셈이다."),
  P("국가 전체 출산율은 1년에 숫자가 하나씩만 나오기 때문에 60년을 모아도 나라별로 60여 개뿐이고, 머신러닝을 적용하기에는 너무 적다. 그래서 분석 단위를 지역으로 쪼갰다. 한국 17개 시도와 일본 47개 도도부현을 연도별로 쌓으면 1,700여 개의 관측치가 생기고, 같은 나라 안에서도 출산율이 크게 다른 지역들을 비교할 수 있다."),
  P("이 과제에서 답하려는 질문은 세 가지다."),
  BUL("**Q1.** 한국과 일본에서 지역 출산율을 설명하는 요인은 같은가, 다른가?"),
  BUL("**Q2.** 머신러닝 모델은 학습에 쓰지 않은 지역과 연도의 출산율을 얼마나 맞히는가?"),
  BUL("**Q3.** 2026년 지역별 출산율과 2030년까지의 국가 출산율은 어떻게 될까?"),
];

// ---------- 2. 데이터 ----------
const s2 = [
  H1("2. 데이터 수집과 전처리"),
  H2("2.1 데이터 출처"),
  P("한국 자료는 KOSIS 국가통계포털에서 통계표 13개를, 일본 자료는 총무성 통계국의 e-Stat 통계 대시보드 API에서 지표 25개를 받았다. 국가 단위 장기 시계열은 World Bank WDI API를 쓰고, 최신 연도는 각국 공식 통계로 맞췄다. 원자료는 모두 raw 폴더에 그대로 보관했다(수집일 2026년 11월 10일)."),
  TCAP("표 1. 데이터 출처"),
  TABLE(["구분", "출처", "주요 통계표·지표", "기간"], [
    ["한국 지역", "KOSIS (국가데이터처 등)", "시도별 합계출산율(DT_1B81A21), 인구동태건수·동태율(DT_1B8000H), 평균초혼연령(DT_1B83A05), 1인당 지역소득(DT_1C96), 경제활동인구(DT_1DA7014S), 주민등록연앙인구(DT_1B040M5), 인구이동률(DT_1B26006), 인구밀도(DT_1B08024), 사교육비(DT_1PE105), 어린이집 현황(DT_15407_NN003), 주택매매가격지수(DT_40803_N0001)", "2000~2025"],
    ["일본 지역", "e-Stat 통계 대시보드 API", "合計特殊出生率, 婚姻件数, 平均婚姻年齢(初婚の妻), 総人口・年齢3区分人口, 人口密度, 転入超過率, 1人当たり県民所得, 保育所数, 待機児童数, 有効求人倍率", "1998~2025"],
    ["국가 단위", "World Bank WDI, 각국 통계", "합계출산율(SP.DYN.TFRT.IN), 한국 2000년 이후는 KOSIS, 일본 1978년 이후는 후생노동성 값 사용", "1960~2025"],
  ], [1.0, 1.5, 4.9, 1.3], { leftAll: true }),
  H2("2.2 분석 변수"),
  P("두 나라에서 같은 뜻으로 비교할 수 있는 변수 7개를 공통 변수로 정하고, 한쪽 나라에만 있는 변수는 국가별 확장 모델에서 따로 썼다. 출생아 수나 조출생률처럼 출산율과 사실상 같은 정보를 담은 변수는 정답을 미리 알려주는 셈이라 입력에서 뺐다."),
  TCAP("표 2. 분석에 사용한 변수"),
  TABLE(["변수", "정의", "한국", "일본"], [
    ["합계출산율 (목표)", "여성 1명이 평생 낳을 것으로 예상되는 자녀 수", "인구동향조사", "人口動態統計"],
    ["조혼인율", "인구 천 명당 혼인 건수", "공표값", "혼인건수÷총인구×1,000"],
    ["여성 평균초혼연령", "아내의 평균 초혼 나이(세)", "공표값", "공표값"],
    ["65세 이상 비율", "65세 이상 인구÷총인구(%)", "주민등록연앙인구로 계산", "人口推計로 계산"],
    ["인구밀도(log)", "1km²당 인구를 로그 변환", "인구총조사 기준", "総面積 기준"],
    ["순이동률", "(전입-전출)÷인구(%)", "공표값", "転入超過率(일본인)"],
    ["1인당 소득(전국=1)", "지역 1인당 소득÷전국 값", "1인당 지역순소득", "1인당 県民所得"],
    ["보육시설", "인구 1만 명당 시설 수", "어린이집", "保育所"],
    ["국가 고유 변수", "확장 모델에서만 사용", "여성 고용률, 사교육비, 주택가격 상승률, 실업률", "유효구인배율, 보육 대기아동"],
  ], [1.6, 2.6, 2.2, 2.2]),
  H2("2.3 전처리"),
  P("전처리에서 신경 쓴 부분은 '두 나라 숫자를 같은 기준으로 맞추는 일'이었다. 주요 처리 내용은 다음과 같다."),
  BUL("**지역 키 통일**: 국가·지역코드·연도를 키로 삼았다. 강원특별자치도, 전북특별자치도처럼 이름이 바뀐 지역은 코드로 묶었고, 세종시는 출범한 2012년부터 포함했다."),
  BUL("**화폐 단위 제거**: 원과 엔은 직접 비교할 수 없으므로 소득은 '전국 평균 대비 비율'로 바꿨다. 일본 현민소득은 기준년(2005·2011·2015년)이 바뀔 때마다 수준이 끊기는데, 비율로 바꾸면 자연스럽게 이어 붙일 수 있다. 2022년 이후 일본 값은 아직 공표 전이라 2021년 비율을 유지했다."),
  BUL("**보간**: 한국 인구밀도는 2015년 이전에는 5년마다만 있어 중간 연도를 로그 선형으로 채웠다."),
  BUL("**공표 시차 처리**: 일본 도도부현 혼인건수는 2023년까지만 제공된다. 내년 예측 모델(5장)에서만 2024·2025년 값을 전국 혼인건수 증가율(474,741 → 485,092 → 489,119건)로 추정해 넣었다."),
  P("그 결과 지역×연도 패널은 1,746행(한국 430, 일본 1,316)이 됐고, 공통 변수에 결측이 없는 2005~2023년 1,206행(한국 313, 일본 893)을 요인 분석에 사용했다. 같은 데이터를 MySQL Workbench에서 바로 쓸 수 있도록 SQL 스크립트도 함께 만들었다."),
];

// ---------- 3. EDA ----------
const s3 = [
  H1("3. 탐색적 데이터 분석"),
  H2("3.1 60년간의 출산율 추이"),
  ...FIGP(FIG("fig01_national_tfr.png"), 6.4, "그림 1. 한국·일본 합계출산율 추이 (1960~2025)"),
  P("한국은 1960년 6.0에서 빠르게 떨어져 1984년에 일본보다 낮아졌고, 2000년대 이후 격차가 계속 벌어졌다. 일본 그래프에서 1966년만 뚝 떨어진 것은 '히노에우마(丙午)'해에 태어난 여자아이는 기가 세다는 속설 때문에 출산을 피한 영향으로 알려져 있다. 문화적 요인이 출산율을 얼마나 크게 움직일 수 있는지 보여주는 사례다."),
  H2("3.2 지역별 차이"),
  ...FIGP(FIG("fig02_regional_tfr_2025.png"), 6.4, "그림 2. 2025년 지역별 합계출산율"),
  P("2025년 한국은 서울 0.63부터 전남 1.09까지, 일본은 도쿄 0.96부터 오키나와 1.52까지 분포한다. 두 나라 모두 수도가 가장 낮다는 점은 같다. 그러나 한국에서 가장 높은 전남도 일본 전국 평균(1.14)에 못 미친다. 한국의 저출산은 특정 지역 문제가 아니라 전국적인 현상이라는 뜻이다."),
  H2("3.3 출산 연령의 이동"),
  ...FIGP(FIG("fig03_asfr_korea.png"), 5.6, "그림 3. 한국 연령별 출산율 변화 (여성 1천 명당)"),
  P("한국 25~29세 여성의 출산율은 2005년 1천 명당 92.1명에서 2025년 21.2명으로 4분의 1 이하로 줄었다. 반대로 35~39세는 19.0명에서 52.1명으로 늘었다. 출산의 중심이 20대 후반에서 30대로 옮겨 갔고, 늦어진 출산이 20대의 감소분을 다 채우지 못하면서 전체 출산율이 내려갔다."),
  H2("3.4 변수 간 상관관계"),
  ...FIGP(FIG("fig04_correlation.png"), 5.8, "그림 4. 합계출산율과 각 변수의 상관계수 (지역×연도, 2005~2023)"),
  P("한국은 조혼인율(0.67)과 여성 평균초혼연령(-0.61)이 출산율과 가장 강하게 연결돼 있다. 일본은 조혼인율의 상관계수가 0.00으로 거의 관계가 없게 나왔다. 일본에서는 도쿄·오사카 같은 대도시로 젊은 층이 몰려 혼인율은 높지만 출산율은 낮고, 고령화된 지방은 그 반대이기 때문이다. 이런 경우 변수를 하나씩 보는 상관분석으로는 실제 관계가 가려지므로, 여러 변수를 함께 고려하는 모델이 필요하다."),
  ...FIGP(FIG("fig05_scatter.png"), 6.4, "그림 5. 혼인율·초혼연령과 합계출산율"),
];

// ---------- 4. 모델 A ----------
const mArows = T.mA.map((r) => [r[0], r[1], f3(r[2]), f3(r[3]), f2(r[4])]);
const imp = T.imp.map((r) => [r[0], f1(r[2]) + "%", f1(r[1]) + "%"]); // [변수, JP, KR] -> 표시는 한국, 일본 순
const coefMap = Object.fromEntries(T.coef.map((r) => [r[0], r]));
const impRows = T.imp.map((r) => [r[0], f1(r[2]) + "%", sgn(coefMap[r[0]][2]), f1(r[1]) + "%", sgn(coefMap[r[0]][1])]);
const extKR = T.ext.filter((r) => r[0] === "KR").map((r) => [r[1], f1(r[2]) + "%", sgn(r[3])]);
const extJP = T.ext.filter((r) => r[0] === "JP").map((r) => [r[1], f1(r[2]) + "%", sgn(r[3])]);
const s4 = [
  H1("4. 머신러닝 요인 분석"),
  H2("4.1 모델 설계와 검증 방법"),
  P("같은 해의 지역 변수로 그 해 합계출산율을 설명하는 회귀 모델을 만들었다. 입력은 공통 변수 7개와 국가 구분(일본=1)이고, 모델은 선형회귀(표준화), 랜덤포레스트(트리 500개), XGBoost(트리 700개, 깊이 4, 학습률 0.03) 세 가지를 비교했다."),
  P("검증 방식이 가장 중요했다. 행을 무작위로 나누면 같은 지역의 다른 연도가 학습과 테스트에 섞여 점수가 실제보다 좋게 나온다. 그래서 두 가지 방식을 썼다. 첫째는 **시간 분할**로, 2005~2018년으로 학습하고 2019~2023년을 맞히게 했다. 둘째는 **지역 그룹 5-Fold**로, 지역을 다섯 묶음으로 나눠 한 번도 본 적 없는 지역을 예측하게 했다."),
  TCAP("표 3. 요인 분석 모델 성능 (한·일 통합 모델)"),
  TABLE(["검증 방식", "모델", "RMSE", "MAE", "R²"], mArows, [3.0, 1.6, 1.0, 1.0, 1.0], { highlight: (r) => r[1] === "XGBoost" && r[0].startsWith("지역") || (r[1] === "선형회귀" && r[0].startsWith("시간")) }),
  ...FIGP(FIG("fig06_model_performance.png"), 6.4, "그림 6. 검증 방식별 모델 성능"),
  P("처음 보는 지역을 맞히는 지역 그룹 검증에서는 XGBoost가 RMSE 0.126, R² 0.64로 가장 좋았다. 그런데 미래 연도를 맞히는 시간 분할에서는 선형회귀(RMSE 0.135)가 오히려 트리 모델보다 나았다. 2019년 이후 한국 출산율이 학습 기간에 한 번도 없던 낮은 수준으로 떨어졌는데, 트리 모델은 학습한 범위 밖의 값을 만들어내지 못하기 때문이다. 한국만 따로 보면 시간 분할에서 XGBoost의 R²가 -1.0까지 떨어진다."),
  P("이 결과는 '어떤 모델이 더 좋은가'는 문제를 어떻게 나눠서 검증하느냐에 따라 달라진다는 점을 보여준다. 이 교훈을 반영해 5장의 예측 모델은 출산율 수준 대신 '내년까지의 변화량'을 예측하도록 설계를 바꿨다."),
  ...FIGP(FIG("fig06b_actual_vs_pred.png"), 3.6, "그림 7. XGBoost 실제값과 예측값 (시간 분할 테스트, 2019~2023)"),
  H2("4.2 SHAP으로 본 요인 중요도"),
  P("XGBoost를 한국과 일본 데이터에 각각 학습시키고, SHAP 값으로 각 변수가 예측에 얼마나 기여했는지 계산했다. SHAP은 '이 변수가 없었다면 예측이 얼마나 달라졌을까'를 지역·연도마다 계산해 평균 낸 값이라 변수 중요도를 공정하게 비교할 수 있다. 표의 표준화 계수는 같은 데이터로 선형회귀를 돌린 값으로, 영향의 방향(+/-)을 확인하는 용도다."),
  TCAP("표 4. 변수 중요도 비중과 표준화 회귀계수"),
  TABLE(["변수", "한국 중요도", "한국 계수", "일본 중요도", "일본 계수"], impRows, [2.6, 1.3, 1.2, 1.3, 1.2]),
  ...FIGP(FIG("fig07_shap_importance.png"), 6.0, "그림 8. 출산율 설명 요인 중요도: 한국 vs 일본"),
  P("한국은 조혼인율, 여성 평균초혼연령, 인구밀도 세 변수가 전체 설명력의 78%를 차지했다. 결혼을 얼마나 많이 하는지, 얼마나 늦게 하는지, 그리고 대도시인지가 한국 지역 출산율의 대부분을 설명한다는 뜻이다. 일본은 고령인구 비율(21%), 보육시설(19%), 조혼인율(17%), 초혼연령(14%) 등이 고르게 나뉘었다. 일본에서 고령인구 비율이 높은 지역일수록 출산율이 높게 나온 것은 고령화된 지방(시마네, 가고시마 등)이 대도시보다 출산율이 높은 구조를 반영한 것으로, 고령화가 출산을 늘린다는 의미는 아니다."),
  ...FIGP(FIG("fig08_shap_dependence.png"), 6.5, "그림 9. 변수 값에 따른 출산율 기여도 (SHAP dependence)"),
  P("그림 9는 변수 값이 커질 때 출산율 기여도가 어떻게 변하는지 보여준다. 혼인율은 두 나라 모두 높을수록 기여도가 올라간다. 초혼연령은 일정 나이까지는 큰 영향이 없다가 한국은 약 30.5세, 일본은 약 29.3세를 넘으면서 기여도가 빠르게 마이너스로 떨어진다. 일본의 1인당 소득은 전국 평균의 70% 이하인 지역(오키나와 등)에서 큰 플러스 기여를 보였는데, 소득이 낮은 지방의 출산율이 오히려 높은 현상을 모델이 잡아낸 것이다."),
  H2("4.3 국가 고유 변수를 넣은 확장 모델"),
  P("공통 변수 외에 각 나라에만 있는 변수를 추가해 모델을 다시 학습했다. 한국은 여성 고용률, 학생 1인당 사교육비, 주택가격 상승률, 실업률을, 일본은 유효구인배율과 보육 대기아동 수를 넣었다."),
  ...FIGP(FIG("fig09_extended_importance.png"), 6.5, "그림 10. 국가별 확장 모델의 변수 중요도"),
  P("한국 확장 모델(2009~2024년, 지역 그룹 검증 R² 0.80)에서는 사교육비가 16%로 네 번째로 중요한 변수였고 계수도 음(-0.10)이었다. 사교육비 부담이 큰 지역일수록 출산율이 낮은 경향이 뚜렷하다는 뜻이다. 반면 여성 고용률(2%)과 주택가격 상승률(2%)은 지역 간 차이를 설명하는 힘이 작았다. 이 두 변수가 중요하지 않다기보다는, 전국적으로 함께 움직이는 요인이라 지역 간 비교로는 잘 드러나지 않는 것으로 보인다."),
  P("일본 확장 모델(2005~2023년, R² 0.39)은 설명력이 한국보다 낮았다. 일본은 도도부현 간 출산율 차이가 오키나와처럼 지역 고유의 가족 문화나 규범에서 오는 부분이 커서, 이번에 넣은 경제·인구 지표만으로는 다 설명되지 않는다."),
];

// ---------- 5. 예측 ----------
const mBrows = T.mB.map((r) => [r[0], CN[r[1]], r[2].toFixed(4), r[3].toFixed(4), f3(r[4])]);
const frRows = T.fr_kr.map((r) => [r[0], f3(r[1]), f3(r[2]), `${f3(r[3])} ~ ${f3(r[4])}`, sgn(r[5])]);
const tsRows = T.ts.map((r) => [CN[r[0]], r[1], f3(r[2]), f3(r[3])]);
const fnRows = [2026, 2027, 2028, 2029, 2030].map((y) => {
  const k = T.fn.find((r) => r[0] === "KR" && r[1] === y), j = T.fn.find((r) => r[0] === "JP" && r[1] === y);
  return [String(y), f2(k[4]), `${f2(k[5])} ~ ${f2(k[6])}`, f2(j[4]), `${f2(j[5])} ~ ${f2(j[6])}`];
});
const s5 = [
  H1("5. 출산율 예측"),
  H2("5.1 지역별 2026년 출산율 예측 (모델 B)"),
  P("내년 출산율을 맞히는 모델은 올해 출산율, 작년 출산율, 출산율 변화, 조혼인율과 그 변화, 여성 초혼연령, 65세 이상 비율, 순이동률, 상대소득, 국가 구분을 입력으로 쓴다. 4장에서 확인한 외삽 문제를 피하려고 출산율 수준이 아니라 '내년 출산율 - 올해 출산율'을 목표로 학습한 뒤 올해 값에 더했다. 혼인이 늘면 1~2년 뒤 출생이 늘어나는 시차를 모델이 학습할 수 있도록 혼인율 변화를 함께 넣었다."),
  P("성능은 2021년까지의 자료로 학습하고 2022~2025년 출산율을 1년씩 앞서 맞히는 백테스트로 확인했다(64개 지역×4년=256건). 비교 기준은 '올해 값이 내년에도 그대로'라고 보는 나이브 예측이다."),
  TCAP("표 5. 내년 출산율 예측 백테스트 (2022~2025년)"),
  TABLE(["모델", "범위", "RMSE", "MAE", "R²"], mBrows, [2.2, 1.0, 1.2, 1.2, 1.0], { highlight: (r) => r[0] === "XGBoost" }),
  ...FIGP(FIG("fig10_backtest.png"), 5.8, "그림 11. 내년 출산율 예측 오차 비교"),
  P("XGBoost의 RMSE는 0.0449로 나이브 예측(0.0555)보다 19% 작았고, 2022·2023·2024·2025년 네 해 모두 나이브보다 정확했다. 선형회귀는 평균적으로는 나이브보다 나았지만 2025년 한 해는 나이브보다 오차가 컸다. 출산율이 해마다 크게 바뀌지 않기 때문에 나이브 예측도 꽤 강한 기준인데, 혼인 변화를 반영하는 모델이 이를 안정적으로 넘었다는 점이 의미 있다."),
  P("최종 모델은 2025년까지의 모든 자료로 다시 학습했고, XGBoost와 선형회귀 예측의 평균을 최종 예측값으로 썼다. 80% 예측구간은 백테스트 RMSE를 이용해 계산했다."),
  TCAP("표 6. 한국 17개 시도 2026년 합계출산율 예측 (변화가 큰 순)"),
  TABLE(["시도", "2025 실적", "2026 예측", "80% 예측구간", "변화"], frRows, [1.2, 1.2, 1.2, 2.0, 1.0], { highlight: (r) => Number(r[4]) > 0 }),
  ...FIGP(FIG("fig11_forecast_region_2026.png"), 6.5, "그림 12. 2026년 지역별 합계출산율 예측"),
  P("한국은 17개 시도 중 10곳이 오를 것으로 예측됐다. 대전(+0.056), 서울(+0.046), 부산(+0.037)의 상승 폭이 컸는데, 이 지역들은 2025년 조혼인율이 각각 0.5~0.7 올라 혼인 증가 폭이 컸다. 반대로 혼인율이 거의 늘지 않은 경북(-0.026)과 전북(-0.023)은 내려갈 것으로 예측됐다. 출생아 수로 가중평균하면 한국 전체로는 약 +0.02 상승에 해당한다."),
  P("일본은 47개 도도부현이 모두 0.001~0.034 정도 소폭 하락할 것으로 예측됐다. 오키나와는 1.52에서 1.50으로, 도쿄는 0.96에서 0.95로 내려간다. 일본도 2024·2025년 혼인건수가 소폭 늘었지만, 출산율 하락 추세를 되돌릴 만큼은 아니라고 모델은 판단했다."),
  H2("5.2 국가 출산율 2026~2030년 예측 (시계열 모델)"),
  P("국가 단위 예측에는 1990~2025년 합계출산율에 지수평활(ETS, 감쇠 추세)과 ARIMA(AIC 기준 차수 선택: 한국 (0,1,1), 일본 (2,1,0))를 적용하고 두 모델의 평균을 최종값으로 썼다. 2019년까지로 학습해 2020~2025년을 맞히는 백테스트 결과는 표 7과 같다."),
  TCAP("표 7. 국가 시계열 모델 백테스트 (2020~2025년)"),
  TABLE(["국가", "모델", "RMSE", "MAE"], tsRows, [1.0, 2.0, 1.0, 1.0]),
  P("백테스트 오차가 0.09~0.13으로 작지 않다. 코로나19 이후의 급락은 과거 추세만으로는 예측하기 어려웠다는 뜻이고, 따라서 아래 예측값보다는 예측구간의 폭을 함께 봐야 한다."),
  TCAP("표 8. 국가 합계출산율 예측 (ETS·ARIMA 앙상블)"),
  TABLE(["연도", "한국 예측", "한국 80% 구간", "일본 예측", "일본 80% 구간"], fnRows, [0.8, 1.0, 1.6, 1.0, 1.6]),
  ...FIGP(FIG("fig12_forecast_national.png"), 6.4, "그림 13. 국가 합계출산율 예측 2026~2030"),
  P("시계열 모델은 2030년 한국 0.77, 일본 1.04를 예측했다. 한국의 경우 지역 머신러닝 모델(+0.02 상승)과 방향이 엇갈린다. 시계열 모델은 출산율 숫자만 보기 때문에 최근 2년의 반등을 긴 하락 추세 속의 일시적인 움직임으로 해석한다. 반면 지역 모델은 2023년 3.8에서 2025년 4.7까지 오른 조혼인율을 근거로 내년 상승을 예상한다. 결국 한국 출산율의 방향은 결혼 증가가 계속되느냐에 달려 있고, 2026년 실적이 나오면 두 모델 중 어느 쪽이 맞았는지 확인할 수 있다."),
];

// ---------- 6. Power BI ----------
const s6 = [
  H1("6. Power BI 대시보드"),
  P("분석 결과를 한눈에 볼 수 있도록 Power BI 대시보드(한일출산율_대시보드.pbix)를 3페이지로 만들었다. 데이터 모델은 지역 마스터(dim_region)를 중심으로 지역×연도 사실 테이블, 예측 결과, 모델 성능, 변수 중요도 테이블을 연결했고, 카드 값과 예측선은 DAX 측정값으로 계산했다. 모든 페이지에서 국가 슬라이서로 한국·일본을 골라 볼 수 있다."),
  ...FIGP(FIG("pbi/dashboard_p1.png"), 6.4, "그림 14. 대시보드 ① 개요: 핵심 지표, 출산율 추이와 예측, 지역 순위"),
  ...FIGP(FIG("pbi/dashboard_p2.png"), 6.4, "그림 15. 대시보드 ② 지역 요인 탐색: 재생 축으로 연도별 변화를 보는 산점도"),
  ...FIGP(FIG("pbi/dashboard_p3.png"), 6.4, "그림 16. 대시보드 ③ 머신러닝 예측: 2026 지역 예측과 모델 성능"),
];

// ---------- 7. 결론 ----------
const s7 = [
  H1("7. 결론과 한계"),
  H2("7.1 결론"),
  P("Q1에 대한 답은 '요인은 겹치지만 무게가 다르다'다. 두 나라 모두 결혼이 출산의 가장 중요한 통로이지만, 한국은 혼인율과 초혼 연령, 대도시 여부가 지역 차이의 대부분을 설명할 만큼 결혼 관련 변수에 집중돼 있다. 일본은 고령화 정도와 보육 인프라, 소득 수준 등 여러 요인이 나눠서 작용했다. 한국 확장 모델에서 사교육비가 상위 변수로 나온 점도 한국만의 특징이다."),
  P("Q2에 대해서는, 처음 보는 지역의 출산율은 XGBoost가 RMSE 0.126 수준으로 맞혔지만, 학습 기간에 없던 낮은 출산율이 나타난 미래 연도에서는 트리 모델의 외삽 한계가 드러났다. 수준 대신 변화량을 예측하도록 바꾼 내년 예측 모델은 나이브 예측보다 오차를 19% 줄였다."),
  P("Q3의 답은 '한국은 반등 지속 여부가 갈림길, 일본은 완만한 하락'이다. 지역 모델은 2026년 한국 10개 시도의 상승을, 시계열 모델은 2030년까지 0.77 수준의 완만한 하락을 예측했다. 일본은 두 방법 모두 하락을 가리켰다."),
  H2("7.2 한계와 개선 방향"),
  BUL("**상관과 인과의 구분**: SHAP 중요도와 회귀계수는 모델이 데이터에서 찾은 패턴이며, '사교육비를 줄이면 출산율이 오른다' 같은 인과관계를 증명하지는 않는다."),
  BUL("**지역 단위 분석의 한계**: 지역 평균 사이의 관계를 개인에게 그대로 적용하면 생태학적 오류가 생길 수 있다."),
  BUL("**정의 차이와 공표 시차**: 일본 출산율은 일본인 기준이고, 보육시설은 두 나라의 시설 범위가 다르다. 일본 혼인건수(2023년까지)와 현민소득(2021년까지)은 최근 값을 추정하거나 유지했다. 따라서 국가 간 수준보다 국가 안의 지역 차이를 중심으로 해석했다."),
  BUL("**개선 방향**: 시군구 단위로 표본을 늘리고, 인구총조사의 연령별 미혼율과 청년 고용 지표를 추가하며, 2026년 실적이 공표되면 예측을 검증·갱신하는 것을 다음 과제로 남긴다."),
];

// ---------- 부록 ----------
const appx = [
  H1("부록. 산출물 구성과 출처"),
  TCAP("표 9. 프로젝트 폴더 구성 (바탕 화면 > 한일출산율_ML프로젝트)"),
  TABLE(["폴더/파일", "내용"], [
    ["raw/", "수집한 원자료 17개 (KOSIS 통계표, e-Stat 대시보드, World Bank)"],
    ["data/", "전처리 결과: panel_kr.csv, panel_jp.csv, panel_common.csv, national_tfr.csv, region_master.csv"],
    ["scripts/", "01_preprocess.py(전처리), 02_model.py(EDA·모델·SHAP·예측), 03_build_powerbi.py(대시보드 정의), 04_build_report.js(보고서)"],
    ["notebooks/", "한일출산율_ML분석.ipynb (전처리~예측 전 과정을 셀 단위로 실행)"],
    ["results/", "모델 성능, 변수 중요도, SHAP 값, 예측 결과 CSV"],
    ["figures/", "보고서 그림 PNG"],
    ["sql/", "fertility_db.sql (MySQL Workbench용 테이블 생성·데이터 입력·분석 쿼리)"],
    ["powerbi/", "한일출산율_대시보드.pbix, Power BI 원본 데이터(xlsx)"],
    ["FertilityDashboard.pbip", "대시보드의 Power BI 프로젝트(PBIP) 원본"],
  ], [2.2, 6.0], { leftAll: true }),
  P(""),
  P("**주요 출처**", { align: AlignmentType.LEFT }),
  BUL("KOSIS 국가통계포털, 인구동향조사 시도별 합계출산율 외 (https://kosis.kr)"),
  BUL("e-Stat 統計ダッシュボード API, 総務省統計局 (https://dashboard.e-stat.go.jp)"),
  BUL("厚生労働省, 令和7(2025)年 人口動態統計月報年計(概数)"),
  BUL("World Bank, World Development Indicators: Fertility rate, total (SP.DYN.TFRT.IN)"),
];

const doc = new Document({
  creator: "전정재", title: "한국·일본 지역별 합계출산율 비교와 머신러닝 예측",
  styles: {
    default: { document: { run: { font: FONT, size: 21 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 32, bold: true, color: "0B0B0B" }, paragraph: { spacing: { before: 360, after: 160 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 25, bold: true, color: KR }, paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [
    { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 260 } } } }] },
    { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 320 } } } }] },
  ] },
  sections: [
    { properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1300, bottom: 1300, left: 1134, right: 1134 } } }, children: cover },
    {
      properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1300, bottom: 1300, left: 1134, right: 1134 } } },
      headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ text: "한국·일본 합계출산율 머신러닝 분석", font: FONT, size: 16, color: "898781" })] })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18, color: "898781" })] })] }) },
      children: [
        new Paragraph({ children: [new TextRun({ text: "목차", font: FONT, size: 32, bold: true })], spacing: { after: 200 } }),
        ...["요약", "1. 분석 배경과 목적", "2. 데이터 수집과 전처리", "3. 탐색적 데이터 분석", "4. 머신러닝 요인 분석", "5. 출산율 예측", "6. Power BI 대시보드", "7. 결론과 한계", "부록. 산출물 구성과 출처"].map((t) =>
          new Paragraph({ children: [new TextRun({ text: t, font: FONT, size: 23 })], spacing: { after: 140 }, indent: { left: 200 } })),
        PB(),
        ...summary, ...s1, ...s2, ...s3, ...s4, ...s5, ...s6, ...s7, ...appx,
      ],
    },
  ],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("written", OUT, buf.length); });
