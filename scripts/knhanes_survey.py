"""
국민건강영양조사 복합표본 가중 유병률 계산 도구

- 가중치 wt_itvex(검진·설문 연관 가중치), 층 kstrata, 집락 psu 사용
- 표준오차: 테일러 선형화(Taylor linearization), 하위집단(domain) 추정 방식
  (하위집단 밖 사람도 표본설계에는 남겨 두고 기여도 0으로 처리)
"""
import numpy as np
import pandas as pd

AGE_BINS = [19, 30, 40, 50, 60, 70, 200]
AGE_LABELS = ["19-29", "30-39", "40-49", "50-59", "60-69", "70+"]


def age_group(age):
    return pd.cut(age, bins=AGE_BINS, right=False, labels=AGE_LABELS)


def weighted_prop(df, y, domain, w="wt_itvex", strata="kstrata", psu="psu"):
    """
    df     : 한 해(또는 여러 해 통합) 전체 표본 (설계 정보 유지용)
    y      : 0/1 결과 변수명 (결측 = 분석 제외)
    domain : 하위집단을 나타내는 bool Series (df와 같은 index)
    반환   : (p, se, n_unweighted)
    """
    wt = df[w].fillna(0).to_numpy(float)
    yy = df[y].to_numpy(float)
    d = (domain.to_numpy(bool)) & ~np.isnan(yy) & (wt > 0)
    n = int(d.sum())
    if n == 0:
        return np.nan, np.nan, 0
    wd = np.where(d, wt, 0.0)
    W = wd.sum()
    p = (wd * np.nan_to_num(yy)).sum() / W
    u = np.where(d, wt * (np.nan_to_num(yy) - p) / W, 0.0)
    tmp = pd.DataFrame({"h": df[strata].to_numpy(), "j": df[psu].to_numpy(), "u": u})
    tmp = tmp[df[w].fillna(0).to_numpy() > 0]
    psu_tot = tmp.groupby(["h", "j"], observed=True)["u"].sum().reset_index()
    var = 0.0
    for _, g in psu_tot.groupby("h"):
        nh = len(g)
        if nh < 2:
            continue
        var += nh / (nh - 1) * ((g["u"] - g["u"].mean()) ** 2).sum()
    return float(p), float(np.sqrt(var)), n
