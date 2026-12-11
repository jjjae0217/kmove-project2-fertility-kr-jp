"""
01_preprocess.py
원본(raw) 통계표를 읽어서 분석용 패널 데이터로 정리한다.

입력: raw/*.csv  (KOSIS 통계표 다운로드, e-Stat 통계 대시보드 API, World Bank API)
출력: data/
  - panel_kr.csv       한국 17개 시도 x 연도 (한국 전용 변수 포함)
  - panel_jp.csv       일본 47개 도도부현 x 연도 (일본 전용 변수 포함)
  - panel_common.csv   한·일 공통 변수만 모은 통합 패널 (머신러닝 메인 데이터)
  - national_tfr.csv   국가 단위 합계출산율 시계열 (1960~2025)
  - region_master.csv  지역 마스터 (코드/한글명/영문명/권역)
"""
import csv, io, os, re
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "raw")
OUT = os.path.join(BASE, "data")
os.makedirs(OUT, exist_ok=True)

# ------------------------------------------------------------------
# 0. 지역 마스터
# ------------------------------------------------------------------
KR_REGIONS = [
    # code, 표준 한글명, 영문명, 권역(수도권/비수도권), KOSIS 이름에 포함된 키워드
    ("11", "서울", "Seoul", "수도권", ["서울"]),
    ("21", "부산", "Busan", "비수도권", ["부산"]),
    ("22", "대구", "Daegu", "비수도권", ["대구"]),
    ("23", "인천", "Incheon", "수도권", ["인천"]),
    ("24", "광주", "Gwangju", "비수도권", ["광주광역시", "광주"]),
    ("25", "대전", "Daejeon", "비수도권", ["대전"]),
    ("26", "울산", "Ulsan", "비수도권", ["울산"]),
    ("29", "세종", "Sejong", "비수도권", ["세종"]),
    ("31", "경기", "Gyeonggi", "수도권", ["경기"]),
    ("32", "강원", "Gangwon", "비수도권", ["강원"]),
    ("33", "충북", "Chungbuk", "비수도권", ["충청북", "충북"]),
    ("34", "충남", "Chungnam", "비수도권", ["충청남", "충남"]),
    ("35", "전북", "Jeonbuk", "비수도권", ["전라북", "전북"]),
    ("36", "전남", "Jeonnam", "비수도권", ["전라남", "전남"]),
    ("37", "경북", "Gyeongbuk", "비수도권", ["경상북", "경북"]),
    ("38", "경남", "Gyeongnam", "비수도권", ["경상남", "경남"]),
    ("39", "제주", "Jeju", "비수도권", ["제주"]),
]
JP_PREFS = [
    ("01", "北海道", "홋카이도", "Hokkaido", "北海道"), ("02", "青森県", "아오모리", "Aomori", "東北"),
    ("03", "岩手県", "이와테", "Iwate", "東北"), ("04", "宮城県", "미야기", "Miyagi", "東北"),
    ("05", "秋田県", "아키타", "Akita", "東北"), ("06", "山形県", "야마가타", "Yamagata", "東北"),
    ("07", "福島県", "후쿠시마", "Fukushima", "東北"), ("08", "茨城県", "이바라키", "Ibaraki", "関東"),
    ("09", "栃木県", "도치기", "Tochigi", "関東"), ("10", "群馬県", "군마", "Gunma", "関東"),
    ("11", "埼玉県", "사이타마", "Saitama", "関東"), ("12", "千葉県", "지바", "Chiba", "関東"),
    ("13", "東京都", "도쿄", "Tokyo", "関東"), ("14", "神奈川県", "가나가와", "Kanagawa", "関東"),
    ("15", "新潟県", "니가타", "Niigata", "中部"), ("16", "富山県", "도야마", "Toyama", "中部"),
    ("17", "石川県", "이시카와", "Ishikawa", "中部"), ("18", "福井県", "후쿠이", "Fukui", "中部"),
    ("19", "山梨県", "야마나시", "Yamanashi", "中部"), ("20", "長野県", "나가노", "Nagano", "中部"),
    ("21", "岐阜県", "기후", "Gifu", "中部"), ("22", "静岡県", "시즈오카", "Shizuoka", "中部"),
    ("23", "愛知県", "아이치", "Aichi", "中部"), ("24", "三重県", "미에", "Mie", "近畿"),
    ("25", "滋賀県", "시가", "Shiga", "近畿"), ("26", "京都府", "교토", "Kyoto", "近畿"),
    ("27", "大阪府", "오사카", "Osaka", "近畿"), ("28", "兵庫県", "효고", "Hyogo", "近畿"),
    ("29", "奈良県", "나라", "Nara", "近畿"), ("30", "和歌山県", "와카야마", "Wakayama", "近畿"),
    ("31", "鳥取県", "돗토리", "Tottori", "中国"), ("32", "島根県", "시마네", "Shimane", "中国"),
    ("33", "岡山県", "오카야마", "Okayama", "中国"), ("34", "広島県", "히로시마", "Hiroshima", "中国"),
    ("35", "山口県", "야마구치", "Yamaguchi", "中国"), ("36", "徳島県", "도쿠시마", "Tokushima", "四国"),
    ("37", "香川県", "가가와", "Kagawa", "四国"), ("38", "愛媛県", "에히메", "Ehime", "四国"),
    ("39", "高知県", "고치", "Kochi", "四国"), ("40", "福岡県", "후쿠오카", "Fukuoka", "九州・沖縄"),
    ("41", "佐賀県", "사가", "Saga", "九州・沖縄"), ("42", "長崎県", "나가사키", "Nagasaki", "九州・沖縄"),
    ("43", "熊本県", "구마모토", "Kumamoto", "九州・沖縄"), ("44", "大分県", "오이타", "Oita", "九州・沖縄"),
    ("45", "宮崎県", "미야자키", "Miyazaki", "九州・沖縄"), ("46", "鹿児島県", "가고시마", "Kagoshima", "九州・沖縄"),
    ("47", "沖縄県", "오키나와", "Okinawa", "九州・沖縄"),
]
JP_METRO = {"11", "12", "13", "14", "23", "26", "27", "28"}  # 3대 도시권(수도권·중부권·간사이권 핵심)


def kr_code(name: str):
    """KOSIS 지역명(예: '강원특별자치도', '전라북도', '서울')을 시도 코드로 바꾼다."""
    name = name.strip().strip('"')
    if name in ("전국", "계", "국외") or "통합" in name:
        return None
    for code, ko, en, cap, kws in KR_REGIONS:
        for kw in kws:
            if name.startswith(kw) or kw in name:
                # '광주'는 '경기 광주' 같은 오탐이 없도록 시도 단위 표에서만 사용
                return code
    return None


def read_kosis_wide(path, n_dims=1):
    """
    KOSIS 'csv 다운로드' 형식을 long 형식으로 변환한다.
    헤더 1행 = 시점, 헤더 2행 = 항목명(항목이 1개면 없음).
    n_dims = 왼쪽 분류 컬럼 개수 (시도 / 성별 / 연령 등)
    """
    with open(path, encoding="utf-8") as f:
        rows = list(csv.reader(f))
    h1 = rows[0]
    second_is_header = rows[1][0] == rows[0][0]
    h2 = rows[1] if second_is_header else [""] * len(h1)
    body = rows[2:] if second_is_header else rows[1:]
    recs = []
    for r in body:
        dims = r[:n_dims]
        for j in range(n_dims, len(r)):
            v = r[j].strip()
            if v in ("", "-", "…", "x", "X"):
                continue
            try:
                val = float(v)
            except ValueError:
                continue
            year = int(re.match(r"(\d{4})", h1[j].strip()).group(1))
            recs.append(dims + [h2[j].strip(), year, val])
    cols = [f"d{i}" for i in range(n_dims)] + ["item", "year", "value"]
    return pd.DataFrame(recs, columns=cols)


# ------------------------------------------------------------------
# 1. 한국 패널
# ------------------------------------------------------------------
def build_kr():
    frames = {}

    # 합계출산율 + 연령별 출산율
    t = read_kosis_wide(os.path.join(RAW, "KR_TFR.csv"))
    t["code"] = t.d0.map(kr_code)
    item_map = {"합계출산율": "tfr", "모의 연령별출산율:15-19세": "asfr_15_19", "20-24세": "asfr_20_24",
                "25-29세": "asfr_25_29", "30-34세": "asfr_30_34", "35-39세": "asfr_35_39",
                "40-44세": "asfr_40_44", "45-49세": "asfr_45_49"}
    t["var"] = t.item.map(item_map)
    frames["tfr"] = t.dropna(subset=["code", "var"])

    # 인구동태 (출생·혼인·이혼)
    t = read_kosis_wide(os.path.join(RAW, "KR_VITAL.csv"))
    t["code"] = t.d0.map(kr_code)
    item_map = {"출생건수 (명)": "births", "조출생률 (천명당)": "crude_birth_rate", "혼인건수 (건)": "marriages",
                "조혼인율 (천명당)": "marriage_rate", "조이혼율 (천명당)": "divorce_rate"}
    t["var"] = t.item.map(item_map)
    frames["vital"] = t.dropna(subset=["code", "var"])

    # 평균초혼연령
    t = read_kosis_wide(os.path.join(RAW, "KR_FIRSTMARRIAGE_AGE.csv"))
    t["code"] = t.d0.map(kr_code)
    t["var"] = t.item.map({"아내": "fm_age_f", "남편": "fm_age_m"})
    frames["fm"] = t.dropna(subset=["code", "var"])

    # 모의 평균 출산연령 (EDA용)
    t = read_kosis_wide(os.path.join(RAW, "KR_MOTHER_AGE.csv"))
    t["code"] = t.d0.map(kr_code)
    t["var"] = t.item.map({"모의 평균 출산 연령": "mother_age", "첫째 아": "mother_age_first"})
    frames["mage"] = t.dropna(subset=["code", "var"])

    # 1인당 소득 (지역순소득을 일본 '1인당 현민소득'과 대응시킴)
    t = read_kosis_wide(os.path.join(RAW, "KR_GRDP_PC.csv"))
    t["code"] = t.d0.map(kr_code)
    t["var"] = t.item.map({"1인당 지역순소득": "income_pc", "1인당 지역내총생산": "grdp_pc"})
    nat = t[(t.d0.str.strip('"') == "전국") & (t["var"] == "income_pc")][["year", "value"]].rename(columns={"value": "nat"})
    k = t.dropna(subset=["code", "var"])
    frames["inc"] = k
    rel = k[k["var"] == "income_pc"].merge(nat, on="year")
    rel["value"] = rel["value"] / rel["nat"]
    rel["var"] = "income_rel"
    frames["inc_rel"] = rel

    # 경제활동 (여성 고용률, 실업률)
    t = read_kosis_wide(os.path.join(RAW, "KR_LABOR.csv"), n_dims=2)
    t["code"] = t.d0.map(kr_code)
    t = t.dropna(subset=["code"])
    t["var"] = None
    t.loc[(t.d1 == "여자") & (t.item == "고용률 (%)"), "var"] = "female_emp_rate"
    t.loc[(t.d1 == "여자") & (t.item == "15~64세 고용률 (%)"), "var"] = "female_emp_rate_15_64"
    t.loc[(t.d1 == "계") & (t.item == "실업률 (%)"), "var"] = "unemp_rate"
    frames["labor"] = t.dropna(subset=["var"])

    # 사교육비 (학생 1인당 월평균, 만원)
    t = read_kosis_wide(os.path.join(RAW, "KR_PRIVATE_EDU.csv"))
    t["code"] = t.d0.map(kr_code)
    t = t[t.item.str.startswith("평")]
    t["var"] = "private_edu"
    frames["edu"] = t.dropna(subset=["code"])

    # 어린이집 수
    t = read_kosis_wide(os.path.join(RAW, "KR_DAYCARE.csv"))
    t["code"] = t.d0.map(kr_code)
    t["var"] = "daycare_n"
    frames["day"] = t.dropna(subset=["code"])

    # 인구밀도 (인구총조사 기준: 2000/2005/2010, 2015~ 매년) -> 중간 연도 선형보간
    t = read_kosis_wide(os.path.join(RAW, "KR_DENSITY.csv"))
    t["code"] = t.d0.map(kr_code)
    t = t.dropna(subset=["code"])
    dens = []
    for code, g in t.groupby("code"):
        s = g.set_index("year")["value"].reindex(range(2000, 2026))
        s = np.exp(np.log(s).interpolate(limit_area="inside"))  # 로그 선형보간
        dens += [{"code": code, "year": y, "var": "density", "value": v} for y, v in s.dropna().items()]
    frames["dens"] = pd.DataFrame(dens)

    # 주민등록 연앙인구 (총인구, 0-4세, 25-39세 여성, 65세 이상)
    pa = pd.read_csv(os.path.join(RAW, "KR_POP_A.csv"), dtype=str)
    pa.columns = ["year", "region", "sex"] + list(pa.columns[3:])
    pa = pa.melt(id_vars=["year", "region", "sex"], var_name="age", value_name="value")
    pb = read_kosis_wide(os.path.join(RAW, "KR_POP_B.csv"), n_dims=3)
    pb = pb.rename(columns={"d0": "region", "d1": "sex", "d2": "age"})[["year", "region", "sex", "age", "value"]]
    pop = pd.concat([pa, pb.astype({"year": str})])
    pop["year"] = pop.year.str.strip('"').astype(int)
    pop["value"] = pd.to_numeric(pop.value, errors="coerce")
    pop["code"] = pop.region.map(kr_code)
    pop = pop.dropna(subset=["code"])
    pop["age"] = pop.age.str.replace('"', "").str.strip()
    piv = pop.pivot_table(index=["code", "year"], columns=["sex", "age"], values="value", aggfunc="first")
    tot = piv[("계", "계")]
    p = pd.DataFrame({
        "population": tot,
        "pop_0_4": piv[("계", "0 - 4세")],
        "aged_share": (piv[("계", "65 - 69세")] + piv[("계", "70 - 74세")] + piv[("계", "75 - 79세")] + piv[("계", "80세 이상")]) / tot * 100,
        "f25_39_share": (piv[("여자", "25 - 29세")] + piv[("여자", "30 - 34세")] + piv[("여자", "35 - 39세")]) / tot * 100,
    }).reset_index()
    frames["pop"] = p.melt(id_vars=["code", "year"], var_name="var", value_name="value")

    # 순이동률 (전체)
    t = read_kosis_wide(os.path.join(RAW, "KR_MIGR.csv"), n_dims=3)
    t["code"] = t.d0.map(kr_code)
    t = t[(t.d1 == "계") & (t.d2 == "계")].dropna(subset=["code"])
    t["var"] = "net_mig_rate"
    frames["mig"] = t

    # 주택 매매가격지수 (12월 기준) -> 전년 대비 상승률
    t = read_kosis_wide(os.path.join(RAW, "KR_HOUSE.csv"), n_dims=2)
    t["code"] = t.d1.map(lambda s: kr_code(s) if s.strip('"') not in ("수도권", "지방", "6대광역시", "5대광역시", "9개도", "8개도") else None)
    t = t.dropna(subset=["code"]).sort_values(["code", "year"])
    t["value"] = t.groupby("code")["value"].pct_change() * 100
    t["var"] = "house_price_growth"
    frames["house"] = t.dropna(subset=["value"])

    long = pd.concat([f[["code", "year", "var", "value"]] for f in frames.values()], ignore_index=True)
    long = long.drop_duplicates(subset=["code", "year", "var"])
    kr = long.pivot_table(index=["code", "year"], columns="var", values="value").reset_index()
    kr = kr[(kr.year >= 2000) & (kr.year <= 2025)]
    kr["daycare_per10k"] = kr.daycare_n / kr.population * 10000
    kr["log_density"] = np.log(kr.density)
    meta = pd.DataFrame([(c, ko, en, cap) for c, ko, en, cap, _ in KR_REGIONS], columns=["code", "name_ko", "name_en", "area_group"])
    kr = meta.merge(kr, on="code")
    kr.insert(0, "country", "KR")
    kr.insert(1, "region_id", "KR-" + kr.code)
    return kr


# ------------------------------------------------------------------
# 2. 일본 패널
# ------------------------------------------------------------------
def build_jp():
    d = pd.read_csv(os.path.join(RAW, "JP_WIDE.csv"), dtype={"pref": str})
    d = d.rename(columns={"pref": "code"})
    jp = pd.DataFrame({"code": d.code, "year": d.year})
    jp["tfr"] = d.J_TFR
    jp["births"] = d.J_BIRTHS
    jp["crude_birth_rate"] = d.J_BIRTHRATE
    jp["population"] = d.J_POP
    jp["marriages"] = d.J_MARRIAGES
    # 혼인율(인구 천명당) = 혼인건수 / 총인구 x 1000  (대시보드 공식 婚姻率은 2014년~만 제공되어 직접 계산)
    jp["marriage_rate"] = d.J_MARRIAGES / d.J_POP * 1000
    jp["marriage_rate_official"] = d.J_MARRATE
    jp["fm_age_f"] = d.J_FMAGE_W
    jp["fm_age_m"] = d.J_FMAGE_H
    jp["aged_share"] = d.J_POP65 / d.J_POP * 100
    jp["child_share"] = d.J_POP0_14 / d.J_POP * 100
    jp["density"] = d.J_DENSITY
    jp["log_density"] = np.log(d.J_DENSITY)
    # 転入超過率(일본인 이동자, %): 한국 순이동률(%)과 같은 개념
    jp["net_mig_rate"] = d.J_NETMIG
    # 1인당 현민소득: 기준년(2005/2011/2015)이 바뀌어 수준이 끊기므로 '전국 평균 대비 비율'로 바꾼 뒤 이어붙임
    rel = {}
    for col in ["J_INC05", "J_INC11", "J_INC15"]:
        tmp = d[["code", "year", col, "J_POP"]].dropna()
        nat = tmp.groupby("year").apply(lambda g: np.average(g[col], weights=g.J_POP), include_groups=False)
        rel[col] = tmp.set_index(["code", "year"])[col] / tmp.year.map(nat).values
    r = rel["J_INC15"].combine_first(rel["J_INC11"]).combine_first(rel["J_INC05"])
    jp = jp.set_index(["code", "year"])
    jp["income_rel"] = r
    jp["income_pc"] = d.set_index(["code", "year"]).J_INC15.combine_first(d.set_index(["code", "year"]).J_INC11).combine_first(d.set_index(["code", "year"]).J_INC05)
    jp = jp.reset_index()
    # 보육소 수 (만 명당), 대기아동 (0~14세 1만 명당)
    jp["daycare_n"] = d.J_DAYCARE
    jp["daycare_per10k"] = d.J_DAYCARE / d.J_POP * 10000
    jp["waitlist_per10k_child"] = d.J_WAITLIST / d.J_POP0_14 * 10000
    # 유효구인배율: 회계연도 계열(~2022) 우선, 이후는 역년 계열로 연결
    jp["job_ratio"] = d.J_JOBRATIO.combine_first(d.J_JOBRATIO2)
    meta = pd.DataFrame(JP_PREFS, columns=["code", "name_jp", "name_ko", "name_en", "area_group"])
    jp = meta.merge(jp, on="code")
    jp.insert(0, "country", "JP")
    jp.insert(1, "region_id", "JP-" + jp.code)
    jp["metro"] = jp.code.isin(JP_METRO).map({True: "3대 도시권", False: "지방"})
    return jp


def fill_income_rel(df):
    """일본 현민소득은 2021년까지만 공표 -> 지역의 상대 소득 위치는 천천히 변하므로 최근값으로 채우고 표시한다."""
    df = df.sort_values(["region_id", "year"]).copy()
    df["income_rel_filled"] = df.income_rel.isna()
    df["income_rel"] = df.groupby("region_id").income_rel.ffill()
    df.loc[df.income_rel.isna(), "income_rel_filled"] = False
    return df


def main():
    kr = build_kr()
    jp = build_jp()

    kr = fill_income_rel(kr)
    jp = fill_income_rel(jp)

    kr.to_csv(os.path.join(OUT, "panel_kr.csv"), index=False, encoding="utf-8-sig")
    jp.to_csv(os.path.join(OUT, "panel_jp.csv"), index=False, encoding="utf-8-sig")

    common_cols = ["country", "region_id", "code", "name_ko", "name_en", "year", "tfr",
                   "marriage_rate", "fm_age_f", "aged_share", "log_density", "net_mig_rate",
                   "income_rel", "daycare_per10k", "population", "births"]
    common = pd.concat([kr[common_cols], jp[common_cols]], ignore_index=True)
    common["is_japan"] = (common.country == "JP").astype(int)
    common.to_csv(os.path.join(OUT, "panel_common.csv"), index=False, encoding="utf-8-sig")

    # 지역 마스터
    rm = pd.concat([
        kr[["country", "region_id", "code", "name_ko", "name_en", "area_group"]].drop_duplicates().assign(name_local=lambda x: x.name_ko),
        jp[["country", "region_id", "code", "name_ko", "name_en", "area_group", "name_jp"]].drop_duplicates().rename(columns={"name_jp": "name_local"}),
    ], ignore_index=True)
    rm["country_name"] = rm.country.map({"KR": "한국", "JP": "일본"})
    rm.to_csv(os.path.join(OUT, "region_master.csv"), index=False, encoding="utf-8-sig")

    # 국가 단위 합계출산율: World Bank(1960~2024) + 각국 통계기관 최신값(2025)
    wb = pd.read_csv(os.path.join(RAW, "WB_NATIONAL.csv"))
    nat = wb[(wb.indicator == "tfr") & wb.iso3.isin(["KOR", "JPN"])][["iso3", "year", "value"]]
    nat = nat.rename(columns={"value": "tfr"}).assign(source="World Bank WDI")
    jn = pd.read_csv(os.path.join(RAW, "JP_NATIONAL.csv"))
    jn = jn[jn.name == "JP_TFR_NAT"].rename(columns={"value": "tfr"})
    kn = read_kosis_wide(os.path.join(RAW, "KR_TFR.csv"))
    kn = kn[(kn.d0 == "전국") & (kn.item == "합계출산율")][["year", "value"]].rename(columns={"value": "tfr"})
    # 국가통계(한국 2000~, 일본 1978~)를 우선 쓰고, 그 이전은 World Bank로 채움
    k_off = kn.assign(iso3="KOR", source="KOSIS 인구동향조사")
    j_off = jn[["year", "tfr"]].assign(iso3="JPN", source="厚生労働省 人口動態統計 (e-Stat)")
    off = pd.concat([k_off, j_off])
    nat = pd.concat([off, nat[~nat.set_index(["iso3", "year"]).index.isin(off.set_index(["iso3", "year"]).index)]])
    nat["country"] = nat.iso3.map({"KOR": "KR", "JPN": "JP"})
    nat = nat.sort_values(["country", "year"])[["country", "iso3", "year", "tfr", "source"]]
    nat.to_csv(os.path.join(OUT, "national_tfr.csv"), index=False, encoding="utf-8-sig")

    # 요약
    print("KR panel", kr.shape, kr.year.min(), kr.year.max())
    print("JP panel", jp.shape, jp.year.min(), jp.year.max())
    print("common", common.shape)
    print(common.groupby("country")[common_cols[6:14]].apply(lambda g: g.notna().mean().round(2)))
    print(nat.groupby("country").agg(y0=("year", "min"), y1=("year", "max"), last=("tfr", "last")))


if __name__ == "__main__":
    main()
