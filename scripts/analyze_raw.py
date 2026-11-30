"""
국민건강영양조사 원자료(2016–2024) 분석: 비만군 안의 이상지질혈증 동반 추이

입력 : 연도별 기본DB SAS 파일 (hn16_all.sas7bdat ... hn24_all.sas7bdat)
       → 원자료는 저장소에 올리지 않음(질병관리청 누리집에서 직접 내려받기)
출력 : results/raw_*.csv, figures/fig5~6

실행 : python scripts/analyze_raw.py <원자료 폴더>
       (폴더 안 어디에 있든 hnYY_all.sas7bdat 파일을 찾아 읽음)

정의
- 대상: 19세 이상, 검진·설문 가중치(wt_itvex) > 0
- 비만: 체질량지수 ≥25 kg/㎡, 임신부 제외(HE_obe 결측 = 임신부)
- 고콜레스테롤혈증: HE_HCHOL (질병관리청 정의: 8시간 이상 공복 TC ≥240 또는 콜레스테롤강하제 복용)
- 고중성지방혈증: HE_HTG (질병관리청 정의: 12시간 이상 공복 TG ≥200)
- 이상지질혈증(학회 정의①을 19세 이상에 적용): 8시간 이상 공복자 중
    고LDL(LDL ≥160 또는 이상지질혈증 약 복용) 또는 TG ≥200 또는 HDL <40 mg/dL
    LDL = Friedewald(TC − HDL − TG/5), TG ≥400이면 직접측정 LDL(HE_LDL_drct)
    → 2022년부터 직접측정 LDL 대상이 전체로 확대됐으므로, 연도 간 비교를 위해 전 연도 같은 방식 적용
- 이상지질혈증 약 복용: DI2_2 = 1~4 (질병관리청 HE_HCHOL 산출과 같은 기준, 원자료로 역확인)
- 연령표준화: 2005년 추계인구 연령구조(19–29, 30–39, …, 70+). 공표된 연령별 조율과 표준화 값으로 역산한 가중치
  (질병관리청 공표 표준화 값을 ±0.06%p 이내로 재현)
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from knhanes_survey import weighted_prop, age_group, AGE_LABELS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES, FIG, DATA = ROOT / "results", ROOT / "figures", ROOT / "data"
RES.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)

# 2005년 추계인구 연령구조 (공표값 역산, 합=1)
STD_W = {
    "전체": [0.2275, 0.2327, 0.2263, 0.1437, 0.1005, 0.0693],
    "남자": [0.2254, 0.2386, 0.2246, 0.1367, 0.1029, 0.0718],
    "여자": [0.2311, 0.2313, 0.2290, 0.1305, 0.1083, 0.0698],
}
for k, v in STD_W.items():
    s = sum(v)
    STD_W[k] = [x / s for x in v]

COLS = ["year", "sex", "age", "HE_BMI", "HE_obe", "HE_wc", "HE_chol", "HE_TG", "HE_HDL_st2",
        "HE_LDL_drct", "HE_HCHOL", "HE_HTG", "HE_fst", "DI2_2", "wt_itvex", "kstrata", "psu"]
SEX = {"전체": None, "남자": 1, "여자": 2}


def load(raw_dir):
    files = sorted(Path(raw_dir).rglob("hn*_all.sas7bdat"))
    if not files:
        raise SystemExit(f"{raw_dir} 에서 hnYY_all.sas7bdat 파일을 찾지 못했습니다.")
    parts = []
    for fp in files:
        chunks = [ch[[c for c in COLS if c in ch.columns]]
                  for ch in pd.read_sas(fp, chunksize=5000, encoding="latin1")]
        d = pd.concat(chunks, ignore_index=True)
        parts.append(d)
        print(f"  읽음: {fp.name} ({len(d):,}명)")
    return pd.concat(parts, ignore_index=True)


def derive(df):
    df = df.copy()
    df["year"] = df.year.astype(int)
    df["ag"] = age_group(df.age)
    adult = (df.age >= 19)
    preg_excl = df.HE_obe.notna()
    df["ob"] = np.where(adult & preg_excl, (df.HE_BMI >= 25).astype(float), np.nan)
    df["bmi_cat"] = pd.cut(df.HE_BMI.where(preg_excl), [0, 18.5, 23, 25, 1000], right=False,
                           labels=["저체중(<18.5)", "정상(18.5-22.9)", "비만전단계(23-24.9)", "비만(≥25)"])
    df["hc"] = df.HE_HCHOL
    df["htg"] = df.HE_HTG
    drug = np.select([df.DI2_2.isin([1, 2, 3, 4]), df.DI2_2.isin([5, 8])], [1.0, 0.0], np.nan)
    df["drug"] = drug
    ok = (df.HE_fst >= 8) & df.HE_chol.notna() & df.HE_TG.notna() & df.HE_HDL_st2.notna()
    ldl = np.where(df.HE_TG < 400, df.HE_chol - df.HE_HDL_st2 - df.HE_TG / 5, df.HE_LDL_drct)
    df["ldl"] = np.where(ok, ldl, np.nan)
    lip_ok = ok & pd.notna(df["ldl"]) & pd.notna(df["drug"])
    df["high_ldl"] = np.where(lip_ok, ((df.ldl >= 160) | (df.drug == 1)).astype(float), np.nan)
    df["tg200"] = np.where(lip_ok, (df.HE_TG >= 200).astype(float), np.nan)
    df["low_hdl"] = np.where(lip_ok, (df.HE_HDL_st2 < 40).astype(float), np.nan)
    df["dyslip"] = np.where(lip_ok, ((df.high_ldl == 1) | (df.tg200 == 1) | (df.low_hdl == 1)).astype(float), np.nan)
    both_ok = pd.notna(df["ob"]) & pd.notna(df["dyslip"])
    df["ob_dyslip"] = np.where(both_ok, ((df.ob == 1) & (df.dyslip == 1)).astype(float), np.nan)
    df["adult"] = adult & (df.wt_itvex.fillna(0) > 0)
    return df


def estimate(d, var, base_dom, sex):
    """조율(가중) + 연령표준화 추정치와 표준오차."""
    sdom = base_dom & (d.adult) & ((d.sex == SEX[sex]) if SEX[sex] else True)
    p, se, n = weighted_prop(d, var, sdom)
    ps, ses = [], []
    for ag in AGE_LABELS:
        pa, sa, _ = weighted_prop(d, var, sdom & (d.ag == ag))
        ps.append(pa)
        ses.append(sa)
    w = np.array(STD_W[sex])
    ps, ses = np.array(ps), np.array(ses)
    if np.isnan(ps).any():
        pstd, sestd = np.nan, np.nan
    else:
        pstd = float((w * ps).sum())
        sestd = float(np.sqrt((w ** 2 * ses ** 2).sum()))
    return dict(n=n, crude=p * 100, crude_se=se * 100, std=pstd * 100, std_se=sestd * 100)


def main(raw_dir):
    print("원자료 읽는 중…")
    df = derive(load(raw_dir))
    years = sorted(df.year.unique())

    # ---- 1) 공표값 재현 검증 (연령표준화 총계) ----
    pub = pd.read_csv(DATA / "kdca_knhanes_prevalence_long.csv", encoding="utf-8-sig")
    val = []
    for y in years:
        d = df[df.year == y]
        for ind, var in [("obesity", "ob"), ("hypercholesterolemia", "hc")]:
            for sex in SEX:
                e = estimate(d, var, pd.Series(True, index=d.index), sex)
                q = pub[(pub.indicator == ind) & (pub.year == y) & (pub.sex == sex) & (pub.age_group == "19+")]
                val.append(dict(indicator=ind, year=y, sex=sex, raw_std=round(e["std"], 1),
                                published_std=float(q.prevalence_pct.iloc[0]) if len(q) else np.nan))
    val = pd.DataFrame(val)
    val["diff"] = (val.raw_std - val.published_std).round(1)
    val.to_csv(RES / "raw_validation_vs_published.csv", index=False, encoding="utf-8-sig")
    print(f"[검증] 표준화 총계 {len(val)}개, 최대 |차이| = {val['diff'].abs().max():.1f}%p")

    # ---- 2) 비만 여부별 지질이상 유병률 (연도·성별) ----
    rows = []
    for y in years:
        d = df[df.year == y]
        for grp, dom in [("비만(BMI≥25)", d.ob == 1), ("비만 아님(BMI<25)", d.ob == 0), ("전체 성인", pd.Series(True, index=d.index))]:
            for sex in SEX:
                for var, name in [("dyslip", "이상지질혈증"), ("hc", "고콜레스테롤혈증"), ("htg", "고중성지방혈증"),
                                  ("high_ldl", "고LDL콜레스테롤혈증"), ("low_hdl", "저HDL콜레스테롤혈증")]:
                    e = estimate(d, var, dom, sex)
                    rows.append(dict(year=y, group=grp, sex=sex, indicator=name, **{k: round(v, 2) if isinstance(v, float) else v for k, v in e.items()}))
    by_ob = pd.DataFrame(rows)
    by_ob.to_csv(RES / "raw_lipid_by_obesity_year.csv", index=False, encoding="utf-8-sig")

    # ---- 3) '비만 + 이상지질혈증' 동시 보유율 (전체 성인 중) ----
    jrows = []
    for y in years:
        d = df[df.year == y]
        for sex in SEX:
            e = estimate(d, "ob_dyslip", pd.Series(True, index=d.index), sex)
            jrows.append(dict(year=y, sex=sex, **{k: round(v, 2) if isinstance(v, float) else v for k, v in e.items()}))
    joint = pd.DataFrame(jrows)
    joint.to_csv(RES / "raw_obesity_dyslipidemia_joint.csv", index=False, encoding="utf-8-sig")

    # ---- 4) 비만도 4단계별 이상지질혈증 (3년 단위 통합) ----
    df["period"] = pd.cut(df.year, [2015, 2018, 2021, 2024], labels=["2016-2018", "2019-2021", "2022-2024"])
    crow = []
    for per, d in df.groupby("period", observed=True):
        d = d.copy()
        d["wt_itvex"] = d.wt_itvex / d.year.nunique()          # 통합 가중치
        d["kstrata"] = d.year.astype(str) + "_" + d.kstrata.astype(str)
        d["psu"] = d.year.astype(str) + "_" + d.psu.astype(str)
        for cat in ["저체중(<18.5)", "정상(18.5-22.9)", "비만전단계(23-24.9)", "비만(≥25)"]:
            e = estimate(d, "dyslip", d.bmi_cat == cat, "전체")
            crow.append(dict(period=per, bmi_category=cat, **{k: round(v, 2) if isinstance(v, float) else v for k, v in e.items()}))
    bmicat = pd.DataFrame(crow)
    bmicat.to_csv(RES / "raw_dyslipidemia_by_bmi_category.csv", index=False, encoding="utf-8-sig")

    # ---- 5) 요약: 비만군/비비만군 비(比)와 변화 ----
    t = by_ob[(by_ob.indicator == "이상지질혈증") & (by_ob.sex == "전체")].pivot(index="year", columns="group", values="std")
    summ = pd.DataFrame({
        "obese_std": t["비만(BMI≥25)"], "nonobese_std": t["비만 아님(BMI<25)"],
        "ratio_obese_nonobese": (t["비만(BMI≥25)"] / t["비만 아님(BMI<25)"]).round(2),
        "gap_pp": (t["비만(BMI≥25)"] - t["비만 아님(BMI<25)"]).round(1),
    })
    summ.to_csv(RES / "raw_summary_obese_vs_nonobese.csv", encoding="utf-8-sig")

    print(summ.to_string())
    print(joint[joint.sex == "전체"][["year", "crude", "std"]].to_string(index=False))
    print(bmicat[["period", "bmi_category", "crude", "std", "n"]].to_string(index=False))
    make_figures(by_ob, joint)


def make_figures(by_ob, joint):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for name in ("Noto Sans CJK KR", "NanumGothic", "Malgun Gothic", "AppleGothic"):
        if any(f.name == name for f in font_manager.fontManager.ttflist):
            plt.rcParams["font.family"] = name
            break
    plt.rcParams.update({
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c4c4c4",
        "axes.labelcolor": "#666666", "xtick.color": "#666666", "ytick.color": "#666666",
        "axes.grid": True, "grid.color": "#ececec", "axes.axisbelow": True,
        "figure.dpi": 150, "savefig.dpi": 200, "axes.unicode_minus": False})
    TEXT, TEXT2 = "#191919", "#666666"
    C = {"비만(BMI≥25)": "#f47230", "비만 아님(BMI<25)": "#257de0"}

    # 그림 5: 이상지질혈증 동반율 — 비만군 vs 비비만군 (전체/남/여)
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.4), sharey=True)
    d0 = by_ob[by_ob.indicator == "이상지질혈증"]
    for ax, sex in zip(axes, ["전체", "남자", "여자"]):
        for grp in ["비만(BMI≥25)", "비만 아님(BMI<25)"]:
            s = d0[(d0.sex == sex) & (d0.group == grp)].sort_values("year")
            ax.fill_between(s.year, s["std"] - 1.96 * s.std_se, s["std"] + 1.96 * s.std_se, color=C[grp], alpha=0.13, lw=0)
            ax.plot(s.year, s["std"], color=C[grp], lw=2, marker="o", ms=4.5, mec="white", mew=1, label=grp)
            ax.annotate(f"{s['std'].iloc[-1]:.1f}%", (s.year.iloc[-1], s["std"].iloc[-1]), xytext=(6, 0),
                        textcoords="offset points", va="center", fontsize=9, color=TEXT)
        ax.set_title(sex, loc="left", fontsize=11.5, color=TEXT)
        ax.set_xticks(range(2016, 2025))
        ax.set_xticklabels([f"'{y % 100}" for y in range(2016, 2025)])
        ax.set_xlim(2015.6, 2025.2)
    axes[0].set_ylim(0, 80)
    axes[0].set_ylabel("이상지질혈증 유병률 (%, 연령표준화)")
    axes[0].legend(loc="lower left", frameon=False, fontsize=9)
    fig.suptitle("비만한 성인의 이상지질혈증 동반율, 2016–2024 (국민건강영양조사 원자료)",
                 x=0.01, ha="left", fontsize=13, color=TEXT)
    fig.text(0.01, 0.01, "이상지질혈증: 8시간 이상 공복 시 LDL ≥160(또는 약 복용)·TG ≥200·HDL <40 mg/dL 중 1개 이상 · "
             "음영: 95% 신뢰구간 · 2005년 추계인구 연령표준화 · 19세 이상, 임신부 제외", fontsize=7.5, color=TEXT2)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(FIG / "fig5_dyslipidemia_obese_vs_nonobese_2016_2024.png")
    plt.close(fig)

    # 그림 6: 비만군 안의 지질이상 구성 변화
    comps = ["고LDL콜레스테롤혈증", "고중성지방혈증", "저HDL콜레스테롤혈증"]
    cc = {"고LDL콜레스테롤혈증": "#257de0", "고중성지방혈증": "#f47230", "저HDL콜레스테롤혈증": "#00b894"}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, grp in zip(axes, ["비만(BMI≥25)", "비만 아님(BMI<25)"]):
        ends = []
        for comp in comps:
            s = by_ob[(by_ob.indicator == comp) & (by_ob.sex == "전체") & (by_ob.group == grp)].sort_values("year")
            ax.plot(s.year, s["std"], color=cc[comp], lw=2, marker="o", ms=4.5, mec="white", mew=1, label=comp)
            ends.append([s["std"].iloc[-1], s["std"].iloc[-1], s.year.iloc[-1]])
        ends.sort(key=lambda e: e[0])
        for i in range(1, len(ends)):              # 끝 라벨 겹침 방지(최소 간격 1.8%p)
            ends[i][1] = max(ends[i][1], ends[i - 1][1] + 1.8)
        for v, ypos, x in ends:
            ax.annotate(f"{v:.1f}%", (x, v), xytext=(x + 0.15, ypos), textcoords="data",
                        va="center", fontsize=9, color=TEXT)
        ax.set_title(grp, loc="left", fontsize=11.5, color=TEXT)
        ax.set_xticks(range(2016, 2025))
        ax.set_xticklabels([f"'{y % 100}" for y in range(2016, 2025)])
        ax.set_xlim(2015.6, 2025.2)
        ax.axvline(2021.5, color="#c4c4c4", lw=1, ls=(0, (3, 2)))
    axes[0].text(2021.6, 1.5, "2022 검사기관 변경", fontsize=8, color=TEXT2)
    axes[0].set_ylim(0, 45)
    axes[0].set_ylabel("유병률 (%, 연령표준화)")
    axes[0].legend(loc="upper left", frameon=False, fontsize=9)
    fig.suptitle("지질이상 구성: 비만군은 고중성지방·저HDL이 높고, 고LDL은 두 군 모두 상승",
                 x=0.01, ha="left", fontsize=13, color=TEXT)
    fig.text(0.01, 0.01, "전체 성인(19세 이상) · 고LDL: LDL ≥160 또는 이상지질혈증 약 복용 · 고중성지방: TG ≥200 · 저HDL: HDL <40 mg/dL · "
             "8시간 이상 공복 · 자료: 국민건강영양조사 원자료", fontsize=7.5, color=TEXT2)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(FIG / "fig6_lipid_components_by_obesity_2016_2024.png")
    plt.close(fig)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("사용법: python scripts/analyze_raw.py <원자료 폴더>")
    main(sys.argv[1])
