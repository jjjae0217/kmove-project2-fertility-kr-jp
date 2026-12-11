"""05_build_sql.py — MySQL Workbench에서 바로 실행할 수 있는 SQL 스크립트 생성"""
import os, math
import pandas as pd
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(BASE, *p)

def v(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "NULL"
    if isinstance(x, (int,)) or (isinstance(x, float) and x.is_integer() and abs(x) < 1e15 and False):
        return str(x)
    if isinstance(x, float):
        return repr(round(x, 6))
    if isinstance(x, (bool,)):
        return "1" if x else "0"
    return "'" + str(x).replace("'", "''") + "'"

def inserts(table, df, cols):
    out, rows = [], []
    for r in df[cols].itertuples(index=False):
        rows.append("(" + ", ".join(v(x.item() if hasattr(x, "item") else x) for x in r) + ")")
    for i in range(0, len(rows), 300):
        out.append(f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n" + ",\n".join(rows[i:i+300]) + ";")
    return "\n".join(out)

rm = pd.read_csv(D("data", "region_master.csv"), dtype={"code": str})
kr = pd.read_csv(D("data", "panel_kr.csv"), dtype={"code": str})
jp = pd.read_csv(D("data", "panel_jp.csv"), dtype={"code": str})
nat = pd.read_csv(D("data", "national_tfr.csv"))
fc = pd.read_csv(D("results", "forecast_region_2026.csv"))
fcn = pd.read_csv(D("results", "forecast_national_2026_2030.csv"))
imp = pd.read_csv(D("results", "feature_importance.csv"))

common = ["region_id", "year", "tfr", "births", "population", "marriage_rate", "fm_age_f", "aged_share", "density", "net_mig_rate", "income_rel", "daycare_per10k"]
ry = pd.concat([kr[common + ["female_emp_rate", "private_edu", "house_price_growth"]], jp[common + ["job_ratio", "waitlist_per10k_child"]]], ignore_index=True)
ry = ry[ry.year >= 2000]
for c in ["female_emp_rate", "private_edu", "house_price_growth", "job_ratio", "waitlist_per10k_child"]:
    if c not in ry: ry[c] = None
ry["births"] = ry.births.astype("Int64")

sql = []
sql.append("""-- =====================================================================
-- 한국·일본 지역별 합계출산율 분석 DB (MySQL 8.x / MySQL Workbench)
-- 실행: Workbench에서 이 파일을 열고 번개 아이콘(전체 실행)
-- =====================================================================
DROP DATABASE IF EXISTS fertility_kr_jp;
CREATE DATABASE fertility_kr_jp DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE fertility_kr_jp;

-- 지역 마스터
CREATE TABLE region (
    region_id     VARCHAR(10) PRIMARY KEY,   -- KR-11, JP-13 ...
    country       CHAR(2)     NOT NULL,      -- KR / JP
    country_name  VARCHAR(10) NOT NULL,
    code          VARCHAR(5)  NOT NULL,
    name_ko       VARCHAR(20) NOT NULL,
    name_en       VARCHAR(20),
    name_local    VARCHAR(20),
    area_group    VARCHAR(20)
);

-- 지역 x 연도 패널
CREATE TABLE region_year (
    region_id              VARCHAR(10) NOT NULL,
    year                   SMALLINT    NOT NULL,
    tfr                    DECIMAL(5,3),   -- 합계출산율
    births                 INT,            -- 출생아 수
    population             DECIMAL(14,1),
    marriage_rate          DECIMAL(6,3),   -- 조혼인율(천명당)
    fm_age_f               DECIMAL(5,2),   -- 여성 평균초혼연령
    aged_share             DECIMAL(6,3),   -- 65세 이상 비율(%)
    density                DECIMAL(10,1),  -- 인구밀도(명/km2)
    net_mig_rate           DECIMAL(6,3),   -- 순이동률(%)
    income_rel             DECIMAL(6,4),   -- 1인당 소득(전국=1)
    daycare_per10k         DECIMAL(7,3),   -- 보육시설(인구 1만명당)
    female_emp_rate        DECIMAL(5,2),   -- (한국) 여성 고용률
    private_edu            DECIMAL(6,2),   -- (한국) 학생 1인당 월평균 사교육비(만원)
    house_price_growth     DECIMAL(7,3),   -- (한국) 주택매매가격 상승률(%)
    job_ratio              DECIMAL(5,2),   -- (일본) 유효구인배율
    waitlist_per10k_child  DECIMAL(8,3),   -- (일본) 보육 대기아동(아동 1만명당)
    PRIMARY KEY (region_id, year),
    FOREIGN KEY (region_id) REFERENCES region(region_id)
);

-- 국가 합계출산율 (실적)
CREATE TABLE national_tfr (
    country  CHAR(2)  NOT NULL,
    year     SMALLINT NOT NULL,
    tfr      DECIMAL(5,3),
    source   VARCHAR(60),
    PRIMARY KEY (country, year)
);

-- 국가 합계출산율 예측 (2026~2030, ETS/ARIMA 앙상블)
CREATE TABLE national_forecast (
    country   CHAR(2)  NOT NULL,
    year      SMALLINT NOT NULL,
    ets       DECIMAL(5,3),
    arima     DECIMAL(5,3),
    forecast  DECIMAL(5,3),
    lower_80  DECIMAL(5,3),
    upper_80  DECIMAL(5,3),
    PRIMARY KEY (country, year)
);

-- 지역별 2026 예측
CREATE TABLE region_forecast_2026 (
    region_id   VARCHAR(10) PRIMARY KEY,
    tfr_2025    DECIMAL(5,3),
    pred_xgb    DECIMAL(5,3),
    pred_lin    DECIMAL(5,3),
    pred_2026   DECIMAL(5,3),
    lower_80    DECIMAL(5,3),
    upper_80    DECIMAL(5,3),
    `change`    DECIMAL(6,3),
    FOREIGN KEY (region_id) REFERENCES region(region_id)
);

-- 변수 중요도 (XGBoost + SHAP)
CREATE TABLE feature_importance (
    scope          VARCHAR(10),
    feature        VARCHAR(30),
    feature_ko     VARCHAR(30),
    mean_abs_shap  DECIMAL(8,5),
    share_pct      DECIMAL(6,2),
    std_coef       DECIMAL(8,4)
);
""")
rm2 = rm.copy()
sql.append(inserts("region", rm2, ["region_id", "country", "country_name", "code", "name_ko", "name_en", "name_local", "area_group"]))
sql.append(inserts("region_year", ry, list(ry.columns)))
sql.append(inserts("national_tfr", nat, ["country", "year", "tfr", "source"]))
sql.append(inserts("national_forecast", fcn, ["country", "year", "ets", "arima", "forecast", "lower_80", "upper_80"]))
fc2 = fc.rename(columns={"change": "`change`"})
sql.append(inserts("region_forecast_2026", fc2, ["region_id", "tfr_2025", "pred_xgb", "pred_lin", "pred_2026", "lower_80", "upper_80", "`change`"]))
sql.append(inserts("feature_importance", imp, ["scope", "feature", "feature_ko", "mean_abs_shap", "share_pct", "std_coef"]))
sql.append("""
-- =====================================================================
-- 분석 쿼리 예시
-- =====================================================================
-- 1) 2025년 지역별 합계출산율 순위 (국가별)
SELECT r.country_name, r.name_ko, y.tfr,
       RANK() OVER (PARTITION BY r.country ORDER BY y.tfr DESC) AS rnk
FROM region_year y
JOIN region r ON r.region_id = y.region_id
WHERE y.year = 2025
ORDER BY r.country, rnk;

-- 2) 한·일 연도별 지역 평균 합계출산율과 조혼인율
SELECT r.country_name, y.year,
       ROUND(AVG(y.tfr), 3)           AS avg_tfr,
       ROUND(AVG(y.marriage_rate), 2) AS avg_marriage_rate,
       ROUND(AVG(y.fm_age_f), 2)      AS avg_fm_age_f
FROM region_year y
JOIN region r ON r.region_id = y.region_id
WHERE y.year BETWEEN 2005 AND 2023
GROUP BY r.country_name, y.year
ORDER BY r.country_name, y.year;

-- 3) 2015년 대비 2025년 합계출산율 변화가 큰 지역
SELECT r.country_name, r.name_ko,
       a.tfr AS tfr_2015, b.tfr AS tfr_2025,
       ROUND(b.tfr - a.tfr, 3) AS diff
FROM region_year a
JOIN region_year b ON b.region_id = a.region_id AND b.year = 2025
JOIN region r      ON r.region_id = a.region_id
WHERE a.year = 2015
ORDER BY diff;

-- 4) 2026년 출산율 상승이 예측된 한국 시도
SELECT r.name_ko, f.tfr_2025, f.pred_2026, f.`change`
FROM region_forecast_2026 f
JOIN region r ON r.region_id = f.region_id
WHERE r.country = 'KR' AND f.`change` > 0
ORDER BY f.`change` DESC;

-- 5) 국가별 변수 중요도 비교 (한국 vs 일본)
SELECT feature_ko,
       MAX(CASE WHEN scope = '한국' THEN share_pct END) AS kr_pct,
       MAX(CASE WHEN scope = '일본' THEN share_pct END) AS jp_pct
FROM feature_importance
WHERE scope IN ('한국', '일본')
GROUP BY feature_ko
ORDER BY kr_pct DESC;
""")
open(D("sql", "fertility_db.sql"), "w", encoding="utf-8").write("\n\n".join(sql))
print("rows region_year", len(ry))
