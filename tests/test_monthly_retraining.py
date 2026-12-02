from quantedge.pipeline.run_monthly_retraining import challenger_fold_wins

def test_challenger_requires_better_precision_and_no_worse_brier():
    champion={"precision_at_n":.20,"brier_score":.18}
    assert challenger_fold_wins({"precision_at_n":.25,"brier_score":.17},champion)
    assert not challenger_fold_wins({"precision_at_n":.25,"brier_score":.20},champion)
    assert not challenger_fold_wins({"precision_at_n":.15,"brier_score":.10},champion)
