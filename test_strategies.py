"""Offline public snapshot checks / 离线公开快照核对。"""
import json
import math

import viewer


def test_public_strategy_snapshot():
    response = viewer.app.test_client().get('/strategies.html')
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert '策略实验室' in page and 'Strategy Lab' in page
    data = page.split('<script>')[1].split('=', 1)[1].split(';\n')[0]
    names, dates, returns, periods, params, kernels, states = json.loads(data)
    assert len(names) == 20
    assert len(dates) == len(set(dates))
    assert len(params) == 17 and len(states) == 51
    assert all(str(year) > cutoff[:4] for year, _, _, cutoff, *_ in kernels)
    for key, labels in names.items():
        assert len(labels) == 2 and all(labels)
        assert len(returns[key]) == len(dates)
        for start, stop, table in periods.values():
            nav = high = 1
            drawdown = 0
            for value in returns[key][start:stop]:
                nav *= 1 + value / 1e12
                high = max(nav, high)
                drawdown = max(drawdown, 1 - nav / high)
            assert math.isclose(nav - 1, table[key][0], abs_tol=1e-8)
            assert math.isclose(drawdown, table[key][1], abs_tol=1e-8)


def test_cutoff_and_same_day_conflicts():
    import pytest
    pytest.importorskip('hmmlearn')
    import strategies as lab
    history = [('20230331','2023-04-28',{'earnings':5}),
               ('20230630','2023-08-20',{'earnings':13}),
               ('20230331','2023-09-02',{'earnings':7})]
    reports = lab.visible_reports(history,'2023-08-20')
    assert '20230630' not in reports
    assert lab.single(lab.visible_reports(history,'2023-09-02'),'20230630','earnings') == 8
    assert lab.single(lab.visible_reports(history,'2023-09-03'),'20230630','earnings') == 6
    assert lab.single({'20230630':{'earnings':13}},'20230630','earnings') is None
