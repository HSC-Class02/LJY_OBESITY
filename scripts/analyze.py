"""
성인 비만율 변화와 이상지질혈증(고콜레스테롤혈증 등) 동반 추이 분석

입력: data/*.csv (scripts/build_dataset.py 로 생성)
출력: results/*.csv, figures/*.png

실행: python scripts/analyze.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]
DATA, RES, FIG = ROOT / "data", ROOT / "results", ROOT / "figures"
RES.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)

# ---- 스타일 (색: 범주형 1~3번 슬롯, 색각이상 검증 통과) ----
for name in ("Noto Sans CJK KR", "NanumGothic", "Malgun Gothic", "AppleGothic"):
    if any(f.name == name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams.update({
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#c4c4c4", "axes.labelcolor": "#666666",
    "xtick.color": "#666666", "ytick.color": "#666666",
    "axes.grid": True, "grid.color": "#ececec", "grid.linewidth": 0.8,
    "axes.axisbelow": True, "figure.dpi": 150, "savefig.dpi": 200,
    "axes.unicode_minus": False,
})
TEXT, TEXT2 = "#191919", "#666666"
COLOR = {"전체": "#257de0", "남자": "#f47230", "여자": "#00b894"}
C_OB, C_HC = "#257de0", "#f47230"

long = pd.read_csv(DATA / "kdca_knhanes_prevalence_long.csv", encoding="utf-8-sig")
wide = pd.read_csv(DATA / "kdca_obesity_hyperchol_summary_wide.csv", encoding="utf-8-sig")
lip = pd.read_csv(DATA / "ksola_lipid_abnormality_trend_2007_2022.csv", encoding="utf-8-sig")
byob = pd.read_csv(DATA / "ksola_dyslipidemia_by_obesity.csv", encoding="utf-8-sig")


def series(ind, sex, age="19+"):
    d = long[(long.indicator == ind) & (long.sex == sex) & (long.age_group == age)]
    return d.set_index("year")["prevalence_pct"].sort_index()


def ols_slope(s):
    x, y = s.index.values.astype(float), s.values
    return np.polyfit(x, y, 1)[0]


# =========================================================================
# 1) 기간별 변화량 요약
# =========================================================================
rows = []
for ind, windows in {"obesity": [(1998, 2024), (2016, 2025)],
                     "hypercholesterolemia": [(2016, 2025)]}.items():
    for sex in ("전체", "남자", "여자"):
        s = series(ind, sex)
        for a, b in windows:
            w = s.loc[a:b]
            rows.append({
                "indicator": ind, "sex": sex, "from": a, "to": b,
                "value_from": s[a], "value_to": s[b],
                "change_pp": round(s[b] - s[a], 1),
                "change_relative_pct": round((s[b] - s[a]) / s[a] * 100, 1),
                "ols_slope_pp_per_year": round(ols_slope(w), 2),
                "n_years": len(w),
            })
changes = pd.DataFrame(rows)
changes.to_csv(RES / "summary_changes.csv", index=False, encoding="utf-8-sig")

# =========================================================================
# 2) 코로나19 전·중·후 평균 비교 (2016–2025)
# =========================================================================
periods = {"코로나 이전(2016-2019)": (2016, 2019), "유행기(2020-2022)": (2020, 2022),
           "이후(2023-2025)": (2023, 2025)}
prow = []
for ind in ("obesity", "hypercholesterolemia"):
    for sex in ("전체", "남자", "여자"):
        s = series(ind, sex)
        r = {"indicator": ind, "sex": sex}
        for k, (a, b) in periods.items():
            r[k] = round(s.loc[a:b].mean(), 1)
        prow.append(r)
period_means = pd.DataFrame(prow)
period_means.to_csv(RES / "period_means_covid.csv", index=False, encoding="utf-8-sig")

# =========================================================================
# 3) 비만율과 고콜레스테롤혈증의 동반 추이 (연도 단위, 생태학적 상관)
#    - 수준(level) 상관은 두 지표가 모두 시간에 따라 오르면 높게 나오므로
#      1차 차분(전년 대비 변화량) 상관도 함께 제시
# =========================================================================
crow = []
for sex in ("전체", "남자", "여자"):
    ob = series("obesity", sex).loc[2016:2025]
    hc = series("hypercholesterolemia", sex).loc[2016:2025]
    r_level = np.corrcoef(ob, hc)[0, 1]
    r_diff = np.corrcoef(ob.diff().dropna(), hc.diff().dropna())[0, 1]
    crow.append({"sex": sex, "years": "2016-2025", "n": len(ob),
                 "pearson_r_level": round(r_level, 2),
                 "pearson_r_first_difference": round(r_diff, 2)})
corr = pd.DataFrame(crow)
corr.to_csv(RES / "co_trend_correlation.csv", index=False, encoding="utf-8-sig")

# =========================================================================
# 4) 성·연령별 10년 변화 (2016 → 2025)
# =========================================================================
ages = ["19-29", "30-39", "40-49", "50-59", "60-69", "70+"]
arow = []
for sex in ("전체", "남자", "여자"):
    for age in ages:
        ob, hc = series("obesity", sex, age), series("hypercholesterolemia", sex, age)
        arow.append({"sex": sex, "age_group": age,
                     "obesity_2016": ob[2016], "obesity_2025": ob[2025],
                     "obesity_change_pp": round(ob[2025] - ob[2016], 1),
                     "hyperchol_2016": hc[2016], "hyperchol_2025": hc[2025],
                     "hyperchol_change_pp": round(hc[2025] - hc[2016], 1)})
age_chg = pd.DataFrame(arow)
age_chg.to_csv(RES / "change_by_sex_age_2016_2025.csv", index=False, encoding="utf-8-sig")

# =========================================================================
# 5) 비만도별 이상지질혈증 동반 배수 (학회 분석)
# =========================================================================
brow = []
for ed, g in byob.groupby("edition"):
    v = g.set_index("group")["dyslipidemia_prevalence_pct"]
    brow.append({"edition": ed, "knhanes_years": g.knhanes_years.iloc[0],
                 "obese_vs_normal_ratio": round(v["비만(≥25)"] / v["정상(18.5-22.9)"], 2),
                 "obese_minus_normal_pp": round(v["비만(≥25)"] - v["정상(18.5-22.9)"], 1),
                 "abdominal_vs_none_ratio": round(v["복부비만(남≥90cm, 여≥85cm)"] / v["복부비만 없음"], 2)})
pd.DataFrame(brow).to_csv(RES / "dyslipidemia_obesity_ratio.csv", index=False, encoding="utf-8-sig")

lip_chg = pd.DataFrame([{
    "component": c, "2007": lip.set_index("year").loc[2007, c], "2022": lip.set_index("year").loc[2022, c],
    "change_pp": round(lip.set_index("year").loc[2022, c] - lip.set_index("year").loc[2007, c], 1)}
    for c in ["dyslipidemia_1", "high_LDL", "hypertriglyceridemia", "low_HDL_1"]])
lip_chg.to_csv(RES / "lipid_component_change_2007_2022.csv", index=False, encoding="utf-8-sig")


# =========================================================================
# 그림
# =========================================================================
def end_label(ax, x, y, text, color_dot, dy=0):
    ax.annotate(text, (x, y), xytext=(8, dy), textcoords="offset points",
                va="center", fontsize=9, color=TEXT)


def draw_lines(ax, ind, sexes, years_slice, label_offsets=None):
    label_offsets = label_offsets or {}
    for sex in sexes:
        s = series(ind, sex).loc[years_slice]
        final, prov = s.loc[:2024], s.loc[2024:]
        ax.plot(final.index, final.values, color=COLOR[sex], lw=2, marker="o", ms=4.5,
                mec="white", mew=1, label=sex, zorder=3)
        if 2025 in s.index:
            ax.plot(prov.index, prov.values, color=COLOR[sex], lw=2, ls=(0, (3, 2)), zorder=3)
            ax.plot([2025], [s[2025]], marker="o", ms=6, mfc="white", mec=COLOR[sex], mew=1.8, zorder=4)
        end_label(ax, s.index[-1], s.iloc[-1], f"{sex} {s.iloc[-1]:.1f}%", COLOR[sex],
                  label_offsets.get(sex, 0))


# --- 그림 1: 비만 유병률 장기추이 ---
fig, ax = plt.subplots(figsize=(9, 4.8))
draw_lines(ax, "obesity", ["남자", "전체", "여자"], slice(1998, 2025))
ax.set_xlim(1997, 2028.5)
ax.set_ylim(15, 55)
ax.set_ylabel("유병률 (%)")
ax.axvspan(2019.6, 2022.4, color="#f3f3f3", zorder=0)
ax.text(2021, 16.5, "코로나19 유행기", ha="center", fontsize=8, color=TEXT2)
ax.set_title("성인(19세 이상) 비만 유병률 추이, 1998–2025", loc="left", fontsize=13, color=TEXT, pad=22)
ax.text(0, 1.02, "체질량지수 25 kg/㎡ 이상, 2005년 추계인구 연령표준화 · 2025년(점선·빈 원)은 잠정치",
        transform=ax.transAxes, fontsize=8.5, color=TEXT2)
ax.legend(loc="upper left", frameon=False, ncol=3, fontsize=9)
fig.text(0.01, 0.01, "자료: 질병관리청 국민건강영양조사(2024 국민건강통계, 2025년 결과 발표)",
         fontsize=7.5, color=TEXT2)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(FIG / "fig1_obesity_trend_1998_2025.png")
plt.close(fig)

# --- 그림 2: 비만 vs 고콜레스테롤혈증 10년 추이 (같은 y축, 두 패널) ---
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
for ax, ind, title, offs in [
    (axes[0], "obesity", "비만 유병률", {}),
    (axes[1], "hypercholesterolemia", "고콜레스테롤혈증 유병률", {"남자": 5, "여자": -6, "전체": -1}),
]:
    draw_lines(ax, ind, ["남자", "전체", "여자"], slice(2016, 2025), offs)
    ax.set_title(title, loc="left", fontsize=11.5, color=TEXT)
    ax.set_xlim(2015.5, 2027.6)
    ax.set_xticks(range(2016, 2026, 1))
    ax.set_xticklabels([f"'{y % 100:02d}" for y in range(2016, 2026)])
    ax.axvspan(2019.6, 2022.4, color="#f3f3f3", zorder=0)
axes[0].set_ylim(0, 55)
axes[0].set_ylabel("유병률 (%)")
axes[0].legend(loc="lower left", frameon=False, ncol=3, fontsize=9)
fig.suptitle("비만과 고콜레스테롤혈증의 동반 상승, 2016–2025 (19세 이상, 연령표준화)",
             x=0.01, ha="left", fontsize=13, color=TEXT)
fig.text(0.01, 0.01, "고콜레스테롤혈증: 8시간 이상 공복 시 총콜레스테롤 ≥240 mg/dL 또는 콜레스테롤강하제 복용 · "
         "회색 띠: 코로나19 유행기 · 2025년 잠정치 · 자료: 질병관리청 국민건강영양조사",
         fontsize=7.5, color=TEXT2)
fig.tight_layout(rect=(0, 0.04, 1, 0.97))
fig.savefig(FIG / "fig2_obesity_vs_hyperchol_2016_2025.png")
plt.close(fig)

# --- 그림 3: 성·연령별 10년 변화량 (%p) ---
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharex=True)
yy = np.arange(len(ages))
h = 0.36
for ax, sex in zip(axes, ["남자", "여자"]):
    d = age_chg[age_chg.sex == sex].set_index("age_group").loc[ages]
    b1 = ax.barh(yy - h / 2 - 0.01, d.obesity_change_pp, height=h, color=C_OB, label="비만", zorder=3)
    b2 = ax.barh(yy + h / 2 + 0.01, d.hyperchol_change_pp, height=h, color=C_HC, label="고콜레스테롤혈증", zorder=3)
    for bars in (b1, b2):
        for bar in bars:
            v = bar.get_width()
            ax.annotate(f"{v:+.1f}", (v, bar.get_y() + bar.get_height() / 2),
                        xytext=(4 if v >= 0 else -4, 0), textcoords="offset points",
                        ha="left" if v >= 0 else "right", va="center", fontsize=8, color=TEXT)
    ax.axvline(0, color="#9c9c9c", lw=1, zorder=2)
    ax.set_yticks(yy)
    ax.set_yticklabels([a.replace("70+", "70세+") for a in ages])
    ax.invert_yaxis()
    ax.set_title(sex, loc="left", fontsize=11.5, color=TEXT)
    ax.grid(axis="y", visible=False)
axes[0].set_xlim(-12, 35)
axes[0].set_xlabel("2016→2025 변화 (%p)")
axes[1].set_xlabel("2016→2025 변화 (%p)")
axes[0].legend(loc="upper right", frameon=False, fontsize=9)
fig.suptitle("연령대별 10년 변화: 남자 30·50대 비만, 50대 이상 고콜레스테롤혈증 급증",
             x=0.01, ha="left", fontsize=13, color=TEXT)
fig.text(0.01, 0.01, "연령별 값은 연령표준화하지 않은 조율 · 2025년 잠정치 · 표본 변동이 커 단년 비교는 해석 주의 · "
         "자료: 질병관리청 2025년 국민건강영양조사 결과", fontsize=7.5, color=TEXT2)
fig.tight_layout(rect=(0, 0.04, 1, 0.97))
fig.savefig(FIG / "fig3_change_by_sex_age_2016_2025.png")
plt.close(fig)

# --- 그림 4: 비만도별 이상지질혈증 동반율 (학회 분석) ---
d = byob[byob.edition == "DFS2024"]
fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True,
                         gridspec_kw={"width_ratios": [4, 2.3]})
for ax, gt, title in [(axes[0], "BMI", "체질량지수(kg/㎡)"), (axes[1], "허리둘레", "복부비만")]:
    g = d[d.group_type == gt]
    labels = [s.replace("(", "\n(") for s in g.group]
    bars = ax.bar(range(len(g)), g.dyslipidemia_prevalence_pct, width=0.6, color=C_OB, zorder=3)
    for bar, v in zip(bars, g.dyslipidemia_prevalence_pct):
        ax.annotate(f"{v:.1f}%", (bar.get_x() + bar.get_width() / 2, v), xytext=(0, 4),
                    textcoords="offset points", ha="center", fontsize=9, color=TEXT)
    ax.set_xticks(range(len(g)))
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_title(title, loc="left", fontsize=11.5, color=TEXT)
    ax.grid(axis="x", visible=False)
axes[0].set_ylim(0, 70)
axes[0].set_ylabel("이상지질혈증 유병률 (%)")
fig.suptitle("비만할수록 이상지질혈증 동반율이 높다 (20세 이상, 2016–2022 통합)",
             x=0.01, ha="left", fontsize=13, color=TEXT)
fig.text(0.01, 0.01, "이상지질혈증: LDL ≥160 또는 TG ≥200 또는 HDL <40 mg/dL 또는 지질강하제 복용 · "
         "자료: 한국지질·동맥경화학회 Dyslipidemia Fact Sheet 2024(국민건강영양조사 원자료 분석)",
         fontsize=7.5, color=TEXT2)
fig.tight_layout(rect=(0, 0.04, 1, 0.97))
fig.savefig(FIG / "fig4_dyslipidemia_by_obesity.png")
plt.close(fig)

# ---- 콘솔 요약 ----
pd.set_option("display.width", 200)
print(changes.to_string(index=False))
print()
print(period_means.to_string(index=False))
print()
print(corr.to_string(index=False))
print()
print(age_chg.to_string(index=False))
print()
print(pd.read_csv(RES / "dyslipidemia_obesity_ratio.csv").to_string(index=False))
print(lip_chg.to_string(index=False))
