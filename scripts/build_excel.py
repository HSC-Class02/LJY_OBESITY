"""
data/*.csv → excel/LJY_OBESITY_statistics.xlsx (엑셀 통합문서)

- 공표값(옮겨 적은 값)은 파란 글씨, 엑셀 수식은 검은 글씨, 다른 시트 참조는 초록 글씨
- 변화량·격차·평균·상관계수·기울기는 모두 엑셀 수식이라 값을 고치면 자동 재계산됨

실행: python scripts/build_excel.py
"""
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.comments import Comment
from openpyxl.chart import ScatterChart, BarChart, Reference, Series

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "excel"
OUT.mkdir(exist_ok=True)
XLSX = OUT / "LJY_OBESITY_statistics.xlsx"

FONT = "맑은 고딕"
BLUE, BLACK, GREEN, GRAY = "0000FF", "000000", "008000", "666666"
HEAD_FILL = PatternFill("solid", fgColor="EEF3FB")
PROV_FILL = PatternFill("solid", fgColor="FFF6DD")
CV_FILL = PatternFill("solid", fgColor="F2F2F2")
thin = Side(style="thin", color="D0D0D0")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
NUM, DIFF = "0.0", "+0.0;-0.0;0.0"
SERIES_COLORS = ["257DE0", "F47230", "00B894"]


def f(color=BLACK, bold=False, size=10, italic=False):
    return Font(name=FONT, color=color, bold=bold, size=size, italic=italic)


def put(ws, ref, value, color=BLACK, bold=False, fmt=None, fill=None, align=None, size=10):
    c = ws[ref]
    c.value = value
    c.font = f(color, bold, size)
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    c.alignment = align or Alignment(horizontal="center", vertical="center", wrap_text=False)
    c.border = BOX
    return c


def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = f(bold=True, size=14)
    if sub:
        ws["A2"] = sub
        ws["A2"].font = f(GRAY, size=9)


def widths(ws, w):
    for i, x in enumerate(w, 1):
        ws.column_dimensions[L(i)].width = x


long = pd.read_csv(DATA / "kdca_knhanes_prevalence_long.csv", encoding="utf-8-sig")
lip = pd.read_csv(DATA / "ksola_lipid_abnormality_trend_2007_2022.csv", encoding="utf-8-sig")
byob = pd.read_csv(DATA / "ksola_dyslipidemia_by_obesity.csv", encoding="utf-8-sig")
src = pd.read_csv(DATA / "sources.csv", encoding="utf-8-sig")

SEXES = ["전체", "남자", "여자"]
AGES = ["19-29", "30-39", "40-49", "50-59", "60-69", "70+"]
Y10 = list(range(2016, 2026))


def val(ind, year, sex, age="19+"):
    d = long[(long.indicator == ind) & (long.year == year) & (long.sex == sex) & (long.age_group == age)]
    return None if d.empty else float(d.prevalence_pct.iloc[0])


def cvflag(ind, year, sex, age):
    d = long[(long.indicator == ind) & (long.year == year) & (long.sex == sex) & (long.age_group == age)]
    return (not d.empty) and d.cv_flag.fillna("").iloc[0] == "*"


wb = Workbook()

# ===================================================================== 연도별추이
ws = wb.active
ws.title = "연도별추이"
title(ws, "비만·고콜레스테롤혈증 유병률 연도별 추이 (19세 이상, 연령표준화, %)",
      "자료: 질병관리청 국민건강영양조사 · 2025년(노란 칸)은 잠정치 · 파란 글씨=공표값, 검은 글씨=수식")
hdr = ["연도", "비만 전체", "비만 남자", "비만 여자", "고콜레스테롤혈증 전체", "고콜 남자", "고콜 여자",
       "비만 남녀격차(%p)", "비만 전기 대비(%p)", "고콜 전년 대비(%p)"]
for j, h in enumerate(hdr, 1):
    put(ws, f"{L(j)}4", h, bold=True, fill=HEAD_FILL, align=Alignment(horizontal="center", vertical="center", wrap_text=True))
ws.row_dimensions[4].height = 32
years = sorted(long[(long.indicator == "obesity") & (long.age_group == "19+")].year.unique())
r0 = 5
for i, y in enumerate(years):
    r = r0 + i
    prov = y == 2025
    fill = PROV_FILL if prov else None
    put(ws, f"A{r}", int(y), bold=True, fill=fill)
    for j, sex in enumerate(SEXES):
        put(ws, f"{L(2 + j)}{r}", val("obesity", y, sex), BLUE, fmt=NUM, fill=fill)
        v = val("hypercholesterolemia", y, sex)
        if v is not None:
            put(ws, f"{L(5 + j)}{r}", v, BLUE, fmt=NUM, fill=fill)
        else:
            put(ws, f"{L(5 + j)}{r}", None, fill=fill)
    put(ws, f"H{r}", f"=C{r}-D{r}", fmt=DIFF, fill=fill)
    put(ws, f"I{r}", None if i == 0 else f"=B{r}-B{r-1}", fmt=DIFF, fill=fill)
    put(ws, f"J{r}", f'=IF(OR(E{r}="",E{r-1}=""),"",E{r}-E{r-1})' if i > 0 else None, fmt=DIFF, fill=fill)
last = r0 + len(years) - 1
row_of = {int(y): r0 + i for i, y in enumerate(years)}
ws[f"A{last + 1}"] = "※ 비만은 1998·2001·2005년 이후 매년 조사 → '전기 대비'는 직전 조사연도와의 차이"
ws[f"A{last + 1}"].font = f(GRAY, size=9)

# 요약 지표(수식)
s = last + 3
ws[f"A{s}"] = "구간 요약 (수식)"
ws[f"A{s}"].font = f(bold=True, size=11)
summ_hdr = ["지표", "시작연도", "시작값", "끝연도", "끝값", "변화(%p)", "상대변화(%)", "연평균 기울기(%p/년)"]
for j, h in enumerate(summ_hdr, 1):
    put(ws, f"{L(j)}{s+1}", h, bold=True, fill=HEAD_FILL)
items = [("비만 전체", "B", 1998, 2024), ("비만 남자", "C", 1998, 2024), ("비만 여자", "D", 1998, 2024),
         ("비만 전체", "B", 2016, 2025), ("비만 남자", "C", 2016, 2025), ("비만 여자", "D", 2016, 2025),
         ("고콜레스테롤혈증 전체", "E", 2016, 2025), ("고콜레스테롤혈증 남자", "F", 2016, 2025),
         ("고콜레스테롤혈증 여자", "G", 2016, 2025)]
for k, (name, col, a, b) in enumerate(items):
    r = s + 2 + k
    ra, rb = row_of[a], row_of[b]
    put(ws, f"A{r}", name, align=Alignment(horizontal="left"))
    put(ws, f"B{r}", a)
    put(ws, f"C{r}", f"={col}{ra}", fmt=NUM)
    put(ws, f"D{r}", b)
    put(ws, f"E{r}", f"={col}{rb}", fmt=NUM)
    put(ws, f"F{r}", f"=E{r}-C{r}", fmt=DIFF)
    put(ws, f"G{r}", f"=(E{r}-C{r})/C{r}*100", fmt=DIFF)
    put(ws, f"H{r}", f"=SLOPE({col}{ra}:{col}{rb},$A${ra}:$A${rb})", fmt="0.00")
summ_end = s + 2 + len(items) - 1

# 코로나 전·중·후 평균
p = summ_end + 2
ws[f"A{p}"] = "코로나19 전·중·후 평균 (수식)"
ws[f"A{p}"].font = f(bold=True, size=11)
for j, h in enumerate(["지표", "이전 2016–2019", "유행기 2020–2022", "이후 2023–2025"], 1):
    put(ws, f"{L(j)}{p+1}", h, bold=True, fill=HEAD_FILL)
for k, (name, col) in enumerate([("비만 전체", "B"), ("비만 남자", "C"), ("비만 여자", "D"),
                                 ("고콜 전체", "E"), ("고콜 남자", "F"), ("고콜 여자", "G")]):
    r = p + 2 + k
    put(ws, f"A{r}", name, align=Alignment(horizontal="left"))
    put(ws, f"B{r}", f"=AVERAGE({col}{row_of[2016]}:{col}{row_of[2019]})", fmt=NUM)
    put(ws, f"C{r}", f"=AVERAGE({col}{row_of[2020]}:{col}{row_of[2022]})", fmt=NUM)
    put(ws, f"D{r}", f"=AVERAGE({col}{row_of[2023]}:{col}{row_of[2025]})", fmt=NUM)
widths(ws, [22, 11, 11, 11, 13, 11, 11, 13, 13, 13])
ws.freeze_panes = "B5"


def scatter(title_txt, xref, ycols, names, ws_src, y_min, y_max, x_min, x_max, anchor, target):
    ch = ScatterChart()
    ch.title = title_txt
    ch.style = 2
    ch.height, ch.width = 8.5, 17
    ch.x_axis.title = "연도"
    ch.y_axis.title = "유병률(%)"
    ch.x_axis.scaling.min, ch.x_axis.scaling.max = x_min, x_max
    ch.y_axis.scaling.min, ch.y_axis.scaling.max = y_min, y_max
    ch.x_axis.majorUnit = 5 if x_max - x_min > 12 else 1
    ch.x_axis.number_format = "0"
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.roundedCorners = False
    ch.legend.position = "b"
    ch.legend.overlay = False
    for col, nm, color in zip(ycols, names, SERIES_COLORS):
        yref = Reference(ws_src, min_col=col, min_row=xref[1], max_row=xref[2])
        xr = Reference(ws_src, min_col=1, min_row=xref[1], max_row=xref[2])
        sr = Series(yref, xr, title=nm)
        sr.marker.symbol = "circle"
        sr.marker.size = 5
        sr.marker.graphicalProperties.solidFill = color
        sr.marker.graphicalProperties.line.solidFill = color
        sr.graphicalProperties.line.solidFill = color
        sr.graphicalProperties.line.width = 22000
        sr.smooth = False
        ch.series.append(sr)
    target.add_chart(ch, anchor)


scatter("비만 유병률 1998–2025", (1, r0, last), [2, 3, 4], ["전체", "남자", "여자"], ws, 15, 55, 1996, 2026, "L4", ws)
scatter("고콜레스테롤혈증 유병률 2016–2025", (1, row_of[2016], last), [5, 6, 7], ["전체", "남자", "여자"],
        ws, 0, 35, 2015, 2026, "L22", ws)


# ===================================================================== 성·연령 표
def age_sheet(name, ind, heading, note):
    w = wb.create_sheet(name)
    title(w, heading, note)
    row = 4
    anchors = {}
    for sex in SEXES:
        w[f"A{row}"] = f"■ {sex}"
        w[f"A{row}"].font = f(bold=True, size=11)
        row += 1
        hd = ["연령"] + [str(y) for y in Y10] + ["10년 변화 ('25-'16)", "전년 대비 ('25-'24)"]
        for j, h in enumerate(hd, 1):
            put(w, f"{L(j)}{row}", h, bold=True, fill=PROV_FILL if h == "2025" else HEAD_FILL,
                align=Alignment(horizontal="center", vertical="center", wrap_text=True))
        w.row_dimensions[row].height = 30
        row += 1
        rows = ["19+"] + AGES
        for age in rows:
            put(w, f"A{row}", "전체(표준화)" if age == "19+" else age.replace("70+", "70세 이상"), bold=age == "19+")
            for j, y in enumerate(Y10):
                v = val(ind, y, sex, age)
                c = put(w, f"{L(2 + j)}{row}", v, BLUE, fmt=NUM, fill=PROV_FILL if y == 2025 else None)
                if cvflag(ind, y, sex, age):
                    c.fill = CV_FILL
                    c.number_format = '0.0"*"'
            put(w, f"L{row}", f"=K{row}-B{row}", fmt=DIFF)
            put(w, f"M{row}", f"=K{row}-J{row}", fmt=DIFF)
            anchors[(sex, age)] = row
            row += 1
        row += 1
    w[f"A{row}"] = ("※ 연령대별 값은 연령표준화하지 않은 조율. 회색 칸·* = 변동계수 25–50%(해석 주의). "
                    "노란 열 = 2025년 잠정치.")
    w[f"A{row}"].font = f(GRAY, size=9)
    widths(w, [14] + [8] * 10 + [12, 12])
    w.freeze_panes = "B4"
    return w, anchors


ws_ob, ob_rows = age_sheet("비만_성연령", "obesity", "비만 유병률 성·연령별 (19세 이상, %)",
                           "자료: 질병관리청 「2025년 국민건강영양조사」 결과 별첨 · 정의: 체질량지수 ≥25 kg/㎡")
ws_hc, hc_rows = age_sheet("고콜_성연령", "hypercholesterolemia", "고콜레스테롤혈증 유병률 성·연령별 (19세 이상, %)",
                           "자료: 질병관리청 「2025년 국민건강영양조사」 결과 별첨 · 정의: 8시간 이상 공복 시 총콜레스테롤 ≥240 mg/dL 또는 콜레스테롤강하제 복용")

# ===================================================================== 10년 변화 비교
ws = wb.create_sheet("10년변화_비교")
title(ws, "성·연령별 10년 변화 비교: 비만 vs 고콜레스테롤혈증 (2016→2025, %p)",
      "초록 글씨 = 다른 시트 값을 가져온 수식 · '동반 증가' = 두 지표 모두 +5%p 이상")
hd = ["성별", "연령", "비만 2016", "비만 2025", "비만 변화", "고콜 2016", "고콜 2025", "고콜 변화", "동반 증가"]
for j, h in enumerate(hd, 1):
    put(ws, f"{L(j)}4", h, bold=True, fill=HEAD_FILL)
r = 5
for sex in SEXES:
    for age in ["19+"] + AGES:
        ro, rh = ob_rows[(sex, age)], hc_rows[(sex, age)]
        put(ws, f"A{r}", sex)
        put(ws, f"B{r}", "전체(표준화)" if age == "19+" else age.replace("70+", "70세 이상"))
        put(ws, f"C{r}", f"='비만_성연령'!B{ro}", GREEN, fmt=NUM)
        put(ws, f"D{r}", f"='비만_성연령'!K{ro}", GREEN, fmt=NUM)
        put(ws, f"E{r}", f"=D{r}-C{r}", fmt=DIFF)
        put(ws, f"F{r}", f"='고콜_성연령'!B{rh}", GREEN, fmt=NUM)
        put(ws, f"G{r}", f"='고콜_성연령'!K{rh}", GREEN, fmt=NUM)
        put(ws, f"H{r}", f"=G{r}-F{r}", fmt=DIFF)
        put(ws, f"I{r}", f'=IF(AND(E{r}>=5,H{r}>=5),"●","")')
        r += 1
widths(ws, [8, 14, 10, 10, 10, 10, 10, 10, 10])
ws.freeze_panes = "C5"

# ===================================================================== 동반추이_상관
ws = wb.create_sheet("동반추이_상관")
title(ws, "비만율과 고콜레스테롤혈증의 동반 추이 (2016–2025, 연도별 집계값)",
      "수준 상관 + 전년 대비 변화량(1차 차분) 상관 · 생태학적 상관이므로 개인 수준 인과관계로 해석하지 않음")
hd = ["연도", "비만 전체", "고콜 전체", "비만 남자", "고콜 남자", "비만 여자", "고콜 여자",
      "Δ비만 전체", "Δ고콜 전체", "Δ비만 남자", "Δ고콜 남자", "Δ비만 여자", "Δ고콜 여자"]
for j, h in enumerate(hd, 1):
    put(ws, f"{L(j)}4", h, bold=True, fill=HEAD_FILL)
src_cols = {"비만 전체": "B", "고콜 전체": "E", "비만 남자": "C", "고콜 남자": "F", "비만 여자": "D", "고콜 여자": "G"}
for i, y in enumerate(Y10):
    r = 5 + i
    put(ws, f"A{r}", y, fill=PROV_FILL if y == 2025 else None)
    for j, key in enumerate(["비만 전체", "고콜 전체", "비만 남자", "고콜 남자", "비만 여자", "고콜 여자"]):
        put(ws, f"{L(2 + j)}{r}", f"='연도별추이'!{src_cols[key]}{row_of[y]}", GREEN, fmt=NUM)
        put(ws, f"{L(8 + j)}{r}", None if i == 0 else f"={L(2 + j)}{r}-{L(2 + j)}{r-1}", fmt=DIFF)
e = 5 + len(Y10) - 1
q = e + 2
for j, h in enumerate(["구분", "수준 상관 r", "변화량 상관 r", "n(연도)"], 1):
    put(ws, f"{L(j)}{q}", h, bold=True, fill=HEAD_FILL)
for k, (nm, a, b, da, db) in enumerate([("전체", "B", "C", "H", "I"), ("남자", "D", "E", "J", "K"),
                                         ("여자", "F", "G", "L", "M")]):
    r = q + 1 + k
    put(ws, f"A{r}", nm)
    put(ws, f"B{r}", f"=CORREL({a}5:{a}{e},{b}5:{b}{e})", fmt="0.00")
    put(ws, f"C{r}", f"=CORREL({da}6:{da}{e},{db}6:{db}{e})", fmt="0.00")
    put(ws, f"D{r}", f"=COUNT({a}5:{a}{e})")
widths(ws, [10] + [11] * 12)
CORR_MALE_ROW = q + 2  # 전체=q+1, 남자=q+2, 여자=q+3

# ===================================================================== 학회: 지질이상 세부
ws = wb.create_sheet("지질이상_세부(학회)")
title(ws, "지질이상 세부 유병률 추이 (20세 이상, 2005년 추계인구 연령표준화, %)",
      "자료: 한국지질·동맥경화학회 Dyslipidemia Fact Sheet 2024 (국민건강영양조사 원자료 분석) · 질병관리청 공식 통계와 정의·연령이 다름")
cols = ["dyslipidemia_1", "dyslipidemia_2", "high_LDL", "hypertriglyceridemia", "low_HDL_1", "low_HDL_2"]
names = ["이상지질혈증①", "이상지질혈증②", "고LDL콜레스테롤혈증", "고중성지방혈증", "저HDL①(<40)", "저HDL②(여<50)"]
for j, h in enumerate(["연도"] + names, 1):
    put(ws, f"{L(j)}4", h, bold=True, fill=HEAD_FILL, align=Alignment(horizontal="center", vertical="center", wrap_text=True))
ws.row_dimensions[4].height = 30
for i, rowv in lip.iterrows():
    r = 5 + i
    put(ws, f"A{r}", int(rowv.year))
    for j, c in enumerate(cols):
        put(ws, f"{L(2 + j)}{r}", float(rowv[c]), BLUE, fmt=NUM)
e = 5 + len(lip) - 1
put(ws, f"A{e+1}", "2007→2022 변화", bold=True, fill=HEAD_FILL)
put(ws, f"A{e+2}", "배수(2022/2007)", bold=True, fill=HEAD_FILL)
for j in range(len(cols)):
    cl = L(2 + j)
    put(ws, f"{cl}{e+1}", f"={cl}{e}-{cl}5", fmt=DIFF)
    put(ws, f"{cl}{e+2}", f"={cl}{e}/{cl}5", fmt='0.00"배"')
notes = ["이상지질혈증① = 고LDL(≥160 mg/dL 또는 지질강하제) 또는 고TG(≥200) 또는 저HDL(<40, 남녀 공통)",
         "이상지질혈증② = ①과 같되 여자 저HDL 기준 <50 mg/dL",
         "고중성지방혈증 2007–2020은 팩트시트 2022판과 2024판 값이 일치함(교차확인). 2022년 저HDL 급감은 검사기관 변경 영향 가능성(추정)."]
for k, t in enumerate(notes):
    ws[f"A{e+4+k}"] = "※ " + t
    ws[f"A{e+4+k}"].font = f(GRAY, size=9)
widths(ws, [16, 13, 13, 15, 13, 13, 13])

# ===================================================================== 학회: 비만도별 동반율
ws = wb.create_sheet("비만도별_동반율(학회)")
title(ws, "비만도·복부비만별 이상지질혈증 동반율 (20세 이상, 여러 해 통합, %)",
      "자료: 한국지질·동맥경화학회 이상지질혈증 팩트시트 2022(2016–2020), 2024(2016–2022) · 정의: LDL≥160 또는 TG≥200 또는 HDL<40 또는 지질강하제")
groups = list(dict.fromkeys(byob.group))
for j, h in enumerate(["구분", "팩트시트 2022 (2016–2020)", "팩트시트 2024 (2016–2022)", "판 간 차이(%p)"], 1):
    put(ws, f"{L(j)}4", h, bold=True, fill=HEAD_FILL, align=Alignment(horizontal="center", vertical="center", wrap_text=True))
ws.row_dimensions[4].height = 30
grow = {}
for i, g in enumerate(groups):
    r = 5 + i
    grow[g] = r
    put(ws, f"A{r}", g, align=Alignment(horizontal="left"))
    for j, ed in enumerate(["DFS2022", "DFS2024"]):
        v = byob[(byob.edition == ed) & (byob.group == g)].dyslipidemia_prevalence_pct.iloc[0]
        put(ws, f"{L(2 + j)}{r}", float(v), BLUE, fmt=NUM)
    put(ws, f"D{r}", f"=C{r}-B{r}", fmt=DIFF)
e = 5 + len(groups) - 1
q = e + 2
for j, h in enumerate(["비교", "팩트시트 2022", "팩트시트 2024"], 1):
    put(ws, f"{L(j)}{q}", h, bold=True, fill=HEAD_FILL)
cmp_rows = [("비만 ÷ 정상 (배)", "비만(≥25)", "정상(18.5-22.9)", "ratio"),
            ("비만 − 정상 (%p)", "비만(≥25)", "정상(18.5-22.9)", "diff"),
            ("복부비만 ÷ 없음 (배)", "복부비만(남≥90cm, 여≥85cm)", "복부비만 없음", "ratio")]
for k, (nm, a, b, kind) in enumerate(cmp_rows):
    r = q + 1 + k
    put(ws, f"A{r}", nm, align=Alignment(horizontal="left"))
    for cl in ("B", "C"):
        if kind == "ratio":
            put(ws, f"{cl}{r}", f"={cl}{grow[a]}/{cl}{grow[b]}", fmt='0.00"배"')
        else:
            put(ws, f"{cl}{r}", f"={cl}{grow[a]}-{cl}{grow[b]}", fmt=DIFF)
ws[f"A{q+5}"] = "※ 팩트시트 2026(2026.9.) 보도: 비만·복부비만이 있으면 10명 중 6명 이상 이상지질혈증 동반(정확한 수치는 보도에 없음)"
ws[f"A{q+5}"].font = f(GRAY, size=9)
widths(ws, [30, 16, 16, 13])

bar = BarChart()
bar.type = "col"
bar.title = "체질량지수별 이상지질혈증 동반율 (팩트시트 2024)"
bar.y_axis.title = "%"
bar.y_axis.scaling.min, bar.y_axis.scaling.max = 0, 70
bar.add_data(Reference(ws, min_col=3, min_row=4, max_row=4 + 4), titles_from_data=True)
bar.set_categories(Reference(ws, min_col=1, min_row=5, max_row=8))
bar.series[0].graphicalProperties.solidFill = SERIES_COLORS[0]
bar.series[0].graphicalProperties.line.solidFill = SERIES_COLORS[0]
bar.gapWidth = 60
bar.legend = None
bar.roundedCorners = False
bar.x_axis.delete = False
bar.y_axis.delete = False
bar.height, bar.width = 7.5, 14
ws.add_chart(bar, "F4")

# ===================================================================== 원자료 분석 결과
RAW = ROOT / "results" / "raw_lipid_by_obesity_year.csv"
if RAW.exists():
    rb = pd.read_csv(RAW, encoding="utf-8-sig")
    rj = pd.read_csv(ROOT / "results" / "raw_obesity_dyslipidemia_joint.csv", encoding="utf-8-sig")
    ws = wb.create_sheet("원자료_비만군동반율")
    title(ws, "원자료 직접 분석: 비만 여부별 이상지질혈증 유병률 (19세 이상, 2005년 추계인구 연령표준화, %)",
          "자료: 국민건강영양조사 2016–2024 원자료(복합표본 가중) · 파란 글씨 = 분석 결과값, 검은 글씨 = 수식 · "
          "정의: 8시간 이상 공복 시 LDL≥160(또는 약 복용)·TG≥200·HDL<40 중 1개 이상")
    hd = ["연도", "비만군", "비만 아닌 군", "전체 성인", "비만÷비만아님(배)", "격차(%p)",
          "남자 비만군", "여자 비만군", "비만+이상지질혈증 동시보유(조율)", "동시보유(표준화)"]
    for j, h in enumerate(hd, 1):
        put(ws, f"{L(j)}4", h, bold=True, fill=HEAD_FILL, align=Alignment(horizontal="center", vertical="center", wrap_text=True))
    ws.row_dimensions[4].height = 44

    def gv(y, grp, sex, ind="이상지질혈증", col="std"):
        return float(rb[(rb.year == y) & (rb.group == grp) & (rb.sex == sex) & (rb.indicator == ind)][col].iloc[0])

    yrs = sorted(rb.year.unique())
    for i, y in enumerate(yrs):
        r = 5 + i
        put(ws, f"A{r}", int(y))
        put(ws, f"B{r}", gv(y, "비만(BMI≥25)", "전체"), BLUE, fmt=NUM)
        put(ws, f"C{r}", gv(y, "비만 아님(BMI<25)", "전체"), BLUE, fmt=NUM)
        put(ws, f"D{r}", gv(y, "전체 성인", "전체"), BLUE, fmt=NUM)
        put(ws, f"E{r}", f"=B{r}/C{r}", fmt="0.00")
        put(ws, f"F{r}", f"=B{r}-C{r}", fmt=DIFF)
        put(ws, f"G{r}", gv(y, "비만(BMI≥25)", "남자"), BLUE, fmt=NUM)
        put(ws, f"H{r}", gv(y, "비만(BMI≥25)", "여자"), BLUE, fmt=NUM)
        jr = rj[(rj.year == y) & (rj.sex == "전체")].iloc[0]
        put(ws, f"I{r}", float(jr.crude), BLUE, fmt=NUM)
        put(ws, f"J{r}", float(jr["std"]), BLUE, fmt=NUM)
    e = 5 + len(yrs) - 1
    put(ws, f"A{e+1}", "2016→2024", bold=True, fill=HEAD_FILL)
    for cl in "BCDFGHIJ":
        put(ws, f"{cl}{e+1}", f"={cl}{e}-{cl}5", fmt=DIFF)
    put(ws, f"E{e+1}", f"=E{e}-E5", fmt="+0.00;-0.00")

    q = e + 3
    ws[f"A{q}"] = "지질이상 구성 비교 (연령표준화, %)"
    ws[f"A{q}"].font = f(bold=True, size=11)
    hd2 = ["지표", "비만군 2016", "비만군 2024", "비만군 변화", "비만아님 2016", "비만아님 2024", "2024 배수(비만÷비만아님)"]
    for j, h in enumerate(hd2, 1):
        put(ws, f"{L(j)}{q+1}", h, bold=True, fill=HEAD_FILL, align=Alignment(horizontal="center", vertical="center", wrap_text=True))
    ws.row_dimensions[q + 1].height = 30
    for k, ind in enumerate(["고LDL콜레스테롤혈증", "고중성지방혈증", "저HDL콜레스테롤혈증", "고콜레스테롤혈증"]):
        r = q + 2 + k
        put(ws, f"A{r}", ind, align=Alignment(horizontal="left"))
        put(ws, f"B{r}", gv(2016, "비만(BMI≥25)", "전체", ind), BLUE, fmt=NUM)
        put(ws, f"C{r}", gv(2024, "비만(BMI≥25)", "전체", ind), BLUE, fmt=NUM)
        put(ws, f"D{r}", f"=C{r}-B{r}", fmt=DIFF)
        put(ws, f"E{r}", gv(2016, "비만 아님(BMI<25)", "전체", ind), BLUE, fmt=NUM)
        put(ws, f"F{r}", gv(2024, "비만 아님(BMI<25)", "전체", ind), BLUE, fmt=NUM)
        put(ws, f"G{r}", f"=C{r}/F{r}", fmt='0.00"배"')
    ws[f"A{q+7}"] = ("※ 질병관리청 공표값과 대조: 연령별 324칸 0.0%p, 표준화 총계 54칸 최대 0.1%p 차이. "
                     "2022년 검사기관 변경 후 저HDL 급감은 검사 방식 영향 가능성. 원자료 재현: scripts/analyze_raw.py")
    ws[f"A{q+7}"].font = f(GRAY, size=9)
    widths(ws, [20, 11, 12, 11, 13, 11, 12, 12, 16, 13])

    ch = ScatterChart()
    ch.title = "이상지질혈증 동반율: 비만군 vs 비만 아닌 군"
    ch.style = 2
    ch.height, ch.width = 8, 16
    ch.x_axis.title, ch.y_axis.title = "연도", "%"
    ch.x_axis.scaling.min, ch.x_axis.scaling.max = 2015.5, 2024.5
    ch.y_axis.scaling.min, ch.y_axis.scaling.max = 0, 70
    ch.x_axis.majorUnit = 1
    ch.x_axis.number_format = "0"
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.roundedCorners = False
    ch.legend.position = "b"
    ch.legend.overlay = False
    for col, nm, color in [(2, "비만군", "F47230"), (3, "비만 아닌 군", "257DE0")]:
        sr = Series(Reference(ws, min_col=col, min_row=5, max_row=e), Reference(ws, min_col=1, min_row=5, max_row=e), title=nm)
        sr.marker.symbol = "circle"
        sr.marker.size = 5
        sr.marker.graphicalProperties.solidFill = color
        sr.marker.graphicalProperties.line.solidFill = color
        sr.graphicalProperties.line.solidFill = color
        sr.graphicalProperties.line.width = 22000
        ch.series.append(sr)
    ws.add_chart(ch, "L4")

# ===================================================================== 출처·정의
ws = wb.create_sheet("출처_정의")
title(ws, "자료 출처와 지표 정의")
put(ws, "A3", "source_id", bold=True, fill=HEAD_FILL)
put(ws, "B3", "자료", bold=True, fill=HEAD_FILL)
for i, rowv in src.iterrows():
    put(ws, f"A{4+i}", rowv.source_id, align=Alignment(horizontal="left"))
    put(ws, f"B{4+i}", rowv.description, align=Alignment(horizontal="left"))
links = [
    ("질병관리청 2025년 국민건강영양조사 결과 발표", "https://www.kdca.go.kr/bbs/kdca/42/312791/artclView.do"),
    ("  └ 별첨 주요결과(PDF)", "https://www.kdca.go.kr/bbs/kdca/42/310049/download.do"),
    ("e-나라지표 비만 유병률", "https://www.index.go.kr/unify/idx-info.do?idxCd=2705"),
    ("e-나라지표 만성질환 현황", "https://www.index.go.kr/unify/idx-info.do?idxCd=1438"),
    ("한국지질·동맥경화학회 Fact Sheet 2024", "https://www.lipid.or.kr/eng/pub/images/Fact_Sheet_2024.pdf"),
    ("한국지질·동맥경화학회 팩트시트 2022", "https://lipid.or.kr/uploaded/board/factsheet/16670_1663226913.pdf"),
    ("국민건강영양조사 누리집", "https://knhanes.kdca.go.kr"),
]
r = 5 + len(src)
ws[f"A{r}"] = "링크"
ws[f"A{r}"].font = f(bold=True, size=11)
for k, (nm, url) in enumerate(links):
    put(ws, f"A{r+1+k}", nm, align=Alignment(horizontal="left"))
    c = put(ws, f"B{r+1+k}", url, color="1155CC", align=Alignment(horizontal="left"))
    c.hyperlink = url
r = r + len(links) + 3
ws[f"A{r}"] = "지표 정의"
ws[f"A{r}"].font = f(bold=True, size=11)
defs = [
    ("비만", "체질량지수(kg/㎡) ≥ 25"),
    ("고콜레스테롤혈증", "8시간 이상 공복자 중 총콜레스테롤 ≥ 240 mg/dL 또는 콜레스테롤강하제 복용"),
    ("고중성지방혈증", "중성지방 ≥ 200 mg/dL"),
    ("이상지질혈증(학회①)", "LDL ≥160 또는 지질강하제 / TG ≥200 / HDL <40 mg/dL 중 1개 이상"),
    ("복부비만", "허리둘레 남 ≥90 cm, 여 ≥85 cm"),
    ("연령표준화", "2005년 추계인구 연령구조로 보정 — 연도 간 비교는 이 값으로"),
    ("조율", "연령표준화하지 않은 값(연령대별 표)"),
    ("색 구분", "파란 글씨 = 공표값(옮겨 적음) · 검은 글씨 = 수식 · 초록 글씨 = 다른 시트 참조 · 노란 칸 = 2025년 잠정치 · 회색 칸/* = 변동계수 25–50%"),
]
for k, (a, b) in enumerate(defs):
    put(ws, f"A{r+1+k}", a, bold=True, align=Alignment(horizontal="left"))
    put(ws, f"B{r+1+k}", b, align=Alignment(horizontal="left", wrap_text=True))
widths(ws, [30, 110])

# ===================================================================== 요약 (첫 시트)
ws = wb.create_sheet("요약", 0)
title(ws, "성인 비만율 변화와 이상지질혈증 동반 추이 — 통계 요약",
      "작성: 이재영(간호학과) · 자료 기준 2026-11-30 · 모든 숫자는 다른 시트를 참조하는 수식")
hd = ["항목", "값", "단위", "설명"]
for j, h in enumerate(hd, 1):
    put(ws, f"{L(j)}4", h, bold=True, fill=HEAD_FILL)
yr = "'연도별추이'!"
oc = "'동반추이_상관'!"
kv = [
    ("비만 유병률 1998 (전체)", f"={yr}B{row_of[1998]}", "%", "19세 이상, 연령표준화"),
    ("비만 유병률 2024 (전체)", f"={yr}B{row_of[2024]}", "%", "확정치"),
    ("비만 유병률 2025 (전체, 잠정)", f"={yr}B{row_of[2025]}", "%", "잠정치"),
    ("비만 남자 1998 → 2024 배수", f"={yr}C{row_of[2024]}/{yr}C{row_of[1998]}", "배", "증가는 거의 남자에서"),
    ("비만 남녀격차 2025", f"={yr}H{row_of[2025]}", "%p", "1998년엔 여자가 더 높았음"),
    ("고콜레스테롤혈증 2016 (전체)", f"={yr}E{row_of[2016]}", "%", "19세 이상, 연령표준화"),
    ("고콜레스테롤혈증 2025 (전체, 잠정)", f"={yr}E{row_of[2025]}", "%", ""),
    ("고콜레스테롤혈증 10년 상대증가", f"=({yr}E{row_of[2025]}-{yr}E{row_of[2016]})/{yr}E{row_of[2016]}*100", "%", "비만(+13.5%)보다 가파름"),
    ("비만–고콜 연도별 상관 (남자)", f"={oc}B{CORR_MALE_ROW}", "r", "2016–2025, 수준 상관"),
    ("비만군 이상지질혈증 동반율", "='비만도별_동반율(학회)'!C8", "%", "BMI≥25, 학회 2016–2022 통합"),
    ("정상체중군 동반율", "='비만도별_동반율(학회)'!C6", "%", "BMI 18.5–22.9"),
    ("비만 ÷ 정상 배수", "='비만도별_동반율(학회)'!C13", "배", ""),
]
for k, (a, fx, unit, d) in enumerate(kv):
    r = 5 + k
    put(ws, f"A{r}", a, align=Alignment(horizontal="left"))
    fmt = "0.00" if unit in ("배", "r") else (DIFF if unit == "%p" else NUM)
    put(ws, f"B{r}", fx, GREEN, bold=True, fmt=fmt)
    put(ws, f"C{r}", unit)
    put(ws, f"D{r}", d, GRAY, align=Alignment(horizontal="left"))
r = 5 + len(kv) + 1
ws[f"A{r}"] = "시트 안내"
ws[f"A{r}"].font = f(bold=True, size=11)
guide = [("연도별추이", "비만 1998–2025, 고콜 2016–2025 + 구간요약·코로나 전후 평균 + 그래프"),
         ("비만_성연령 / 고콜_성연령", "성·연령별 2016–2025 표, 10년·전년 대비 변화(수식)"),
         ("10년변화_비교", "성·연령별 비만 vs 고콜 변화 나란히, 동반 증가(둘 다 +5%p↑) 표시"),
         ("동반추이_상관", "연도별 상관계수(CORREL), 변화량 상관"),
         ("지질이상_세부(학회)", "고LDL·고TG·저HDL 2007–2022 추이"),
         ("비만도별_동반율(학회)", "BMI·복부비만별 이상지질혈증 동반율, 배수"),
         ("원자료_비만군동반율", "원자료 직접 분석: 비만군 vs 비만 아닌 군 이상지질혈증 2016–2024, 지질이상 구성"),
         ("출처_정의", "자료 출처 링크, 지표 정의, 색 구분")]
for k, (a, b) in enumerate(guide):
    put(ws, f"A{r+1+k}", a, bold=True, align=Alignment(horizontal="left"))
    put(ws, f"B{r+1+k}", b, align=Alignment(horizontal="left"))
    ws.merge_cells(f"B{r+1+k}:D{r+1+k}")
r = r + len(guide) + 2
cav = ["2025년은 잠정치입니다.",
       "고콜레스테롤혈증 정의에 '약 복용'이 포함돼, 치료 증가도 유병률을 올립니다.",
       "연령대별 값은 조율이고 표본이 작아 해마다 출렁입니다. 여러 해 흐름으로 보세요.",
       "학회 자료(20세 이상)와 질병관리청 공식 통계(19세 이상)는 정의·연령이 달라 직접 비교하지 마세요."]
ws[f"A{r}"] = "해석 시 주의"
ws[f"A{r}"].font = f(bold=True, size=11)
for k, t in enumerate(cav):
    ws[f"A{r+1+k}"] = "· " + t
    ws[f"A{r+1+k}"].font = f(size=10)
widths(ws, [34, 12, 7, 60])

# 전체 시트 기본 폰트 보정
for sh in wb.worksheets:
    for row in sh.iter_rows():
        for c in row:
            if c.value is not None and (c.font is None or c.font.name != FONT):
                c.font = Font(name=FONT, size=c.font.size or 10, bold=c.font.bold, color=c.font.color)
    sh.sheet_view.showGridLines = False
    sh.page_setup.orientation = "landscape"
    sh.page_setup.paperSize = sh.PAPERSIZE_A4
    sh.sheet_properties.pageSetUpPr.fitToPage = True
    sh.page_setup.fitToWidth = 1
    sh.page_setup.fitToHeight = 0

wb.save(XLSX)
print("saved", XLSX)
