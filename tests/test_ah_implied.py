import numpy as np

from futbol.features.ah_implied import ah_home_q, implied_1x2, score_grid, solve_lambdas, split_line


def test_split_line():
    assert split_line(-0.75) == (-1.0, -0.5)
    assert split_line(-0.25) == (-0.5, 0.0)
    assert split_line(-0.5) == (-0.5, -0.5)
    assert split_line(1.0) == (1.0, 1.0)


def test_level_ball_symmetry():
    g = score_grid(1.3, 1.3)
    assert abs(ah_home_q(g, 0.0) - 0.5) < 1e-9


def test_half_line_equals_win_prob():
    g = score_grid(1.6, 1.0)
    p_home = g[np.subtract.outer(np.arange(12), np.arange(12)) > 0].sum()
    assert abs(ah_home_q(g, -0.5) - p_home) < 1e-12


def test_roundtrip():
    g = score_grid(1.7, 0.9)
    line = -0.75
    q = ah_home_q(g, line)
    tot = np.add.outer(np.arange(12), np.arange(12))
    po = g[tot > 2.5].sum()
    lh, la, err = solve_lambdas(line, q, po)
    assert err < 1e-8 and abs(lh - 1.7) < 1e-4 and abs(la - 0.9) < 1e-4


def test_implied_1x2_sums_to_one():
    p, *_ = implied_1x2(-0.5, 1.95, 1.95, 1.9, 2.0)
    assert abs(p.sum() - 1) < 1e-9
