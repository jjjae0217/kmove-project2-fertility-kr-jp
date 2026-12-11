"""
02_model.py
EDA -> 머신러닝(요인 분석) -> SHAP 해석 -> 예측(지역 2026, 국가 2026~2030)

입력: data/panel_common.csv, data/panel_kr.csv, data/panel_jp.csv, data/national_tfr.csv
출력:
  figures/*.png              보고서용 차트
  powerbi/*.csv              Power BI 대시보드용 테이블
  results/*.csv, *.json      모델 성능, 중요도, 예측 결과
  models/*.joblib            학습된 모델
"""
import json, os, warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import joblib, shap
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from xgboost import XGBRegressor
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.arima.model import ARIMA

warnings.filterwarnings("ignore")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(BASE, *p)
for sub in ["figures", "powerbi", "results", "models"]:
    os.makedirs(D(sub), exist_ok=True)
SEED = 42

# ---------------- 차트 스타일 ----------------
plt.rcParams.update({
    "font.family": "Noto Sans CJK KR", "axes.unicode_minus": False, "figure.dpi": 110, "savefig.dpi": 200,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c3c2b7", "axes.linewidth": 0.8,
    "axes.grid": True, "grid.color": "#e1e0d9", "grid.linewidth": 0.6, "axes.axisbelow": True,
    "xtick.color": "#52514e", "ytick.color": "#52514e", "axes.labelcolor": "#52514e", "text.color": "#0b0b0b",
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left", "font.size": 9.5,
    "legend.frameon": False, "figure.facecolor": "#ffffff", "axes.facecolor": "#ffffff",
})
C_KR, C_JP = "#2a78d6", "#eb6834"   # 범주형 1, 2번 슬롯 (검증된 팔레트)
C_MUTED, C_INK2 = "#898781", "#52514e"
COLORS = {"KR": C_KR, "JP": C_JP}
NAMES = {"KR": "한국", "JP": "일본"}


def save(fig, name):
    fig.savefig(D("figures", name), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def metrics(y, p):
    return {"RMSE": float(np.sqrt(mean_squared_error(y, p))), "MAE": float(mean_absolute_error(y, p)), "R2": float(r2_score(y, p))}


FEAT_KO = {
    "marriage_rate": "조혼인율(천명당)", "fm_age_f": "여성 평균초혼연령", "aged_share": "65세 이상 비율(%)",
    "log_density": "인구밀도(log)", "net_mig_rate": "순이동률(%)", "income_rel": "1인당 소득(전국=1)",
    "daycare_per10k": "보육시설(인구 1만명당)", "is_japan": "국가(일본=1)",
    "female_emp_rate": "여성 고용률(%)", "private_edu": "학생 1인당 사교육비(만원)",
    "house_price_growth": "주택가격 상승률(%)", "unemp_rate": "실업률(%)",
    "job_ratio": "유효구인배율", "waitlist_per10k_child": "보육 대기아동(아동 1만명당)",
    "tfr": "합계출산율(t)", "tfr_lag1": "합계출산율(t-1)", "d_tfr": "출산율 변화(t-1→t)",
    "d_marriage": "혼인율 변화(t-1→t)",
}
COMMON = ["marriage_rate", "fm_age_f", "aged_share", "log_density", "net_mig_rate", "income_rel", "daycare_per10k"]

common = pd.read_csv(D("data", "panel_common.csv"), dtype={"code": str})
kr = pd.read_csv(D("data", "panel_kr.csv"), dtype={"code": str})
jp = pd.read_csv(D("data", "panel_jp.csv"), dtype={"code": str})
nat = pd.read_csv(D("data", "national_tfr.csv"))
results = {}

# =================================================================
# 1. EDA
# =================================================================
# 1-1 국가 합계출산율 추이
fig, ax = plt.subplots(figsize=(8.2, 3.9))
for c in ["KR", "JP"]:
    s = nat[nat.country == c]
    ax.plot(s.year, s.tfr, color=COLORS[c], lw=2, label=NAMES[c])
    last = s.iloc[-1]
    ax.annotate(f"{NAMES[c]} {last.tfr:.2f}", (last.year, last.tfr), xytext=(6, 0), textcoords="offset points",
                va="center", color=C_INK2, fontsize=9)
ax.axhline(2.1, color=C_MUTED, lw=1, ls=(0, (4, 3)))
ax.text(1986, 2.17, "인구대체수준 2.1", color=C_MUTED, fontsize=8.5)
ax.set_xlim(1960, 2031); ax.set_ylim(0, 6.3)
ax.set_title("한국·일본 합계출산율 추이 (1960~2025)")
ax.set_ylabel("합계출산율(명)")
ax.legend(loc="upper right", ncol=2)
k = nat[nat.country == "KR"].set_index("year").tfr
j = nat[nat.country == "JP"].set_index("year").tfr
cross = int(k[k < j].index.min())
ax.annotate(f"{cross}년 한국이 일본보다 낮아짐", (cross, k[cross]), xytext=(cross - 22, 0.55),
            arrowprops=dict(arrowstyle="-", color=C_MUTED, lw=0.8), color=C_INK2, fontsize=8.5)
save(fig, "fig01_national_tfr.png")
results["kr_below_jp_since"] = cross

# 1-2 최신 연도 지역별 합계출산율
yr = 2025
fig, axes = plt.subplots(1, 2, figsize=(10, 7.2), gridspec_kw={"width_ratios": [1, 1.25]})
for ax, c, df in [(axes[0], "KR", kr), (axes[1], "JP", jp)]:
    s = df[df.year == yr].sort_values("tfr")
    ax.barh(s.name_ko, s.tfr, color=COLORS[c], height=0.72)
    natv = nat[(nat.country == c) & (nat.year == yr)].tfr.iloc[0]
    ax.axvline(natv, color=C_INK2, lw=1, ls=(0, (3, 2)))
    ax.text(natv, len(s) - 0.2, f" 전국 {natv:.2f}", color=C_INK2, fontsize=8.5, va="bottom")
    for i, (n, v) in enumerate(zip(s.name_ko, s.tfr)):
        if i < 3 or i >= len(s) - 3:
            ax.text(v + 0.012, i, f"{v:.2f}", va="center", fontsize=7.8, color=C_INK2,
                    bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none"))
    ax.set_xlim(0, 1.75); ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=7.6 if c == "JP" else 8.5)
    ax.set_title(f"{NAMES[c]} {'17개 시도' if c == 'KR' else '47개 도도부현'} ({yr})")
fig.suptitle("지역별 합계출산율: 한국 최고(전남)도 일본 전국 평균보다 낮다", x=0.01, ha="left", fontsize=12.5, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.97))
save(fig, "fig02_regional_tfr_2025.png")
results["regional_2025"] = {
    "KR_max": kr[kr.year == yr].nlargest(1, "tfr")[["name_ko", "tfr"]].values.tolist()[0],
    "KR_min": kr[kr.year == yr].nsmallest(1, "tfr")[["name_ko", "tfr"]].values.tolist()[0],
    "JP_max": jp[jp.year == yr].nlargest(1, "tfr")[["name_ko", "tfr"]].values.tolist()[0],
    "JP_min": jp[jp.year == yr].nsmallest(1, "tfr")[["name_ko", "tfr"]].values.tolist()[0],
}

# 1-3 한국 연령별 출산율 변화 (출산 연령 상승)
ages = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"]
cols = ["asfr_" + a.replace("-", "_") for a in ages]
fig, ax = plt.subplots(figsize=(7.4, 3.6))
seq = {2005: "#9ec5f4", 2015: "#3987e5", 2025: "#104281"}
kn = kr.groupby("year")[cols].apply(lambda g: g.mean())  # 시도 단순평균은 쓰지 않음 -> 전국값 사용
kraw = pd.read_csv(D("raw", "KR_TFR.csv"), header=None)
# 전국 연령별 출산율: 원자료에서 직접 추출
hdr_y, hdr_i = kraw.iloc[0], kraw.iloc[1]
row = kraw[kraw[0] == "전국"].iloc[0]
asfr_nat = {}
for y in seq:
    vals = []
    for a in ["모의 연령별출산율:15-19세"] + [f"{a}세" for a in ages[1:]]:
        idx = [i for i in range(1, len(hdr_y)) if str(hdr_y[i]).startswith(str(y)) and hdr_i[i] == a][0]
        vals.append(float(row[idx]))
    asfr_nat[y] = vals
    ax.plot(ages, vals, color=seq[y], lw=2, marker="o", ms=4.5, label=str(y))
ax.set_title("한국 연령별 출산율 (여성 1천명당 출생아 수)")
ax.set_ylabel("출생아 수 / 여성 1천명")
ax.legend(title=None, ncol=3, loc="upper right")
ax.annotate("25~29세 출산율 급감", (2, asfr_nat[2025][2]), xytext=(2.25, 95), color=C_INK2, fontsize=8.5,
            arrowprops=dict(arrowstyle="-", color=C_MUTED, lw=0.8))
save(fig, "fig03_asfr_korea.png")
results["asfr_nat"] = asfr_nat

# 1-4 출산율과 변수의 상관계수 (국가별)
win = common[(common.year >= 2005) & (common.year <= 2023)].dropna(subset=["tfr"] + COMMON)
corr = pd.DataFrame({c: win[win.country == c][COMMON + ["tfr"]].corr()["tfr"].drop("tfr") for c in ["KR", "JP"]})
corr = corr.loc[corr.abs().max(axis=1).sort_values().index]
fig, ax = plt.subplots(figsize=(7.4, 3.8))
y = np.arange(len(corr))
ax.barh(y + 0.19, corr.KR, height=0.36, color=C_KR, label="한국")
ax.barh(y - 0.19, corr.JP, height=0.36, color=C_JP, label="일본")
for i, (a, b) in enumerate(zip(corr.KR, corr.JP)):
    ax.text(a + (0.02 if a >= 0 else -0.02), i + 0.19, f"{a:.2f}", va="center", ha="left" if a >= 0 else "right", fontsize=7.8, color=C_INK2)
    ax.text(b + (0.02 if b >= 0 else -0.02), i - 0.19, f"{b:.2f}", va="center", ha="left" if b >= 0 else "right", fontsize=7.8, color=C_INK2)
ax.set_yticks(y, [FEAT_KO[f] for f in corr.index]); ax.axvline(0, color="#c3c2b7", lw=0.8)
ax.set_xlim(-1.05, 1.05); ax.grid(axis="y", visible=False)
ax.set_title("합계출산율과의 상관계수 (지역×연도, 2005~2023)")
ax.legend(loc="lower right", ncol=2)
save(fig, "fig04_correlation.png")
corr.to_csv(D("results", "correlation_by_country.csv"), encoding="utf-8-sig")

# 1-5 산점도: 혼인율 / 초혼연령 vs 출산율
fig, axes = plt.subplots(1, 2, figsize=(10, 3.9))
for ax, f in zip(axes, ["marriage_rate", "fm_age_f"]):
    for c in ["JP", "KR"]:
        s = win[win.country == c]
        ax.scatter(s[f], s.tfr, s=11, color=COLORS[c], alpha=0.55, edgecolor="white", linewidth=0.3, label=NAMES[c])
    ax.set_xlabel(FEAT_KO[f]); ax.set_ylabel("합계출산율")
axes[0].set_title("혼인율이 높을수록 출산율도 높다"); axes[1].set_title("초혼이 늦을수록 출산율은 낮다")
axes[0].legend(loc="upper left", markerscale=1.8)
save(fig, "fig05_scatter.png")

# =================================================================
# 2. 머신러닝 요인 분석 (모델 A: 같은 해 변수로 출산율 설명)
# =================================================================
A = win.copy()
FA = COMMON + ["is_japan"]
models = {
    "선형회귀": lambda: make_pipeline(StandardScaler(), LinearRegression()),
    "랜덤포레스트": lambda: RandomForestRegressor(n_estimators=500, min_samples_leaf=3, random_state=SEED, n_jobs=-1),
    "XGBoost": lambda: XGBRegressor(n_estimators=700, learning_rate=0.03, max_depth=4, subsample=0.8,
                                    colsample_bytree=0.8, min_child_weight=3, random_state=SEED),
}
rows, pred_rows = [], []
# (a) 시간 분할: 2005~2018 학습 / 2019~2023 테스트
tr, te = A[A.year <= 2018], A[A.year >= 2019]
for name, mk in models.items():
    m = mk().fit(tr[FA], tr.tfr)
    p = m.predict(te[FA])
    for c in ["ALL", "KR", "JP"]:
        mask = np.ones(len(te), bool) if c == "ALL" else (te.country == c).values
        rows.append({"검증방식": "시간분할(2019~2023 테스트)", "모델": name, "국가": c, **metrics(te.tfr[mask], p[mask])})
    pred_rows.append(te.assign(model=name, pred=p)[["country", "region_id", "year", "tfr", "model", "pred"]])
# (b) 지역 그룹 5-fold: 학습에 없던 지역을 맞히는지
gkf = GroupKFold(n_splits=5)
for name, mk in models.items():
    oof = np.zeros(len(A))
    for tri, tei in gkf.split(A, groups=A.region_id):
        m = mk().fit(A.iloc[tri][FA], A.iloc[tri].tfr)
        oof[tei] = m.predict(A.iloc[tei][FA])
    for c in ["ALL", "KR", "JP"]:
        mask = np.ones(len(A), bool) if c == "ALL" else (A.country == c).values
        rows.append({"검증방식": "지역 그룹 5-Fold", "모델": name, "국가": c, **metrics(A.tfr[mask], oof[mask])})
metA = pd.DataFrame(rows)
metA.to_csv(D("results", "model_A_metrics.csv"), index=False, encoding="utf-8-sig")
pd.concat(pred_rows).to_csv(D("results", "model_A_test_predictions.csv"), index=False, encoding="utf-8-sig")
results["model_A_rows"] = {"n": int(len(A)), "KR": int((A.country == "KR").sum()), "JP": int((A.country == "JP").sum())}

# 성능 차트
fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
for ax, v in zip(axes, metA["검증방식"].unique()):
    s = metA[(metA["검증방식"] == v) & (metA["국가"] == "ALL")]
    bars = ax.bar(s["모델"], s.RMSE, color=["#9ec5f4", "#3987e5", "#104281"], width=0.55)
    for b, r2 in zip(bars, s.R2):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.003, f"RMSE {b.get_height():.3f}\nR² {r2:.2f}", ha="center", fontsize=8, color=C_INK2)
    ax.set_title(v); ax.grid(axis="x", visible=False)
axes[0].set_ylabel("RMSE (낮을수록 좋음)")
fig.suptitle("모델 성능 비교 (한·일 통합 모델)", x=0.01, ha="left", fontsize=12.5, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.93))
save(fig, "fig06_model_performance.png")

# 실제 vs 예측 (시간분할, XGBoost)
pt = pd.concat(pred_rows)
pt = pt[pt.model == "XGBoost"]
fig, ax = plt.subplots(figsize=(4.8, 4.4))
for c in ["JP", "KR"]:
    s = pt[pt.country == c]
    ax.scatter(s.tfr, s.pred, s=13, color=COLORS[c], alpha=0.65, edgecolor="white", linewidth=0.3, label=NAMES[c])
lim = [0.45, 1.95]; ax.plot(lim, lim, color=C_MUTED, lw=1, ls=(0, (4, 3)))
ax.set_xlim(lim); ax.set_ylim(lim); ax.set_xlabel("실제 합계출산율"); ax.set_ylabel("예측 합계출산율")
ax.set_title("XGBoost 실제 vs 예측 (2019~2023)"); ax.legend(loc="upper left", markerscale=1.8)
save(fig, "fig06b_actual_vs_pred.png")

# ---- SHAP: 통합 모델 + 국가별 모델 ----
xgb_all = models["XGBoost"]().fit(A[FA], A.tfr)
joblib.dump(xgb_all, D("models", "xgb_common.joblib"))
ex = shap.TreeExplainer(xgb_all)
sv_all = ex.shap_values(A[FA])
shap_long = []
imp_rows = []
country_models = {}
for c in ["KR", "JP"]:
    sub = A[A.country == c]
    m = models["XGBoost"]().fit(sub[COMMON], sub.tfr)
    country_models[c] = m
    joblib.dump(m, D("models", f"xgb_{c}.joblib"))
    sv = shap.TreeExplainer(m).shap_values(sub[COMMON])
    # 표준화 회귀계수(부호 확인용)
    lr = make_pipeline(StandardScaler(), LinearRegression()).fit(sub[COMMON], sub.tfr)
    coef = lr[-1].coef_
    for i, f in enumerate(COMMON):
        imp_rows.append({"scope": NAMES[c], "country": c, "feature": f, "feature_ko": FEAT_KO[f],
                         "mean_abs_shap": float(np.abs(sv[:, i]).mean()), "std_coef": float(coef[i])})
        shap_long.append(pd.DataFrame({"country": c, "region_id": sub.region_id.values, "year": sub.year.values,
                                       "feature": f, "feature_ko": FEAT_KO[f], "feature_value": sub[f].values, "shap_value": sv[:, i]}))
for i, f in enumerate(FA):
    imp_rows.append({"scope": "한·일 통합", "country": "ALL", "feature": f, "feature_ko": FEAT_KO[f],
                     "mean_abs_shap": float(np.abs(sv_all[:, i]).mean()), "std_coef": np.nan})
imp = pd.DataFrame(imp_rows)
imp["rank"] = imp.groupby("scope").mean_abs_shap.rank(ascending=False).astype(int)
imp["share_pct"] = imp.mean_abs_shap / imp.groupby("scope").mean_abs_shap.transform("sum") * 100
imp.to_csv(D("results", "feature_importance.csv"), index=False, encoding="utf-8-sig")
shap_long = pd.concat(shap_long)
shap_long.to_csv(D("results", "shap_values_long.csv"), index=False, encoding="utf-8-sig")

# 국가 모델 성능(참고: 지역 그룹 5-Fold)
cm_rows = []
for c in ["KR", "JP"]:
    sub = A[A.country == c].reset_index(drop=True)
    oof = np.zeros(len(sub))
    for tri, tei in GroupKFold(n_splits=5).split(sub, groups=sub.region_id):
        m = models["XGBoost"]().fit(sub.iloc[tri][COMMON], sub.iloc[tri].tfr)
        oof[tei] = m.predict(sub.iloc[tei][COMMON])
    cm_rows.append({"모델": f"XGBoost({NAMES[c]} 전용)", "검증방식": "지역 그룹 5-Fold", "국가": c, **metrics(sub.tfr, oof)})
pd.DataFrame(cm_rows).to_csv(D("results", "model_country_metrics.csv"), index=False, encoding="utf-8-sig")

# SHAP 중요도 비교 차트
ic = imp[imp.country.isin(["KR", "JP"])].pivot(index="feature", columns="country", values="share_pct")
ic = ic.loc[ic.max(axis=1).sort_values().index]
fig, ax = plt.subplots(figsize=(7.6, 3.9))
y = np.arange(len(ic))
ax.barh(y + 0.19, ic.KR, height=0.36, color=C_KR, label="한국 모델")
ax.barh(y - 0.19, ic.JP, height=0.36, color=C_JP, label="일본 모델")
for i, (a, b) in enumerate(zip(ic.KR, ic.JP)):
    ax.text(a + 0.6, i + 0.19, f"{a:.0f}%", va="center", fontsize=7.8, color=C_INK2)
    ax.text(b + 0.6, i - 0.19, f"{b:.0f}%", va="center", fontsize=7.8, color=C_INK2)
ax.set_yticks(y, [FEAT_KO[f] for f in ic.index]); ax.grid(axis="y", visible=False)
ax.set_xlabel("변수 중요도 비중 (mean |SHAP| 기준, %)")
ax.set_title("출산율을 설명하는 요인: 한국 vs 일본 (XGBoost + SHAP)")
ax.legend(loc="lower right")
save(fig, "fig07_shap_importance.png")

# SHAP 의존도 (같은 변수, 다른 효과)
fig, axes = plt.subplots(1, 3, figsize=(11, 3.5))
for ax, f in zip(axes, ["marriage_rate", "fm_age_f", "income_rel"]):
    for c in ["JP", "KR"]:
        s = shap_long[(shap_long.country == c) & (shap_long.feature == f)]
        ax.scatter(s.feature_value, s.shap_value, s=9, alpha=0.55, color=COLORS[c], edgecolor="white", linewidth=0.25, label=NAMES[c])
    ax.axhline(0, color="#c3c2b7", lw=0.8)
    ax.set_xlabel(FEAT_KO[f]); ax.set_title(FEAT_KO[f], fontsize=10.5)
axes[0].set_ylabel("출산율에 대한 기여(SHAP)")
axes[0].legend(loc="upper left", markerscale=1.8)
fig.suptitle("변수 값에 따른 출산율 기여도 (SHAP dependence)", x=0.01, ha="left", fontsize=12.5, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.92))
save(fig, "fig08_shap_dependence.png")

# ---- 국가 전용 확장 모델 (각국에만 있는 변수 추가) ----
ext = {}
kr_ext = kr[(kr.year >= 2009) & (kr.year <= 2024)].dropna(subset=["tfr"] + COMMON + ["female_emp_rate", "private_edu", "house_price_growth", "unemp_rate"])
jp_ext = jp[(jp.year >= 2005) & (jp.year <= 2023)].dropna(subset=["tfr"] + COMMON + ["job_ratio", "waitlist_per10k_child"])
for c, df, extra in [("KR", kr_ext, ["female_emp_rate", "private_edu", "house_price_growth", "unemp_rate"]),
                     ("JP", jp_ext, ["job_ratio", "waitlist_per10k_child"])]:
    F = COMMON + extra
    df = df.reset_index(drop=True)
    oof = np.zeros(len(df))
    for tri, tei in GroupKFold(n_splits=5).split(df, groups=df.region_id):
        m = models["XGBoost"]().fit(df.iloc[tri][F], df.iloc[tri].tfr)
        oof[tei] = m.predict(df.iloc[tei][F])
    m = models["XGBoost"]().fit(df[F], df.tfr)
    sv = shap.TreeExplainer(m).shap_values(df[F])
    lr = make_pipeline(StandardScaler(), LinearRegression()).fit(df[F], df.tfr)
    tab = pd.DataFrame({"feature": F, "feature_ko": [FEAT_KO[f] for f in F], "mean_abs_shap": np.abs(sv).mean(0), "std_coef": lr[-1].coef_})
    tab["share_pct"] = tab.mean_abs_shap / tab.mean_abs_shap.sum() * 100
    tab = tab.sort_values("mean_abs_shap", ascending=False)
    tab.insert(0, "country", c)
    ext[c] = {"n": int(len(df)), "years": f"{df.year.min()}~{df.year.max()}", **metrics(df.tfr, oof), "table": tab}
pd.concat([v["table"] for v in ext.values()]).to_csv(D("results", "feature_importance_extended.csv"), index=False, encoding="utf-8-sig")
results["extended"] = {c: {k: v for k, v in e.items() if k != "table"} for c, e in ext.items()}

fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.9))
for ax, c in zip(axes, ["KR", "JP"]):
    t = ext[c]["table"].sort_values("share_pct")
    extra_set = set(t.feature) - set(COMMON)
    cols_ = [COLORS[c] if f in extra_set else ("#9ec5f4" if c == "KR" else "#f5b89e") for f in t.feature]
    ax.barh(t.feature_ko, t.share_pct, color=cols_, height=0.65)
    for i, v in enumerate(t.share_pct):
        ax.text(v + 0.5, i, f"{v:.0f}%", va="center", fontsize=7.8, color=C_INK2)
    ax.grid(axis="y", visible=False)
    ax.set_title(f"{NAMES[c]} 확장 모델 ({ext[c]['years']}, R² {ext[c]['R2']:.2f})", fontsize=10.5)
    ax.set_xlabel("중요도 비중(%)")
fig.suptitle("국가별 고유 변수를 추가한 확장 모델 (진한 색 = 국가 고유 변수)", x=0.01, ha="left", fontsize=12.5, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.92))
save(fig, "fig09_extended_importance.png")

# =================================================================
# 3. 예측 ① 지역별 내년(2026) 합계출산율 — 시차 변수 머신러닝
# =================================================================
def lag_frame(df, c):
    df = df.sort_values(["region_id", "year"]).copy()
    if c == "JP":
        # 일본 도도부현 혼인건수는 대시보드에 2023년까지 -> 2024·2025년은 전국 혼인건수 증가율로 추정
        # (전국 혼인건수: 2023년 474,741건, 2024년 485,092건, 2025년 489,119건 / 후생노동성 인구동태통계)
        g = {2024: 485092 / 474741, 2025: 489119 / 474741}
        base = df[df.year == 2023].set_index("region_id").marriages
        for y, r in g.items():
            idx = df.year == y
            df.loc[idx, "marriages"] = df.loc[idx, "region_id"].map(base).values * r
            df.loc[idx, "marriage_rate"] = df.loc[idx, "marriages"] / df.loc[idx, "population"] * 1000
            df.loc[idx, "marriage_imputed"] = True
        for col in ["fm_age_f", "net_mig_rate", "income_rel"]:
            df[col] = df.groupby("region_id")[col].ffill()
    df["marriage_imputed"] = df.get("marriage_imputed", False)
    df["marriage_imputed"] = df["marriage_imputed"].fillna(False).astype(bool)
    g = df.groupby("region_id")
    df["tfr_lag1"] = g.tfr.shift(1)
    df["d_tfr"] = df.tfr - df.tfr_lag1
    df["d_marriage"] = df.marriage_rate - g.marriage_rate.shift(1)
    df["target_next"] = g.tfr.shift(-1)
    df["is_japan"] = int(c == "JP")
    return df

L = pd.concat([lag_frame(kr, "KR"), lag_frame(jp, "JP")], ignore_index=True)
FB = ["tfr", "tfr_lag1", "d_tfr", "marriage_rate", "d_marriage", "fm_age_f", "aged_share", "net_mig_rate", "income_rel", "is_japan"]
Lm = L[(L.year >= 2002)].dropna(subset=FB)
trainB = Lm[Lm.target_next.notna()]
# 백테스트: 목표연도 2022~2025 (t=2021~2024)를 테스트, 그 이전으로 학습
bt_tr = trainB[trainB.year <= 2020]
bt_te = trainB[(trainB.year >= 2021) & (trainB.year <= 2024)]
yB_tr = bt_tr.target_next - bt_tr.tfr  # 변화량을 예측 -> 트리 모델의 범위 밖 외삽 문제 완화
mB = {
    "나이브(올해=내년)": None,
    "선형회귀": make_pipeline(StandardScaler(), LinearRegression()),
    "XGBoost": XGBRegressor(n_estimators=500, learning_rate=0.03, max_depth=3, subsample=0.8, colsample_bytree=0.8,
                            min_child_weight=5, random_state=SEED),
}
bt_rows, bt_pred = [], bt_te[["country", "region_id", "name_ko", "year", "tfr", "target_next"]].copy()
bt_pred["target_year"] = bt_pred.year + 1
for name, m in mB.items():
    if m is None:
        p = bt_te.tfr.values
    else:
        m.fit(bt_tr[FB], yB_tr)
        p = bt_te.tfr.values + m.predict(bt_te[FB])
    bt_pred[name] = p
    for c in ["ALL", "KR", "JP"]:
        mask = np.ones(len(bt_te), bool) if c == "ALL" else (bt_te.country == c).values
        bt_rows.append({"모델": name, "국가": c, **metrics(bt_te.target_next[mask], p[mask])})
for ty in range(2022, 2026):
    s = bt_pred[bt_pred.target_year == ty]
    for name in mB:
        bt_rows.append({"모델": name, "국가": f"ALL_{ty}", **metrics(s.target_next, s[name])})
metB = pd.DataFrame(bt_rows)
metB.to_csv(D("results", "model_B_backtest_metrics.csv"), index=False, encoding="utf-8-sig")
bt_pred.to_csv(D("results", "model_B_backtest_predictions.csv"), index=False, encoding="utf-8-sig")

# 최종 학습(목표연도 ~2025) 후 2026 예측
final = XGBRegressor(n_estimators=500, learning_rate=0.03, max_depth=3, subsample=0.8, colsample_bytree=0.8,
                     min_child_weight=5, random_state=SEED).fit(trainB[FB], trainB.target_next - trainB.tfr)
lin_final = make_pipeline(StandardScaler(), LinearRegression()).fit(trainB[FB], trainB.target_next - trainB.tfr)
joblib.dump(final, D("models", "xgb_forecast_next_year.joblib"))
cur = Lm[Lm.year == 2025].copy()
cur["pred_xgb"] = cur.tfr + final.predict(cur[FB])
cur["pred_lin"] = cur.tfr + lin_final.predict(cur[FB])
cur["pred_2026"] = (cur.pred_xgb + cur.pred_lin) / 2  # 두 모델 평균(앙상블)
rmse_bt = {c: float(metB[(metB["모델"] == "XGBoost") & (metB["국가"] == c)].RMSE.iloc[0]) for c in ["KR", "JP"]}
cur["band"] = cur.country.map(rmse_bt)
cur["lower_80"] = cur.pred_2026 - 1.2816 * cur.band
cur["upper_80"] = cur.pred_2026 + 1.2816 * cur.band
cur["change"] = cur.pred_2026 - cur.tfr
fc_reg = cur[["country", "region_id", "name_ko", "name_en", "tfr", "pred_xgb", "pred_lin", "pred_2026", "lower_80", "upper_80", "change", "marriage_rate", "d_marriage", "marriage_imputed"]].rename(columns={"tfr": "tfr_2025"})
fc_reg.to_csv(D("results", "forecast_region_2026.csv"), index=False, encoding="utf-8-sig")
results["forecast_region"] = {
    "KR_up": int((fc_reg[fc_reg.country == "KR"].change > 0).sum()), "KR_n": int((fc_reg.country == "KR").sum()),
    "JP_up": int((fc_reg[fc_reg.country == "JP"].change > 0).sum()), "JP_n": int((fc_reg.country == "JP").sum()),
}

# 백테스트 차트
fig, ax = plt.subplots(figsize=(7.6, 3.4))
s = metB[metB["국가"].isin(["ALL", "KR", "JP"])].pivot(index="국가", columns="모델", values="RMSE").loc[["ALL", "KR", "JP"]]
x = np.arange(3); w = 0.26
for i, (mname, col) in enumerate(zip(["나이브(올해=내년)", "선형회귀", "XGBoost"], ["#c3c2b7", "#6da7ec", "#104281"])):
    ax.bar(x + (i - 1) * w, s[mname], width=w - 0.03, color=col, label=mname)
    for xi, v in zip(x, s[mname]):
        ax.text(xi + (i - 1) * w, v + 0.0015, f"{v:.3f}", ha="center", fontsize=7.6, color=C_INK2)
ax.set_xticks(x, ["전체", "한국", "일본"]); ax.grid(axis="x", visible=False)
ax.set_ylabel("RMSE"); ax.set_title("내년 출산율 예측 백테스트 (2022~2025년 예측 오차)")
ax.set_ylim(0, s.values.max() * 1.32)
ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.0))
save(fig, "fig10_backtest.png")

# 2026 지역 예측 차트 (한국 17개 + 일본 상·하위)
fig, axes = plt.subplots(1, 2, figsize=(10.5, 5.2))
for ax, c in zip(axes, ["KR", "JP"]):
    s = fc_reg[fc_reg.country == c].sort_values("pred_2026")
    if c == "JP":
        s = pd.concat([s.head(8), s.tail(8)])
    yy = np.arange(len(s))
    ax.hlines(yy, s.lower_80, s.upper_80, color="#e1e0d9", lw=5)
    ax.scatter(s.tfr_2025, yy, s=26, facecolor="white", edgecolor=C_MUTED, lw=1.2, label="2025 실적", zorder=3)
    ax.scatter(s.pred_2026, yy, s=30, color=COLORS[c], label="2026 예측", zorder=4)
    ax.set_yticks(yy, s.name_ko); ax.grid(axis="y", visible=False)
    ax.set_title(f"{NAMES[c]} {'17개 시도' if c == 'KR' else '도도부현 상·하위 8곳'}", fontsize=10.5)
    ax.set_xlabel("합계출산율")
    if c == "JP":
        ax.axhline(7.5, color="#c3c2b7", lw=0.8, ls=(0, (3, 2)))
axes[0].legend(loc="lower right")
fig.suptitle("2026년 지역별 합계출산율 예측 (회색 막대 = 80% 예측구간)", x=0.01, ha="left", fontsize=12.5, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.94))
save(fig, "fig11_forecast_region_2026.png")

# =================================================================
# 4. 예측 ② 국가 합계출산율 2026~2030 — 시계열 모델
# =================================================================
H = 5
ts_rows, fc_rows, bt_ts = [], [], []
for c in ["KR", "JP"]:
    s = nat[(nat.country == c) & (nat.year >= 1990)].set_index("year").tfr
    ly = np.log(s.values)

    def fit_ets(y):
        return ExponentialSmoothing(y, trend="add", damped_trend=True).fit(optimized=True)

    def fit_arima(y):
        best = None
        for p in range(3):
            for q in range(3):
                try:
                    m = ARIMA(y, order=(p, 1, q), trend="n").fit()
                    if best is None or m.aic < best.aic:
                        best = m
                except Exception:
                    pass
        return best

    # 백테스트: 2019년까지로 학습 -> 2020~2025 예측
    cut = list(s.index).index(2019) + 1
    e_bt = np.exp(fit_ets(ly[:cut]).forecast(len(s) - cut))
    a_bt = np.exp(fit_arima(ly[:cut]).forecast(len(s) - cut))
    actual = s.values[cut:]
    for name, p in [("ETS(감쇠추세)", e_bt), ("ARIMA", a_bt), ("앙상블 평균", (e_bt + a_bt) / 2)]:
        ts_rows.append({"국가": c, "모델": name, **metrics(actual, p)})
        for yv, pv, av in zip(s.index[cut:], p, actual):
            bt_ts.append({"country": c, "model": name, "year": int(yv), "actual": av, "pred": float(pv)})
    # 최종 예측
    ets = fit_ets(ly)
    ar = fit_arima(ly)
    ef = np.exp(ets.forecast(H))
    af_obj = ar.get_forecast(H)
    af = np.exp(af_obj.predicted_mean)
    ci = np.exp(af_obj.conf_int(alpha=0.2))
    ens = (ef + af) / 2
    years = np.arange(s.index.max() + 1, s.index.max() + 1 + H)
    for i, yv in enumerate(years):
        fc_rows.append({"country": c, "year": int(yv), "ets": float(ef[i]), "arima": float(af[i]), "forecast": float(ens[i]),
                        "lower_80": float(min(ci[i, 0], ef[i])), "upper_80": float(max(ci[i, 1], ef[i])),
                        "arima_order": str(ar.model.order)})
metTS = pd.DataFrame(ts_rows)
metTS.to_csv(D("results", "national_ts_backtest_metrics.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(bt_ts).to_csv(D("results", "national_ts_backtest_predictions.csv"), index=False, encoding="utf-8-sig")
fcN = pd.DataFrame(fc_rows)
fcN.to_csv(D("results", "forecast_national_2026_2030.csv"), index=False, encoding="utf-8-sig")

fig, ax = plt.subplots(figsize=(8.2, 3.9))
for c in ["KR", "JP"]:
    s = nat[(nat.country == c) & (nat.year >= 2000)]
    f = fcN[fcN.country == c]
    ax.plot(s.year, s.tfr, color=COLORS[c], lw=2, label=f"{NAMES[c]} 실적")
    xx = [s.year.iloc[-1]] + list(f.year); yy = [s.tfr.iloc[-1]] + list(f.forecast)
    ax.fill_between(xx, [s.tfr.iloc[-1]] + list(f.lower_80), [s.tfr.iloc[-1]] + list(f.upper_80), color=COLORS[c], alpha=0.14, lw=0)
    ax.plot(xx, yy, color=COLORS[c], lw=2, ls=(0, (4, 2)), label=f"{NAMES[c]} 예측")
    ax.annotate(f"{f.forecast.iloc[-1]:.2f}", (f.year.iloc[-1], f.forecast.iloc[-1]), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9, color=C_INK2)
ax.axvline(2025.5, color="#c3c2b7", lw=0.8)
ax.text(2025.7, 1.62, "예측 →", color=C_MUTED, fontsize=8.5)
ax.set_xlim(2000, 2032); ax.set_ylim(0.4, 1.7)
ax.set_title("국가 합계출산율 예측 2026~2030 (ETS·ARIMA 앙상블, 음영 = 80% 구간)")
ax.set_ylabel("합계출산율(명)")
ax.legend(ncol=4, loc="lower left", fontsize=8.5)
save(fig, "fig12_forecast_national.png")

# =================================================================
# 5. Power BI용 테이블
# =================================================================
rm = pd.read_csv(D("data", "region_master.csv"), dtype={"code": str})
rm.to_csv(D("powerbi", "dim_region.csv"), index=False, encoding="utf-8-sig")
keep = ["region_id", "year", "tfr", "births", "population", "marriage_rate", "fm_age_f", "aged_share", "density", "net_mig_rate",
        "income_rel", "daycare_per10k"]
fy = pd.concat([kr[keep + ["female_emp_rate", "private_edu", "house_price_growth"]], jp[keep + ["job_ratio", "waitlist_per10k_child"]]], ignore_index=True)
fy = fy[fy.year >= 2000]
fy.to_csv(D("powerbi", "fact_region_year.csv"), index=False, encoding="utf-8-sig")
nat_out = nat[["country", "year", "tfr"]].assign(구분="실적", lower_80=np.nan, upper_80=np.nan)
nat_out = pd.concat([nat_out, fcN.rename(columns={"forecast": "tfr"})[["country", "year", "tfr", "lower_80", "upper_80"]].assign(구분="예측")])
nat_out["country_name"] = nat_out.country.map(NAMES)
nat_out.to_csv(D("powerbi", "fact_national_tfr.csv"), index=False, encoding="utf-8-sig")
imp_pb = pd.concat([imp[["scope", "country", "feature", "feature_ko", "mean_abs_shap", "share_pct", "std_coef"]].assign(model="공통 변수 모델"),
                    pd.concat([v["table"] for v in ext.values()]).assign(scope=lambda x: x.country.map(NAMES), model="확장 모델")])
imp_pb.to_csv(D("powerbi", "fact_feature_importance.csv"), index=False, encoding="utf-8-sig")
shap_long.to_csv(D("powerbi", "fact_shap_points.csv"), index=False, encoding="utf-8-sig")
fc_reg.to_csv(D("powerbi", "fact_forecast_region_2026.csv"), index=False, encoding="utf-8-sig")
bt_pred.to_csv(D("powerbi", "fact_backtest_region.csv"), index=False, encoding="utf-8-sig")
mm = pd.concat([metA.assign(분석="모델A 요인분석"), metB.assign(분석="모델B 내년 예측", 검증방식="백테스트 2022~2025"),
                metTS.assign(분석="국가 시계열 예측", 검증방식="백테스트 2020~2025")])
mm.to_csv(D("powerbi", "fact_model_metrics.csv"), index=False, encoding="utf-8-sig")

# 결과 요약 저장
results["metrics_A"] = metA.to_dict("records")
results["metrics_B"] = metB.to_dict("records")
results["metrics_TS"] = metTS.to_dict("records")
results["forecast_national"] = fcN.to_dict("records")
results["importance"] = imp.to_dict("records")
with open(D("results", "summary.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1, default=float)
print(json.dumps({k: results[k] for k in ["kr_below_jp_since", "regional_2025", "model_A_rows", "extended", "forecast_region"]}, ensure_ascii=False, indent=1, default=float))
print(metA[metA["국가"] == "ALL"].round(3).to_string())
print(metA[metA["국가"] != "ALL"].round(3).to_string())
print(pd.DataFrame(cm_rows).round(3).to_string())
print(imp.sort_values(["scope", "rank"]).round(3).to_string())
print(metB.round(4).to_string())
print(metTS.round(3).to_string())
print(fcN.round(3).to_string())
