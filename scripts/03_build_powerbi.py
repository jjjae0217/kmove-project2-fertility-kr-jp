"""
03_build_powerbi.py
Power BI Desktop이 저장한 PBIP(Power BI 프로젝트) 원본을 받아서
 - 시맨틱 모델(TMDL): 한글 열 이름, 정렬 열, DAX 측정값 추가
 - 보고서(PBIR): 3페이지 대시보드 시각적 개체 생성
을 코드로 작성한다. 결과 폴더를 Power BI Desktop에서 열어 .pbix로 저장하면 끝.
"""
import json, os, re, shutil, uuid, sys

SRC = sys.argv[1]   # Power BI가 저장한 PBIP 폴더(스테이징 복사본)
OUT = sys.argv[2]   # 수정본을 쓸 폴더
if os.path.exists(OUT):
    shutil.rmtree(OUT)
shutil.copytree(SRC, OUT)
SM = os.path.join(OUT, "FertilityDashboard.SemanticModel", "definition", "tables")
RP = os.path.join(OUT, "FertilityDashboard.Report", "definition")
U = lambda: str(uuid.uuid4())

# ------------------------------------------------------------------
# 1. TMDL 수정
# ------------------------------------------------------------------
RENAME = {
    "dim_region": {"country_name": "국가", "name_ko": "지역", "name_en": "영문명", "name_local": "현지명", "area_group": "권역"},
    "fact_region_year": {"year": "연도", "tfr": "합계출산율", "births": "출생아수", "population": "인구", "marriage_rate": "조혼인율",
                         "fm_age_f": "여성 초혼연령", "aged_share": "65세이상 비율", "density": "인구밀도", "net_mig_rate": "순이동률",
                         "income_rel": "상대소득", "daycare_per10k": "보육시설(인구만명당)", "female_emp_rate": "여성고용률",
                         "private_edu": "사교육비", "house_price_growth": "주택가격상승률", "job_ratio": "유효구인배율",
                         "waitlist_per10k_child": "보육대기아동(아동만명당)"},
    "fact_national_tfr": {"year": "연도", "country_name": "국가명", "type": "구분"},
    "fact_feature_importance": {"feature_ko": "변수", "scope": "모델 범위", "model": "모델 구분", "share_pct": "중요도 비중"},
    "fact_model_metrics": {"analysis": "분석", "validation": "검증방식", "model": "모델"},
    "fact_forecast_region": {},
    "fact_backtest_region": {"target_year": "예측연도"},
    "fact_shap_points": {"feature_ko": "변수", "feature_value": "변수값", "shap_value": "SHAP값", "year": "연도"},
}
NO_SUM = {"연도", "예측연도", "country_sort", "code"}
FIX_TYPES = {"fact_region_year": ["job_ratio", "waitlist_per10k_child"]}

MEASURES = {
    "fact_national_tfr": [
        ("한국 실적", 'CALCULATE(SUM(fact_national_tfr[tfr_actual]), fact_national_tfr[country] = "KR")', "0.00"),
        ("한국 예측", 'CALCULATE(SUM(fact_national_tfr[tfr_forecast]), fact_national_tfr[country] = "KR")', "0.00"),
        ("일본 실적", 'CALCULATE(SUM(fact_national_tfr[tfr_actual]), fact_national_tfr[country] = "JP")', "0.00"),
        ("일본 예측", 'CALCULATE(SUM(fact_national_tfr[tfr_forecast]), fact_national_tfr[country] = "JP")', "0.00"),
        ("한국 2025 합계출산율", 'CALCULATE(SUM(fact_national_tfr[tfr_actual]), fact_national_tfr[country] = "KR", fact_national_tfr[연도] = 2025)', "0.00"),
        ("일본 2025 합계출산율", 'CALCULATE(SUM(fact_national_tfr[tfr_actual]), fact_national_tfr[country] = "JP", fact_national_tfr[연도] = 2025)', "0.00"),
        ("한국 2030 예측", 'CALCULATE(SUM(fact_national_tfr[tfr_forecast]), fact_national_tfr[country] = "KR", fact_national_tfr[연도] = 2030)', "0.00"),
        ("일본 2030 예측", 'CALCULATE(SUM(fact_national_tfr[tfr_forecast]), fact_national_tfr[country] = "JP", fact_national_tfr[연도] = 2030)', "0.00"),
    ],
    "fact_region_year": [
        ("평균 합계출산율", "AVERAGE(fact_region_year[합계출산율])", "0.00"),
        ("평균 조혼인율", "AVERAGE(fact_region_year[조혼인율])", "0.0"),
        ("평균 여성 초혼연령", "AVERAGE(fact_region_year[여성 초혼연령])", "0.0"),
    ],
    "fact_forecast_region": [
        ("2025 실적", "AVERAGE(fact_forecast_region[tfr_2025])", "0.00"),
        ("2026 예측", "AVERAGE(fact_forecast_region[pred_2026])", "0.00"),
        ("예측 변화", "AVERAGE(fact_forecast_region[change])", "+0.000;-0.000;0.000"),
        ("한국 2026 상승 예측 지역", 'VAR up = CALCULATE(COUNTROWS(fact_forecast_region), fact_forecast_region[country] = "KR", fact_forecast_region[change] > 0) + 0 VAR n = CALCULATE(COUNTROWS(fact_forecast_region), fact_forecast_region[country] = "KR") RETURN FORMAT(up, "0") & " / " & FORMAT(n, "0")', None),
        ("일본 2026 상승 예측 지역", 'VAR up = CALCULATE(COUNTROWS(fact_forecast_region), fact_forecast_region[country] = "JP", fact_forecast_region[change] > 0) + 0 VAR n = CALCULATE(COUNTROWS(fact_forecast_region), fact_forecast_region[country] = "JP") RETURN FORMAT(up, "0") & " / " & FORMAT(n, "0")', None),
    ],
    "fact_model_metrics": [
        ("RMSE 값", "AVERAGE(fact_model_metrics[RMSE])", "0.000"),
        ("R2 값", "AVERAGE(fact_model_metrics[R2])", "0.00"),
        ("XGBoost 오차 개선율(나이브 대비)", '1 - DIVIDE(CALCULATE(AVERAGE(fact_model_metrics[RMSE]), fact_model_metrics[모델] = "XGBoost", fact_model_metrics[분석] = "모델B 내년 예측", fact_model_metrics[scope] = "ALL"), CALCULATE(AVERAGE(fact_model_metrics[RMSE]), fact_model_metrics[모델] = "나이브(올해=내년)", fact_model_metrics[분석] = "모델B 내년 예측", fact_model_metrics[scope] = "ALL"))', "0.0%"),
    ],
    "fact_feature_importance": [
        ("중요도(%)", "SUM(fact_feature_importance[중요도 비중])", "0.0"),
    ],
}
CALC_COLS = {
    "fact_model_metrics": [
        ("범위", 'SWITCH(fact_model_metrics[scope], "ALL", "전체", "KR", "한국", "JP", "일본", fact_model_metrics[scope])', "string"),
        ("범위 정렬", 'SWITCH(fact_model_metrics[scope], "ALL", 1, "KR", 2, "JP", 3, 9)', "int64"),
        ("모델 정렬", 'SWITCH(fact_model_metrics[모델], "나이브(올해=내년)", 1, "선형회귀", 2, "랜덤포레스트", 3, "XGBoost", 4, "ETS(감쇠추세)", 5, "ARIMA", 6, "앙상블 평균", 7, 9)', "int64"),
        ("모델명", 'fact_model_metrics[모델]', "string"),
    ],
    "fact_feature_importance": [
        ("범위 정렬", 'SWITCH(fact_feature_importance[country], "KR", 1, "JP", 2, 3)', "int64"),
    ],
}
SORT_BY = {"dim_region": {"국가": "country_sort"}, "fact_model_metrics": {"범위": "범위 정렬", "모델명": "모델 정렬"},
           "fact_feature_importance": {"모델 범위": "범위 정렬"}}


def q(name):
    return f"'{name}'" if re.search(r"[^A-Za-z0-9_]", name) else name


for table, ren in RENAME.items():
    p = os.path.join(SM, f"{table}.tmdl")
    s = open(p, encoding="utf-8").read()
    # 타입 수정 (일본 전용 열이 텍스트로 잡힌 문제)
    for c in FIX_TYPES.get(table, []):
        s = re.sub(rf"(\tcolumn {c}\n\t\tdataType: )string", r"\1double", s)
        if f'{{"{c}", type text}}' in s:
            s = s.replace(f'{{"{c}", type text}}', f'{{"{c}", type number}}')
        elif f'{{"{c}",' not in s:
            s = s.replace('}}, "ko")', f'}}, {{"{c}", type number}}}}, "ko")', 1)
    # 열 이름 변경 (sourceColumn은 그대로)
    for old, new in ren.items():
        s = re.sub(rf"^\tcolumn {re.escape(old)}\n", f"\tcolumn {q(new)}\n", s, flags=re.M)
    # 합계 금지 열
    def fix_sum(m):
        block = m.group(0)
        name = m.group(1).strip("'")
        if name in NO_SUM:
            block = re.sub(r"summarizeBy: \w+", "summarizeBy: none", block)
        if table in SORT_BY and name in SORT_BY[table]:
            block = block.replace("\t\tlineageTag:", f"\t\tsortByColumn: {q(SORT_BY[table][name])}\n\t\tlineageTag:", 1)
        return block
    s = re.sub(r"^\tcolumn ('[^']+'|\S+)\n(?:\t\t.*\n|\n(?=\t\t))*", fix_sum, s, flags=re.M)
    # 측정값 / 계산 열 추가 (테이블 lineageTag 바로 다음)
    add = ""
    for name, expr, fmt in MEASURES.get(table, []):
        add += f"\tmeasure {q(name)} = {expr}\n"
        if fmt:
            add += f"\t\tformatString: {fmt}\n"
        add += f"\t\tlineageTag: {U()}\n\n"
    for name, expr, dt in CALC_COLS.get(table, []):
        add += f"\tcolumn {q(name)} = {expr}\n\t\tdataType: {dt}\n\t\tlineageTag: {U()}\n\t\tsummarizeBy: none\n"
        if table in SORT_BY and name in SORT_BY[table]:
            add += f"\t\tsortByColumn: {q(SORT_BY[table][name])}\n"
        add += "\n"
    s = re.sub(r"^(table \S+\n\tlineageTag: \S+\n\n)", lambda m: m.group(1) + add, s, count=1)
    open(p, "w", encoding="utf-8").write(s)

# ------------------------------------------------------------------
# 2. PBIR 보고서
# ------------------------------------------------------------------
VC = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.11.0/schema.json"
PG = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
KR, JP, GRAY, KR_L, JP_L, NAVY = "#2A78D6", "#EB6834", "#B9B8B2", "#86B6EF", "#F3A27E", "#104281"
INK, INK2 = "#0B0B0B", "#52514E"


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def s_(t):
    return lit("'" + t.replace("'", "''") + "'")


def color(h):
    return {"solid": {"color": s_(h)}}


def col(e, p):
    return {"Column": {"Expression": {"SourceRef": {"Entity": e}}, "Property": p}}


def mea(e, p):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": e}}, "Property": p}}


def proj(field, active=False):
    k = list(field)[0]
    e = field[k]["Expression"]["SourceRef"]["Entity"]
    p = field[k]["Property"]
    d = {"field": field, "queryRef": f"{e}.{p}", "nativeQueryRef": p}
    if active:
        d["active"] = True
    return d


def container(title=None, bg=True):
    o = {}
    if title:
        o["title"] = [{"properties": {"show": lit("true"), "text": s_(title), "fontSize": lit("12D"), "bold": lit("true"), "fontColor": color(INK)}}]
    else:
        o["title"] = [{"properties": {"show": lit("false")}}]
    if bg:
        o["background"] = [{"properties": {"show": lit("true"), "color": color("#FFFFFF"), "transparency": lit("0D")}}]
        o["border"] = [{"properties": {"show": lit("true"), "color": color("#E1E0D9"), "radius": lit("8D")}}]
    o["dropShadow"] = [{"properties": {"show": lit("false")}}]
    return o


def series_color_by_value(entity, prop, mapping):
    out = []
    for val, hexv in mapping.items():
        out.append({"properties": {"fill": color(hexv)},
                    "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": col(entity, prop), "Right": {"Literal": {"Value": f"'{val}'"}}}}}]}})
    return out


def series_color_by_measure(entity, mapping):
    return [{"properties": {"fill": color(h)}, "selector": {"metadata": f"{entity}.{m}"}} for m, h in mapping.items()]


def filt_in(name, entity, prop, values, kind="str"):
    lits = [[{"Literal": {"Value": (f"'{v}'" if kind == "str" else f"{v}L")}}] for v in values]
    return {"name": name, "field": col(entity, prop), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "f", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": prop}}], "Values": lits}}}]}}


def visual(name, vtype, pos, query=None, objects=None, cont=None, filters=None, sort=None):
    x, y, w, h = pos
    v = {"visualType": vtype}
    if query:
        v["query"] = {"queryState": query}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": sort[0], "direction": sort[1]}], "isDefaultSort": False}
    if objects:
        v["objects"] = objects
    v["visualContainerObjects"] = cont if cont is not None else container()
    if vtype not in ("textbox",):
        v["drillFilterOtherVisuals"] = True
    d = {"$schema": VC, "name": name, "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0}, "visual": v}
    if filters:
        d["filterConfig"] = {"filters": filters}
    return d


def textbox(name, pos, title, subtitle):
    paras = [{"textRuns": [{"value": title, "textStyle": {"fontWeight": "bold", "fontSize": "20pt", "color": INK}}]},
             {"textRuns": [{"value": subtitle, "textStyle": {"fontSize": "10pt", "color": INK2}}]}]
    return visual(name, "textbox", pos, objects={"general": [{"properties": {"paragraphs": paras}}]}, cont=container(bg=False))


def card(name, pos, entity, measure, value_color):
    objs = {"labels": [{"properties": {"fontSize": lit("30D"), "color": color(value_color), "labelDisplayUnits": lit("1D")}}],
            "categoryLabels": [{"properties": {"show": lit("true"), "fontSize": lit("11D"), "color": color(INK2)}}]}
    return visual(name, "card", pos, query={"Values": {"projections": [proj(mea(entity, measure))]}}, objects=objs)


def slicer(name, pos, entity, prop, title):
    objs = {"data": [{"properties": {"mode": s_("Dropdown")}}],
            "selection": [{"properties": {"selectAllCheckboxEnabled": lit("true"), "singleSelect": lit("false")}}],
            "header": [{"properties": {"show": lit("false")}}]}
    return visual(name, "slicer", pos, query={"Values": {"projections": [proj(col(entity, prop), active=True)]}}, objects=objs, cont=container(title))


def legend(pos="'Top'"):
    return [{"properties": {"show": lit("true"), "position": lit(pos), "showTitle": lit("false")}}]


pages = []

# ---------------- 페이지 1: 개요 ----------------
P1 = "59289d2255d05203d858"
v1 = []
v1.append(textbox("p1title", (20, 6, 1240, 66), "한국·일본 합계출산율 비교 대시보드",
                  "출처: KOSIS 인구동향조사 · 日 후생노동성 인구동태통계(e-Stat) · World Bank WDI   |   실적 1960~2025년, 예측 2026~2030년"))
for i, (m, c) in enumerate([("한국 2025 합계출산율", KR), ("일본 2025 합계출산율", JP), ("한국 2030 예측", KR), ("일본 2030 예측", JP)]):
    v1.append(card(f"p1card{i}", (20 + i * 314, 80, 298, 92), "fact_national_tfr", m, c))
ln_objs = {
    "dataPoint": series_color_by_measure("fact_national_tfr", {"한국 실적": KR, "한국 예측": KR_L, "일본 실적": JP, "일본 예측": JP_L}),
    "lineStyles": [{"properties": {"strokeWidth": lit("3D"), "showMarker": lit("false")}}] + [
        {"properties": {"lineStyle": s_("dashed")}, "selector": {"metadata": f"fact_national_tfr.{m}"}} for m in ["한국 예측", "일본 예측"]],
    "legend": legend(),
    "categoryAxis": [{"properties": {"showAxisTitle": lit("false")}}],
    "valueAxis": [{"properties": {"showAxisTitle": lit("true"), "titleText": s_("합계출산율(명)")}}],
}
v1.append(visual("c43402c8123b4a70724a", "lineChart", (20, 186, 760, 520),
                 query={"Category": {"projections": [proj(col("fact_national_tfr", "연도"), active=True)]},
                        "Y": {"projections": [proj(mea("fact_national_tfr", m)) for m in ["한국 실적", "한국 예측", "일본 실적", "일본 예측"]]}},
                 objects=ln_objs, cont=container("합계출산율 추이와 2030년 예측 (연한 색 = ETS·ARIMA 앙상블 예측)"),
                 sort=(col("fact_national_tfr", "연도"), "Ascending")))
v1.append(slicer("p1slicer", (800, 186, 460, 70), "dim_region", "국가", "국가 선택"))
v1.append(visual("p1bar", "barChart", (800, 266, 460, 440),
                 query={"Category": {"projections": [proj(col("dim_region", "지역"), active=True)]},
                        "Series": {"projections": [proj(col("dim_region", "국가"))]},
                        "Y": {"projections": [proj(mea("fact_region_year", "평균 합계출산율"))]}},
                 objects={"dataPoint": series_color_by_value("dim_region", "국가", {"한국": KR, "일본": JP}),
                          "legend": legend(), "labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D"), "labelPrecision": lit("2L")}}],
                          "categoryAxis": [{"properties": {"showAxisTitle": lit("false")}}],
                          "valueAxis": [{"properties": {"showAxisTitle": lit("false")}}]},
                 cont=container("2025년 지역별 합계출산율"),
                 filters=[filt_in("fyear2025", "fact_region_year", "연도", [2025], "int")],
                 sort=(mea("fact_region_year", "평균 합계출산율"), "Descending")))
pages.append((P1, "① 개요", v1))

# ---------------- 페이지 2: 지역 요인 탐색 ----------------
P2 = "a1f0c2d3e4b5a6978812"
v2 = []
v2.append(textbox("p2title", (20, 6, 1240, 66), "지역별 출산율과 요인 탐색",
                  "점 하나 = 한 지역(한국 17개 시도, 일본 47개 도도부현). 재생 버튼으로 2000~2025년 변화를 볼 수 있습니다."))
v2.append(visual("p2scatter", "scatterChart", (20, 80, 760, 626),
                 query={"Category": {"projections": [proj(col("dim_region", "지역"), active=True)]},
                        "Series": {"projections": [proj(col("dim_region", "국가"))]},
                        "X": {"projections": [proj(mea("fact_region_year", "평균 조혼인율"))]},
                        "Y": {"projections": [proj(mea("fact_region_year", "평균 합계출산율"))]},
                        "Play": {"projections": [proj(col("fact_region_year", "연도"))]}},
                 objects={"dataPoint": series_color_by_value("dim_region", "국가", {"한국": KR, "일본": JP}),
                          "legend": legend(),
                          "categoryAxis": [{"properties": {"showAxisTitle": lit("true"), "titleText": s_("조혼인율(인구 천명당)")}}],
                          "valueAxis": [{"properties": {"showAxisTitle": lit("true"), "titleText": s_("합계출산율")}}]},
                 cont=container("혼인율과 합계출산율의 관계 (▶ 재생: 2000~2023년 변화)"),
                 filters=[filt_in("fyears_sc", "fact_region_year", "연도", list(range(2000, 2024)), "int")]))
v2.append(slicer("p2slicer", (800, 80, 460, 70), "dim_region", "국가", "국가 선택"))
v2.append(visual("p2imp", "clusteredBarChart", (800, 160, 460, 300),
                 query={"Category": {"projections": [proj(col("fact_feature_importance", "변수"), active=True)]},
                        "Series": {"projections": [proj(col("fact_feature_importance", "모델 범위"))]},
                        "Y": {"projections": [proj(mea("fact_feature_importance", "중요도(%)"))]}},
                 objects={"dataPoint": series_color_by_value("fact_feature_importance", "모델 범위", {"한국": KR, "일본": JP}),
                          "legend": legend(), "labels": [{"properties": {"show": lit("true"), "labelPrecision": lit("0L")}}],
                          "categoryAxis": [{"properties": {"showAxisTitle": lit("false")}}],
                          "valueAxis": [{"properties": {"showAxisTitle": lit("false")}}]},
                 cont=container("출산율 설명 요인 중요도 (XGBoost + SHAP, %)"),
                 filters=[filt_in("fmodel", "fact_feature_importance", "모델 구분", ["공통 변수 모델"]),
                          filt_in("fscope", "fact_feature_importance", "모델 범위", ["한국", "일본"])],
                 sort=(mea("fact_feature_importance", "중요도(%)"), "Descending")))
v2.append(visual("p2line", "lineChart", (800, 470, 460, 236),
                 query={"Category": {"projections": [proj(col("fact_region_year", "연도"), active=True)]},
                        "Series": {"projections": [proj(col("dim_region", "국가"))]},
                        "Y": {"projections": [proj(mea("fact_region_year", "평균 여성 초혼연령"))]}},
                 objects={"dataPoint": series_color_by_value("dim_region", "국가", {"한국": KR, "일본": JP}),
                          "lineStyles": [{"properties": {"strokeWidth": lit("3D")}}],
                          "legend": legend(), "categoryAxis": [{"properties": {"showAxisTitle": lit("false")}}],
                          "valueAxis": [{"properties": {"showAxisTitle": lit("false")}}]},
                 cont=container("여성 평균 초혼연령 추이 (지역 단순평균, 세)"),
                 filters=[filt_in("fyears", "fact_region_year", "연도", list(range(2000, 2024)), "int")],
                 sort=(col("fact_region_year", "연도"), "Ascending")))
pages.append((P2, "② 지역 요인 탐색", v2))

# ---------------- 페이지 3: 머신러닝 예측 ----------------
P3 = "b2e1d3c4f5a6b7c8d9e0"
v3 = []
v3.append(textbox("p3title", (20, 6, 1240, 66), "머신러닝 예측 결과",
                  "내년 예측: 시차 변수 XGBoost + 선형회귀 앙상블 (2022~2025 백테스트로 검증) · 요인분석: 같은 해 변수로 출산율 설명"))
v3.append(card("p3card0", (20, 80, 298, 92), "fact_forecast_region", "한국 2026 상승 예측 지역", KR))
v3.append(card("p3card1", (334, 80, 298, 92), "fact_forecast_region", "일본 2026 상승 예측 지역", JP))
v3.append(card("p3card2", (648, 80, 298, 92), "fact_model_metrics", "XGBoost 오차 개선율(나이브 대비)", NAVY))
v3.append(slicer("p3slicer", (962, 80, 298, 92), "dim_region", "국가", "국가 선택"))
v3.append(visual("p3bar", "clusteredBarChart", (20, 186, 620, 520),
                 query={"Category": {"projections": [proj(col("dim_region", "지역"), active=True)]},
                        "Y": {"projections": [proj(mea("fact_forecast_region", "2025 실적")), proj(mea("fact_forecast_region", "2026 예측"))]}},
                 objects={"dataPoint": series_color_by_measure("fact_forecast_region", {"2025 실적": GRAY, "2026 예측": KR}),
                          "legend": legend(), "labels": [{"properties": {"show": lit("true"), "labelPrecision": lit("2L")}}],
                          "categoryAxis": [{"properties": {"showAxisTitle": lit("false")}}],
                          "valueAxis": [{"properties": {"showAxisTitle": lit("false")}}]},
                 cont=container("지역별 2026년 합계출산율 예측 vs 2025년 실적"),
                 sort=(mea("fact_forecast_region", "2026 예측"), "Descending")))
v3.append(visual("p3col", "clusteredColumnChart", (660, 186, 600, 270),
                 query={"Category": {"projections": [proj(col("fact_model_metrics", "범위"), active=True)]},
                        "Series": {"projections": [proj(col("fact_model_metrics", "모델명"))]},
                        "Y": {"projections": [proj(mea("fact_model_metrics", "RMSE 값"))]}},
                 objects={"dataPoint": series_color_by_value("fact_model_metrics", "모델명", {"나이브(올해=내년)": GRAY, "선형회귀": KR_L, "XGBoost": NAVY}),
                          "legend": legend(), "labels": [{"properties": {"show": lit("true"), "labelPrecision": lit("3L")}}],
                          "categoryAxis": [{"properties": {"showAxisTitle": lit("false")}}],
                          "valueAxis": [{"properties": {"showAxisTitle": lit("false")}}]},
                 cont=container("내년 출산율 예측 오차 RMSE (백테스트 2022~2025, 낮을수록 좋음)"),
                 filters=[filt_in("fan", "fact_model_metrics", "분석", ["모델B 내년 예측"]),
                          filt_in("fsc", "fact_model_metrics", "범위", ["전체", "한국", "일본"])],
                 sort=(col("fact_model_metrics", "범위"), "Ascending")))
v3.append(visual("p3table", "tableEx", (660, 466, 600, 240),
                 query={"Values": {"projections": [proj(col("fact_model_metrics", "검증방식")), proj(col("fact_model_metrics", "모델명")),
                                                   proj(mea("fact_model_metrics", "RMSE 값")), proj(mea("fact_model_metrics", "R2 값"))]}},
                 objects={"columnHeaders": [{"properties": {"fontSize": lit("10D"), "bold": lit("true")}}],
                          "values": [{"properties": {"fontSize": lit("10D")}}],
                          "total": [{"properties": {"totals": lit("false")}}]},
                 cont=container("요인분석 모델 성능 (한·일 통합 모델, 전체 지역)"),
                 filters=[filt_in("fan2", "fact_model_metrics", "분석", ["모델A 요인분석"]),
                          filt_in("fsc2", "fact_model_metrics", "범위", ["전체"])]))
pages.append((P3, "③ 머신러닝 예측", v3))

# 쓰기
pdir = os.path.join(RP, "pages")
json.dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
           "pageOrder": [p[0] for p in pages], "activePageName": P1},
          open(os.path.join(pdir, "pages.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
for pid, pname, vs in pages:
    d = os.path.join(pdir, pid)
    os.makedirs(os.path.join(d, "visuals"), exist_ok=True)
    page = {"$schema": PG, "name": pid, "displayName": pname, "displayOption": "FitToPage", "height": 720, "width": 1280,
            "objects": {"background": [{"properties": {"color": color("#F4F4F1"), "transparency": lit("0D")}}]}}
    json.dump(page, open(os.path.join(d, "page.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    for i, v in enumerate(vs):
        v["position"]["tabOrder"] = i
        v["position"]["z"] = i
        vd = os.path.join(d, "visuals", v["name"])
        os.makedirs(vd, exist_ok=True)
        json.dump(v, open(os.path.join(vd, "visual.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("pages:", [(p[1], len(p[2])) for p in pages])
