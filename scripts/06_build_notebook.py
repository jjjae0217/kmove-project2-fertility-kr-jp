"""06_build_notebook.py — 전처리·모델링 스크립트를 설명이 붙은 Jupyter 노트북으로 변환"""
import os, re
import nbformat as nbf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pre = open(os.path.join(BASE, "scripts", "01_preprocess.py"), encoding="utf-8").read()
mod = open(os.path.join(BASE, "scripts", "02_model.py"), encoding="utf-8").read()

nb = nbf.v4.new_notebook()
C, M = nbf.v4.new_code_cell, nbf.v4.new_markdown_cell
cells = []
cells.append(M("""# 한국·일본 지역별 합계출산율 비교와 머신러닝 예측

**전체 흐름**: 데이터 수집(raw) → 전처리(지역×연도 패널) → EDA → 머신러닝 요인 분석(XGBoost + SHAP) → 예측(2026 지역, 2026~2030 국가) → Power BI용 테이블 출력

- 이 노트북은 `notebooks/` 폴더에서 실행한다고 가정합니다. (상위 폴더의 `raw/`, `data/`, `figures/` 등을 사용)
- 필요 패키지: `pandas numpy scikit-learn xgboost shap statsmodels matplotlib joblib`
  - 설치가 안 되어 있으면 Anaconda Prompt에서 `pip install xgboost shap` 실행
- 원자료 출처: KOSIS 국가통계포털, e-Stat 통계 대시보드 API(일본 총무성), World Bank WDI API (수집일 2026-11-10)"""))

# ---------- 전처리 ----------
cells.append(M("## 1. 전처리\n원자료(KOSIS csv 다운로드 형식, e-Stat API 결과, World Bank API 결과)를 읽어 **지역×연도 패널**로 정리합니다."))
p = pre.replace('BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))', 'BASE = os.path.abspath("..")  # notebooks 폴더 기준 상위 폴더')
p = re.sub(r'^"""[\s\S]*?"""\n', "", p, count=1)
p = p.replace('if __name__ == "__main__":\n    main()\n', "")
parts = re.split(r"\n# -{60,}\n", p)
for part in parts:
    part = part.strip("\n")
    if part:
        cells.append(C(part))
cells.append(C("main()\n\npd.read_csv(os.path.join(OUT, 'panel_common.csv')).head()"))

# ---------- 모델링 ----------
m = mod.replace('BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))', 'BASE = os.path.abspath("..")')
m = re.sub(r'^"""[\s\S]*?"""\n', "", m, count=1)
m = m.replace('matplotlib.use("Agg")\n', "%matplotlib inline\n")
m = m.replace('"font.family": "Noto Sans CJK KR"', '"font.family": ["Malgun Gothic", "Noto Sans CJK KR", "AppleGothic"]')
m = m.replace('    fig.savefig(D("figures", name), bbox_inches="tight", facecolor="white")\n    plt.close(fig)',
              '    fig.savefig(D("figures", name), bbox_inches="tight", facecolor="white")\n    plt.show()')
titles = {
    "1. EDA": "## 2. 탐색적 데이터 분석 (EDA)",
    "2. 머신러닝 요인 분석": "## 3. 머신러닝 요인 분석 (모델 A)\n같은 해의 변수로 출산율을 설명합니다. 검증은 **시간 분할**과 **지역 그룹 5-Fold** 두 가지로 합니다.",
    "3. 예측 ①": "## 4. 예측 ① 지역별 내년(2026) 출산율 (모델 B)\n출산율 수준 대신 '내년-올해 변화량'을 예측해 트리 모델의 외삽 한계를 피합니다. 2022~2025년 백테스트로 검증합니다.",
    "4. 예측 ②": "## 5. 예측 ② 국가 출산율 2026~2030 (ETS·ARIMA)",
    "5. Power BI용": "## 6. Power BI용 테이블 출력",
}
blocks = re.split(r"\n# =+\n# (.+)\n# =+\n", m)
head = blocks[0]
cells.append(M("## 0. 공통 설정 (라이브러리, 차트 스타일, 데이터 로드)"))
cells.append(C(head.strip("\n")))
for i in range(1, len(blocks), 2):
    title, body = blocks[i], blocks[i + 1]
    md = next((v for k, v in titles.items() if title.startswith(k)), "## " + title)
    cells.append(M(md))
    # 하위 섹션(# 1-1, # ---- SHAP 등) 단위로 셀 분리
    subs = re.split(r"\n(?=# (?:\d-\d|---- ))", body.strip("\n"))
    for s in subs:
        s = s.strip("\n")
        if s:
            cells.append(C(s))
cells.append(M("""## 7. 정리
- 요인 분석: 한국은 조혼인율·여성 초혼연령·인구밀도가 설명력의 약 78%, 일본은 고령인구 비율·보육시설·혼인율 등이 고르게 작용
- 내년 예측: 시차 변수 XGBoost가 나이브 예측 대비 오차 약 19% 감소 (2022~2025 백테스트)
- 결과 파일: `results/`, 그림: `figures/`, Power BI 테이블: `powerbi/`"""))
nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
os.makedirs(os.path.join(BASE, "notebooks"), exist_ok=True)
nbf.write(nb, os.path.join(BASE, "notebooks", "한일출산율_ML분석.ipynb"))
print("cells:", len(cells))
