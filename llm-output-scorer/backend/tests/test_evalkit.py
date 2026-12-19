import pytest

from scripts.evalkit import binary_metrics, percentile, roc_auc


def test_roc_auc_perfect_inverted_and_tied():
    assert roc_auc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert roc_auc([0, 0, 1, 1], [0.9, 0.8, 0.2, 0.1]) == 0.0
    assert roc_auc([0, 1], [0.5, 0.5]) == 0.5


def test_roc_auc_hand_computed_case():
    # positives 0.8, 0.4; negatives 0.5, 0.2 -> pairs: .8>.5 .8>.2 .4<.5 .4>.2 = 3/4
    assert roc_auc([1, 0, 1, 0], [0.8, 0.5, 0.4, 0.2]) == 0.75


def test_roc_auc_needs_both_classes():
    with pytest.raises(ValueError):
        roc_auc([1, 1], [0.1, 0.9])


def test_binary_metrics_hand_computed():
    labels = [1, 1, 1, 0, 0, 0]
    scores = [0.9, 0.8, 0.3, 0.6, 0.2, 0.1]  # preds @0.5: 1,1,0,1,0,0
    m = binary_metrics(labels, scores)
    assert (m.tp, m.fp, m.tn, m.fn) == (2, 1, 2, 1)
    assert m.accuracy == pytest.approx(4 / 6)
    assert m.precision == pytest.approx(2 / 3) and m.recall == pytest.approx(2 / 3)
    assert m.f1 == pytest.approx(2 / 3)


def test_binary_metrics_no_positive_predictions_gives_zero_not_crash():
    m = binary_metrics([1, 0], [0.1, 0.2])
    assert m.precision == 0.0 and m.recall == 0.0 and m.f1 == 0.0


def test_percentile_nearest_rank():
    data = list(range(1, 101))
    assert percentile(data, 50) == 50
    assert percentile(data, 95) == 95
    assert percentile([7], 99) == 7
