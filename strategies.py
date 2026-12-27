"""Public StockView overlays. Supply your own candidate rows and adjusted data.
StockView 公开实验模块。输入为用户自行提供的候选和复权数据。
"""
import hashlib
import warnings
import math
from decimal import Decimal
import numpy as np
import pandas as pd
from scipy.special import ndtr
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, RBF, WhiteKernel
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.stattools import adfuller
from hmmlearn.hmm import GaussianHMM

QUARTERS = ("0331", "0630", "0930", "1231")

FLOW = [
    "R_revenue",
    "R_operating_cost",
    "R_op",
    "R_np",
    "R_np_atoopc",
    "R_financing_expenses",
    "R_interest_fee",
    "R_rad_cost_sum",
    "R_asset_impairment_loss",
    "R_credit_impairment_loss",
    "C_ncf_from_oa",
    "C_cash_received_of_sales_service",
    "C_cash_paid_for_assets",
]

def shift(period, offset):
    year, quarter = divmod(int(period[:4]) * 4 + QUARTERS.index(period[4:]) + offset, 4)
    return str(year) + QUARTERS[quarter]

def ratio(a, b):
    if a is not None and b is not None and b > 0:
        return a / b

def difference(a, b):
    if a is not None and b is not None:
        return float(Decimal(str(a)) - Decimal(str(b)))

def single(reports, period, key):
    current = reports.get(period, {}).get(key)
    if period.endswith("0331"):
        return current
    return difference(current, reports.get(shift(period, -1), {}).get(key))

def calculate(reports, period):
    now = reports[period]
    prior = reports.get(shift(period, -1), {})
    result = {k: v for k, v in now.items() if k.startswith("B_")}
    for k in FLOW:
        result["q_" + k] = single(reports, period, k)
    for k in ["R_np_atoopc", "R_np", "R_revenue"]:
        values = [single(reports, shift(period, -j), k) for j in range(4)]
        result["ttm_" + k] = sum(values) if None not in values else None

    def average(field):
        a, b = now.get(field), prior.get(field)
        if a is not None and b is not None and min(a, b) > 0:
            return (a + b) / 2

    equity = average("B_total_equity_atoopc")
    assets = average("B_total_assets")
    sales = result["q_R_revenue"]
    result.update(
        roe_q=ratio(result["q_R_np_atoopc"], equity),
        roa_q=ratio(result["q_R_np"], assets),
        gross_margin_q=ratio(difference(sales, result["q_R_operating_cost"]), sales),
        operating_margin_q=ratio(result["q_R_op"], sales),
        asset_turnover_q=ratio(sales, assets),
        cash_sales_q=ratio(result["q_C_ncf_from_oa"], sales),
        debt_ratio=ratio(now.get("B_total_liab"), now.get("B_total_assets")),
        current_ratio=ratio(
            now.get("B_total_current_assets"), now.get("B_total_current_liab")
        ),
        eps_disclosed=now.get("R_basic_eps"),
    )
    last_year = single(reports, shift(period, -4), "R_np_atoopc")
    result["profit_growth_yoy_q"] = ratio(
        difference(result["q_R_np_atoopc"], last_year), last_year
    )
    return result

features = ["m5", "m10", "m20", "m60", "vol", "momentum", "volume_ratio"]

horizons = (5, 10, 20)

def estimate(history):
    r = history.r.dropna().values
    if len(r) < 252:
        return {}
    x = history.m20.dropna().values
    b, a = np.polyfit(x[:-1], x[1:], 1)
    out = dict(
        last=history.index[-1],
        n=len(r),
        drift=r.mean(),
        sigma=r.std(),
        mu=252 * (r.mean() + r.var() / 2),
        variance=252 * r.var(),
        a=a,
        b=b,
        adf=adfuller(x, maxlag=5, autolag=None)[1],
    )
    if 0 < b < 1:
        theta = -np.log(b)
        out.update(
            theta=theta,
            level=a / (1 - b),
            half=np.log(2) / theta,
            diffusion=(x[1:] - a - b * x[:-1]).std() * np.sqrt(2 * theta / (1 - b * b)),
        )
    return out

def simulate(drift, sigma, seed):
    rng = np.random.default_rng(seed)
    path = np.exp(np.cumsum(rng.normal(drift, sigma, (30000, 20)), axis=1))
    hit = (path >= 1.10) | (path <= 0.95)
    first = np.where(hit.any(1), hit.argmax(1), 19)
    end = path[np.arange(len(path)), first]
    p = np.array([(end >= 1.10).mean(), (end <= 0.95).mean(), (~hit.any(1)).mean()])
    assert abs(p.sum() - 1) < 1e-10
    return [*p, first.mean() + 1, end.mean() * 0.9962 / 1.0033 - 1]

def fit_gp(train, n, features=features):
    valid = train.dropna(subset=features + ["ret" + str(n), "ex" + str(n)])
    if len(valid) < 20:
        return None
    subset = valid.iloc[np.linspace(0, len(valid) - 1, min(240, len(valid)), dtype=int)]
    scale = StandardScaler().fit(subset[features])
    result = dict(scale=scale, last=valid["end" + str(n)].max(), count=len(valid))
    for key in ("ret", "ex"):
        y = subset[key + str(n)]
        gp = GaussianProcessRegressor(
            ConstantKernel(1) * RBF(1) + WhiteKernel(1),
            normalize_y=True,
            random_state=7,
        )
        with warnings.catch_warnings(record=True) as log:
            warnings.simplefilter("always")
            gp.fit(scale.transform(subset[features]), y)
        result[key] = (gp, valid[key + str(n)].mean(), [str(w.message) for w in log])
    return result

def fit_state(year, market):
    ret = np.log(market).diff().dropna() * 100
    train = ret[ret.index < year].values[:, None]
    hmm = GaussianHMM(
        3, n_iter=80, tol=0.001, random_state=42, implementation="scaling"
    ).fit(train)
    return hmm

def filtered(hmm, day, market):
    r = (np.log(market.loc[:day]).diff().dropna() * 100).values[:, None]
    # Final posterior of a prefix equals the filtered distribution.
    return hmm.predict_proba(r)[-1][np.argsort(hmm.means_.ravel())]

def forecast(bar, params, model, n, t, code, features=features):
    result = {}
    if params:
        result.update(params)
        if "theta" in params:
            result["ou"] = (
                params["level"] + (bar.m20 - params["level"]) * params["b"] ** n
            )
        seed = int(hashlib.sha256((code + t).encode()).hexdigest()[:8], 16)
        if n == 20:
            for vol, sigma in [("fixed", params["sigma"]), ("rolling", bar.vol)]:
                for drift, mean in [("hist", params["drift"]), ("zero", 0)]:
                    values = simulate(mean, sigma, seed)
                    for label, value in zip(
                        ("up", "down", "none", "days", "net"), values
                    ):
                        result[vol + "_" + drift + "_" + label] = value
    if model:
        z = model["scale"].transform(pd.DataFrame([bar[features]]))
        for key in ("ret", "ex"):
            gp, avg, _ = model[key]
            pred, std = gp.predict(z, return_std=True)
            m, s = pred[0], std[0]
            for label, value in zip(
                ("mean", "sd", "lower", "upper", "positive", "avg"),
                (m, s, m - 1.96 * s, m + 1.96 * s, ndtr(m / s), avg),
            ):
                result[key + "_" + label + str(n)] = value
    return result

factors=['roe_q','roa_q','gross_margin_q','operating_margin_q','asset_turnover_q',
         'cash_sales_q','debt_ratio','current_ratio','profit_growth_yoy_q','roe_sd12']

flags=['missing_'+k for k in factors]

def transform(frame,median):
    result=frame.copy()
    for k in factors:
        result['missing_'+k]=result[k].isna().astype(float)
        result[k]=result[k].astype(float).fillna(median[k])
    return result

names={'V0':'修正基准','F1':'单季财报过滤','F2':'放宽均线＋单季财报',
       'F3':'财报＋GBM','F4':'财报＋首次触及','F5':'财报＋OU','F6':'财报＋高斯过程',
       'F7':'财报＋HMM','GP':'高斯过程 · 行情和财报','OldGP':'高斯过程 · 仅行情',
       'ROE':'单季 ROE 为正','RelaxHit':'放宽均线＋财报＋首次触及','RelaxOU':'放宽均线＋财报＋OU',
       'RelaxGP':'放宽均线＋财报＋高斯过程','RelaxHMM':'放宽均线＋财报＋HMM',
       'GBM':'仅 GBM','OU':'仅 OU','HMM':'仅 HMM','Hit':'仅首次触及','Exit':'仅调整退出规则'}

def fit_year(train, year, horizon, reports=True):
    """Use only labels finished before January / 仅使用年初前结束的标签。"""
    cutoff = str(year) + '-01-01'
    complete = train[(train.date < cutoff) & (train['end'+str(horizon)] < cutoff)].copy()
    columns = list(features)
    median = {}
    if reports:
        median = complete[factors].median().fillna(0).to_dict()
        complete = transform(complete, median)
        columns += factors + flags
    return fit_gp(complete, horizon, columns), median, columns


def visible_reports(rows, signal_date):
    """Choose one published version per period / 按信号日选取已公告版本。
    Pass one company at a time. Reject ambiguous same-day filings.
    每次传入同一家公司的报表，同日版本冲突的报告期留空。
    """
    versions = {}
    for period, publication, values in sorted(rows, key=lambda r:r[1]):
        if publication >= signal_date:
            break
        if not publication or publication.replace("-", "") < period:
            continue
        if period in versions and versions[period][0] == publication and versions[period][1] != values:
            versions[period] = (publication, {})
        else:
            versions[period] = (publication, values)
    return {period: values for period, (_, values) in versions.items()}


def overlays(rows):
    """Report and model decisions for externally ranked rows / 外部候选的策略判断。"""
    p = rows.copy()
    finance = p['format'].isin(['证券公司','保险公司','商业银行'])
    valid = p.q_R_np.notna() & p.B_total_assets.gt(0) & p.B_total_liab.notna()
    p['accept'] = finance | ~valid | ((p.q_R_np>0) & (p.B_total_assets>p.B_total_liab))
    p['reason'] = np.where(finance,'金融企业放行','')
    p['V0']=True
    p['F1']=p['F2']=p.accept
    p['GBM']=p.fixed_hist_net>0
    p['Hit']=p.rolling_zero_net>0
    p['OU']=(p.ou>p.m20)&(p.adf<.05)
    p['GP']=(p.ret_mean20>0)|p.ret_mean20.isna()
    p['OldGP']=(p.old>0)|p.old.isna()
    p['HMM']=p.bear<p[['flat','bull']].max(axis=1)
    p['ROE']=p.roe_q.gt(0)|p.roe_q.isna()|p.reason.eq('金融企业放行')
    p['Exit']=True
    for i,k in enumerate(['GBM','Hit','OU','GP','HMM'],3):
        p['F'+str(i)]=p.accept&p[k]
        p['Relax'+k]=p.accept&p[k]

    result = {}
    for key in names:
        relaxed = key=='F2' or key.startswith('Relax')
        result[key] = (p.base != relaxed) & p[key]
    return pd.DataFrame(result,index=p.index)
