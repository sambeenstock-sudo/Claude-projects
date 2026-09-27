import pytest

from nfl_elo.model import margins as mg


def test_probabilities_sum_to_one_and_half_point_lines_never_push():
    m = mg.default()
    c, p, a = m.cover(-3.0, -3.0)
    assert c + p + a == pytest.approx(1.0)
    assert m.cover(-3.0, -2.5)[1] == 0.0


def test_key_numbers_push_more():
    m = mg.default()
    push3 = m.cover(3.0, -3.0)[1]
    push4 = m.cover(4.0, -4.0)[1]
    flat = mg.MarginModel(sigma=m.sigma)
    assert push3 > 2 * push4
    assert push3 > 2 * flat.cover(3.0, -3.0)[1]


def test_bigger_predicted_margin_covers_more():
    m = mg.default()
    assert m.cover(7.0, -3.0)[0] > m.cover(3.0, -3.0)[0] > m.cover(0.0, -3.0)[0]


def test_mu_for_cover_inverts():
    m = mg.default()
    mu = m.mu_for_cover(0.6, -6.5)
    c, _, a = m.cover(mu, -6.5)
    assert c / (c + a) == pytest.approx(0.6, abs=1e-3)


def test_fit_recovers_spike():
    import numpy as np
    rng = np.random.default_rng(0)
    mu = rng.normal(0, 5, 4000)
    margin = np.round(mu + rng.normal(0, 13, 4000)).astype(int)
    margin[rng.random(4000) < 0.08] = 3  # inject a key number
    m = mg.fit(mu, margin, iters=3)
    assert m.weights[3] > 1.5 and 0.7 < m.weights[4] < 1.3
