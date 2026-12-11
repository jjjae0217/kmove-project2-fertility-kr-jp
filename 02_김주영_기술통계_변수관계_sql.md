-- #####################################################################
-- SQL 데이터 탐색 (개인)  |  담당: 김주영
-- 담당 항목 : 3. 수치형 변수 기술 통계 / 4. 범주형 변수 기술 통계 / 11. 변수 간 중복 정보와 관계
-- 일정      : 11/12(목) 개인 작성 완료 → 11/13(금) 통합본(SQL탐색_통합본.sql)으로 병합
-- 대상      : fertility_kr_jp.region_year  (범주 정보는 region 마스터를 조인해서 사용)
-- 실행 환경 : MySQL 8.0 / MySQL Workbench
-- 결과 메모 : [결과]는 실행해서 나온 값, [해석]은 그걸 보고 판단한 내용
-- #####################################################################

USE fertility_kr_jp;


-- =====================================================================
-- 3. 수치형 변수 기술 통계
-- =====================================================================
-- 한국과 일본은 수준 자체가 달라서(예: 인구밀도, 보육시설 정의) 두 나라를 섞은 통계는
-- 해석이 어렵다. 그래서 모든 통계를 국가별로 나눠서 본다.
--
-- 분석 대상 수치형 변수
--   포함 : tfr, marriage_rate, fm_age_f, aged_share, density, net_mig_rate, income_rel,
--          daycare_per10k (공통 8개)
--          female_emp_rate, private_edu, house_price_growth (한국만)
--          job_ratio, waitlist_per10k_child (일본만)
--   별도 : births, population → 규모 변수라 지역 크기에 좌우됨. 3-1에서만 범위 확인
--   제외 : region_id(식별자), year(시간 → 10장에서 다룸)

-- 3-1. 기본 요약 예시 (한 컬럼씩 볼 때 쓰는 형태: tfr)
SELECT LEFT(region_id, 2)          AS country,
       COUNT(*)                    AS total_rows,
       COUNT(tfr)                  AS non_null_count,
       SUM(tfr IS NULL)            AS null_count,
       COUNT(DISTINCT tfr)         AS distinct_count,
       MIN(tfr)                    AS min_value,
       MAX(tfr)                    AS max_value,
       ROUND(AVG(tfr), 3)          AS mean_value,
       ROUND(STDDEV_SAMP(tfr), 3)  AS sample_stddev,
       MIN(births)                 AS min_births,
       MAX(births)                 AS max_births,
       MIN(population)             AS min_population,
       MAX(population)             AS max_population
FROM region_year
GROUP BY LEFT(region_id, 2);
-- [결과] tfr 결측 0. 한국 0.552 ~ 1.893 (평균 1.171, 표준편차 0.247), 일본 0.960 ~ 1.960 (평균 1.411, 표준편차 0.153)
--        고유값 수가 일본 91개, 한국 347개 → 일본은 소수 둘째 자리까지만 공표돼서 값이 많이 겹침
--        출생아 수 1,054 ~ 141,704명, 인구 10만 ~ 1,424만 명으로 지역 규모 차이가 매우 큼

-- 3-2. 모든 수치형 변수 한 번에: 유효 수, 결측, 고유값, 평균, 표준편차, 최소, Q1, 중앙값, Q3, 최대
--      MySQL 8.0에는 PERCENTILE_CONT가 없어서 ROW_NUMBER로 위치를 구하고 선형 보간했다.
--      (pandas quantile 기본값과 같은 방식)
WITH long_v AS (
    SELECT LEFT(region_id, 2) AS country, 'tfr' AS var, tfr AS val FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'marriage_rate',         marriage_rate         FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'fm_age_f',              fm_age_f              FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'aged_share',            aged_share            FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'density',               density               FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'net_mig_rate',          net_mig_rate          FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'income_rel',            income_rel            FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'daycare_per10k',        daycare_per10k        FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'female_emp_rate',       female_emp_rate       FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'private_edu',           private_edu           FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'house_price_growth',    house_price_growth    FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'job_ratio',             job_ratio             FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'waitlist_per10k_child', waitlist_per10k_child FROM region_year
),
basic AS (
    SELECT country, var,
           COUNT(val)          AS non_null_count,
           SUM(val IS NULL)    AS null_count,
           COUNT(DISTINCT val) AS distinct_count,
           AVG(val)            AS mean_value,
           STDDEV_SAMP(val)    AS sample_stddev,
           MIN(val)            AS min_value,
           MAX(val)            AS max_value
    FROM long_v
    GROUP BY country, var
),
ranked AS (
    SELECT country, var, val,
           ROW_NUMBER() OVER (PARTITION BY country, var ORDER BY val) AS rn,
           COUNT(*)     OVER (PARTITION BY country, var)              AS n
    FROM long_v
    WHERE val IS NOT NULL
),
pos AS (
    SELECT country, var, n,
           MAX(CASE WHEN rn = FLOOR(0.25 * (n - 1)) + 1 THEN val END) AS q1_lo,
           MAX(CASE WHEN rn = CEIL(0.25 * (n - 1)) + 1  THEN val END) AS q1_hi,
           MAX(CASE WHEN rn = FLOOR(0.50 * (n - 1)) + 1 THEN val END) AS q2_lo,
           MAX(CASE WHEN rn = CEIL(0.50 * (n - 1)) + 1  THEN val END) AS q2_hi,
           MAX(CASE WHEN rn = FLOOR(0.75 * (n - 1)) + 1 THEN val END) AS q3_lo,
           MAX(CASE WHEN rn = CEIL(0.75 * (n - 1)) + 1  THEN val END) AS q3_hi
    FROM ranked
    GROUP BY country, var, n
)
SELECT b.country,
       b.var,
       b.non_null_count,
       b.null_count,
       b.distinct_count,
       ROUND(b.mean_value, 3)    AS mean_value,
       ROUND(b.sample_stddev, 3) AS sample_stddev,
       ROUND(b.min_value, 3)     AS min_value,
       ROUND(p.q1_lo + (0.25 * (p.n - 1) - FLOOR(0.25 * (p.n - 1))) * (p.q1_hi - p.q1_lo), 3) AS q1,
       ROUND(p.q2_lo + (0.50 * (p.n - 1) - FLOOR(0.50 * (p.n - 1))) * (p.q2_hi - p.q2_lo), 3) AS median_value,
       ROUND(p.q3_lo + (0.75 * (p.n - 1) - FLOOR(0.75 * (p.n - 1))) * (p.q3_hi - p.q3_lo), 3) AS q3,
       ROUND(b.max_value, 3)     AS max_value
FROM basic AS b
INNER JOIN pos AS p
        ON p.country = b.country AND p.var = b.var
ORDER BY b.country DESC, FIELD(b.var, 'tfr', 'marriage_rate', 'fm_age_f', 'aged_share', 'density',
         'net_mig_rate', 'income_rel', 'daycare_per10k', 'female_emp_rate', 'private_edu',
         'house_price_growth', 'job_ratio', 'waitlist_per10k_child');
-- [결과] 국가별 기술 통계 (2026-11-11 실행)
-- | 국가 | 컬럼                  | 유효 수 | 결측 | 고유값 | 평균     | 표준편차 | 최소    | Q1      | 중앙값  | Q3       | 최대      |
-- |------|-----------------------|---------|------|--------|----------|----------|---------|---------|---------|----------|-----------|
-- | KR   | tfr                   | 430     | 0    | 347    | 1.171    | 0.247    | 0.552   | 0.975   | 1.206   | 1.358    | 1.893     |
-- | KR   | marriage_rate         | 430     | 0    | 48     | 5.374    | 1.101    | 3.000   | 4.500   | 5.500   | 6.200    | 8.200     |
-- | KR   | fm_age_f              | 430     | 0    | 316    | 29.206   | 1.663    | 25.350  | 27.858  | 29.470  | 30.543   | 32.440    |
-- | KR   | aged_share            | 430     | 0    | 425    | 13.199   | 5.021    | 3.963   | 9.375   | 12.746  | 16.518   | 27.857    |
-- | KR   | density               | 427     | 3    | 399    | 2171.604 | 3780.027 | 88.200  | 219.550 | 761.300 | 2771.650 | 16364.000 |
-- | KR   | net_mig_rate          | 430     | 0    | 52     | 0.185    | 2.428    | -2.900  | -0.500  | -0.200  | 0.300    | 29.000    |
-- | KR   | income_rel            | 429     | 1    | 391    | 0.910    | 0.229    | 0.661   | 0.777   | 0.837   | 0.921    | 1.800     |
-- | KR   | daycare_per10k        | 414     | 16   | 404    | 6.771    | 1.835    | 3.021   | 5.410   | 6.456   | 7.951    | 11.828    |
-- | KR   | female_emp_rate       | 425     | 5    | 160    | 50.463   | 4.568    | 39.400  | 47.200  | 49.900  | 53.000   | 66.000    |
-- | KR   | private_edu           | 284     | 146  | 181    | 27.662   | 9.491    | 15.500  | 20.375  | 25.050  | 32.500   | 67.300    |
-- | KR   | house_price_growth    | 348     | 82   | 331    | 1.934    | 5.368    | -17.735 | -1.027  | 1.114   | 3.554    | 37.006    |
-- | JP   | tfr                   | 1222    | 0    | 91     | 1.411    | 0.153    | 0.960   | 1.310   | 1.410   | 1.510    | 1.960     |
-- | JP   | marriage_rate         | 1128    | 94   | 947    | 4.807    | 0.832    | 2.519   | 4.274   | 4.790   | 5.323    | 7.278     |
-- | JP   | fm_age_f              | 1128    | 94   | 46     | 28.451   | 0.928    | 26.100  | 27.700  | 28.700  | 29.100   | 30.700    |
-- | JP   | aged_share            | 1222    | 0    | 1180   | 26.168   | 5.08     | 12.842  | 22.474  | 26.043  | 30.141   | 39.681    |
-- | JP   | density               | 1175    | 47   | 1038   | 652.062  | 1166.834 | 64.300  | 175.250 | 269.500 | 486.050  | 6444.700  |
-- | JP   | net_mig_rate          | 1175    | 47   | 115    | -0.142   | 0.204    | -1.580  | -0.270  | -0.160  | -0.050   | 0.740     |
-- | JP   | income_rel            | 1175    | 47   | 863    | 0.896    | 0.156    | 0.620   | 0.808   | 0.883   | 0.945    | 1.860     |
-- | JP   | daycare_per10k        | 1175    | 47   | 922    | 2.180    | 0.711    | 0.518   | 1.625   | 2.082   | 2.675    | 4.484     |
-- | JP   | job_ratio             | 1222    | 0    | 169    | 0.924    | 0.414    | 0.210   | 0.560   | 0.905   | 1.240    | 2.000     |
-- | JP   | waitlist_per10k_child | 1128    | 94   | 864    | 7.857    | 12.98    | 0.000   | 0.383   | 3.535   | 10.292   | 104.476   |

-- 3-3. 치우침 확인: 평균과 중앙값 차이를 표준편차로 나눈 값 (|값|이 0.2를 넘으면 치우친 편)
WITH long_v AS (
    SELECT LEFT(region_id, 2) AS country, 'density' AS var, density AS val FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'net_mig_rate', net_mig_rate FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'income_rel',   income_rel   FROM region_year
    UNION ALL SELECT LEFT(region_id, 2), 'waitlist_per10k_child', waitlist_per10k_child FROM region_year
),
ranked AS (
    SELECT country, var, val,
           ROW_NUMBER() OVER (PARTITION BY country, var ORDER BY val) AS rn,
           COUNT(*)     OVER (PARTITION BY country, var)              AS n
    FROM long_v
    WHERE val IS NOT NULL
)
SELECT country, var,
       ROUND(AVG(val), 3) AS mean_value,
       ROUND(AVG(CASE WHEN rn IN (FLOOR((n + 1) / 2), CEIL((n + 1) / 2)) THEN val END), 3) AS median_value,
       ROUND((AVG(val) - AVG(CASE WHEN rn IN (FLOOR((n + 1) / 2), CEIL((n + 1) / 2)) THEN val END))
             / STDDEV_SAMP(val), 2) AS skew_hint
FROM ranked
GROUP BY country, var
ORDER BY ABS(skew_hint) DESC;
-- [결과] 평균이 중앙값보다 뚜렷이 큰(오른쪽 꼬리) 변수
--        한국 인구밀도 2,172 vs 761, 일본 인구밀도 652 vs 270, 일본 대기아동 7.86 vs 3.54, 한국 소득 0.910 vs 0.837

-- [결과 요약]
-- - 분포가 비대칭이거나 범위가 넓은 변수: 인구밀도(두 나라 모두, 서울·도쿄가 끌어올림) → 로그 변환 필요
--   일본 보육 대기아동은 0이 많고 최대 104.5까지 꼬리가 김
-- - 업무적으로 불가능해 보이는 값: 없음 (9장 범위 검사와 같은 결론)
-- - 두 나라 수준 차이가 큰 변수: 65세 이상 비율(한국 평균 13.2%, 일본 26.2%), 보육시설(한국 6.8, 일본 2.2곳/1만 명)
--   → 보육시설은 시설 범위 정의가 달라 두 나라 수치를 직접 비교하지 않음
-- - 추가 확인: 한국 순이동률 최대 29.0(세종), 일본 소득 최대 1.86(도쿄)


-- =====================================================================
-- 4. 범주형 변수 기술 통계
-- =====================================================================
-- region_year 안의 범주 정보는 region_id(지역 코드)뿐이다.
-- 국가는 region_id 앞 두 글자로, 권역·지역명은 region 마스터를 조인해서 본다.
--
-- 분석 대상 범주형 변수
--   region_id (64개 지역 코드) / country (KR, JP) / area_group (한국 2개, 일본 8개 권역)

-- 4-1. 국가별 행 수와 비율 (분모 = 전체 행)
SELECT LEFT(region_id, 2) AS category_value,
       COUNT(*)           AS row_count,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM region_year), 2) AS pct_of_all_rows
FROM region_year
GROUP BY LEFT(region_id, 2)
ORDER BY row_count DESC;
-- [결과] JP 1,222행(73.97%), KR 430행(26.03%) → 그냥 합쳐서 학습하면 일본 패턴이 주도함

-- 4-2. 권역별 행 수와 비율 (분모 = 해당 국가 행)
SELECT r.country,
       r.area_group                AS category_value,
       COUNT(DISTINCT r.region_id) AS region_count,
       COUNT(*)                    AS row_count,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY r.country), 2) AS pct_in_country
FROM region_year AS y
INNER JOIN region AS r
        ON r.region_id = y.region_id
GROUP BY r.country, r.area_group
ORDER BY r.country DESC, row_count DESC;
-- [결과] 한국: 비수도권 14곳 352행(81.86%), 수도권 3곳 78행(18.14%)
--        일본: 中部 9곳(19.15%)이 가장 많고 北海道 1곳(2.13%)이 가장 적음

-- 4-3. 지역 코드별 행 수 (적은 순 10개: 희소 범주 확인)
SELECT y.region_id,
       r.name_ko,
       COUNT(*) AS row_count
FROM region_year AS y
INNER JOIN region AS r
        ON r.region_id = y.region_id
GROUP BY y.region_id, r.name_ko
ORDER BY row_count, y.region_id
LIMIT 10;
-- [결과] 세종 14행이 가장 적고 나머지 지역은 모두 26행

-- 4-4. 결측·공백 값
SELECT SUM(region_id IS NULL)       AS null_count,
       SUM(TRIM(region_id) = '')    AS blank_count
FROM region_year;
-- [결과] NULL 0, 공백 0

-- 4-5. 대소문자·앞뒤 공백을 정리하면 범주가 합쳐지는지
SELECT COUNT(DISTINCT region_id)              AS raw_distinct,
       COUNT(DISTINCT UPPER(TRIM(region_id))) AS normalized_distinct
FROM region_year;
-- [결과] 64 = 64 → 대소문자·공백 표기 차이 없음

-- 4-6. 코드 형식 검사: 'KR-' 또는 'JP-' + 숫자 2자리가 아닌 코드
SELECT region_id, COUNT(*) AS row_count
FROM region_year
WHERE region_id NOT REGEXP '^(KR|JP)-[0-9]{2}$'
GROUP BY region_id;
-- [결과] 0건 (모든 코드가 'KR-00' / 'JP-00' 형식)

-- 4-7. 지역 마스터 표기 확인: 같은 이름이 두 번 이상 나오는지
SELECT name_ko, COUNT(*) AS cnt
FROM region
GROUP BY name_ko
HAVING COUNT(*) > 1;
-- [결과] 0건 (지역명 중복 없음)

-- [결과 요약]
-- | 컬럼                         | 고유 범주 수 | 결측 | 주요 범주와 빈도 / 비율                       | 희소 범주              | 코드 의미 확인 |
-- |------------------------------|-------------:|-----:|-----------------------------------------------|------------------------|----------------|
-- | country (region_id 앞 2자리) | 2            | 0    | JP 1,222 (74.0%), KR 430 (26.0%)              | -                      | - |
-- | area_group (region 조인)     | 10           | 0    | 비수도권 352, 中部 234, 九州・沖縄 208        | 北海道 1곳, 수도권 3곳 | 일본 권역명이 일본어로 저장됨 |
-- | region_id                    | 64           | 0    | 지역당 26행                                   | 세종 14행              | 시도·도도부현 코드와 일치 |
-- - 표기 불일치: 없음. 다만 권역명이 한국은 한글, 일본은 일본어라 보고서·대시보드에서는 한글로 바꿔 표시
-- - 범주 수가 많은 컬럼: region_id(64개) → 모델 입력이 아니라 지역 그룹 교차검증 단위로 사용
-- - 北海道처럼 지역이 1곳인 권역은 권역 비교에서 해석 주의


-- =====================================================================
-- 11. 변수 간 중복 정보와 관계
-- =====================================================================
-- 같은 정보를 다른 형태로 담은 컬럼(파생·합계 관계)과 서로 강하게 같이 움직이는 컬럼을 찾는다.
-- 상관계수는 SQL로 계산했지만, 다중공선성 판단은 Python(VIF 등)에서 다시 확인한다.

-- 11-1. births·population과 조출생률(births / population × 1,000)
--       조출생률은 합계출산율과 거의 같은 정보라서 모델 입력에 넣으면 정답을 미리 보는 셈이 된다.
SELECT LEFT(region_id, 2) AS country,
       ROUND((AVG(tfr * cbr) - AVG(tfr) * AVG(cbr)) / (STDDEV_POP(tfr) * STDDEV_POP(cbr)), 3) AS corr_tfr_cbr,
       ROUND((AVG(tfr * births) - AVG(tfr) * AVG(births)) / (STDDEV_POP(tfr) * STDDEV_POP(births)), 3) AS corr_tfr_births
FROM (
    SELECT region_id, tfr, births, births / population * 1000 AS cbr
    FROM region_year
) AS t
GROUP BY LEFT(region_id, 2);
-- [결과] tfr과 조출생률 상관: 한국 0.822, 일본 0.446 / tfr과 출생아 수: 한국 -0.022, 일본 -0.427
-- [해석] 조출생률은 목표와 같은 방향의 정보라 입력으로 쓰면 누수. 출생아 수는 지역 크기만 반영함
--        (일본은 대도시일수록 출생아는 많고 출산율은 낮아서 음의 상관)

-- 11-2. density와 population: 면적이 고정이면 같은 지역 안에서는 비례한다
--       지역별 population / density(= 면적 km²)의 변동계수가 0에 가까우면 사실상 같은 정보
SELECT LEFT(region_id, 2) AS country,
       ROUND(AVG(cv_area), 4) AS avg_cv_of_area,
       ROUND(MAX(cv_area), 4) AS max_cv_of_area
FROM (
    SELECT region_id,
           STDDEV_POP(population / density) / AVG(population / density) AS cv_area
    FROM region_year
    WHERE density IS NOT NULL
    GROUP BY region_id
) AS t
GROUP BY LEFT(region_id, 2);
-- [결과] 일본은 지역별 '인구 ÷ 밀도' 변동계수 평균 0.0005 → 밀도가 사실상 인구 ÷ 고정 면적
--        한국은 평균 0.031, 최대 0.199(대구, 2023년 군위군 편입으로 면적 변경). 밀도와 인구의 기준 자료도 다름

-- 11-3. 국가 고유 변수끼리는 동시에 값이 있는 행이 없다 (서로 배타적)
SELECT SUM(female_emp_rate IS NOT NULL AND job_ratio IS NOT NULL)                AS kr_and_jp_both,
       SUM(private_edu IS NOT NULL AND waitlist_per10k_child IS NOT NULL)         AS edu_and_waitlist_both
FROM region_year;
-- [결과] 0, 0 → 국가 고유 변수는 서로 배타적

-- 11-4. 공통 설명변수 7개 쌍별 상관계수 (국가별, 절댓값 큰 순 상위 12개)
WITH long_v AS (
    SELECT region_id, year, 'marriage_rate' AS var, marriage_rate AS val FROM region_year
    UNION ALL SELECT region_id, year, 'fm_age_f',       fm_age_f       FROM region_year
    UNION ALL SELECT region_id, year, 'aged_share',     aged_share     FROM region_year
    UNION ALL SELECT region_id, year, 'log_density',    LN(density)    FROM region_year
    UNION ALL SELECT region_id, year, 'net_mig_rate',   net_mig_rate   FROM region_year
    UNION ALL SELECT region_id, year, 'income_rel',     income_rel     FROM region_year
    UNION ALL SELECT region_id, year, 'daycare_per10k', daycare_per10k FROM region_year
)
SELECT LEFT(a.region_id, 2) AS country,
       a.var                AS var_a,
       b.var                AS var_b,
       COUNT(*)             AS pair_rows,
       ROUND((AVG(a.val * b.val) - AVG(a.val) * AVG(b.val))
             / (STDDEV_POP(a.val) * STDDEV_POP(b.val)), 3) AS corr
FROM long_v AS a
INNER JOIN long_v AS b
        ON b.region_id = a.region_id
       AND b.year = a.year
       AND a.var < b.var
WHERE a.val IS NOT NULL
  AND b.val IS NOT NULL
GROUP BY LEFT(a.region_id, 2), a.var, b.var
ORDER BY ABS(corr) DESC
LIMIT 12;
-- [결과] 상위 쌍: 일본 aged_share ↔ marriage_rate -0.921, 한국 -0.776
--        일본 log_density ↔ net_mig_rate 0.735, 한국 fm_age_f ↔ marriage_rate -0.621, 한국 aged_share ↔ fm_age_f 0.620
--        일본 income_rel ↔ net_mig_rate 0.614, 일본 aged_share ↔ fm_age_f 0.612

-- [정리]
-- - 중복·파생 정보 후보: births·population(조출생률 → 목표 누수), density와 population(일본은 사실상 같은 정보)
-- - 같이 움직이는 설명변수: 고령인구 비율 ↔ 조혼인율(일본 -0.92, 한국 -0.78), 일본 인구밀도 ↔ 순이동률(0.74)
-- - 모델에 함께 넣을 때: 선형회귀는 계수 부호가 뒤집히거나 불안정해질 수 있어 표준화 계수 해석에 주의
--   트리 모델은 중요도가 두 변수에 나눠 잡힐 수 있음 → Python에서 VIF로 다시 확인
