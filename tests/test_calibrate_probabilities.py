import numpy as np
from quantedge.models.calibrate_probabilities import (fit_probability_calibrator,
    apply_probability_calibrator,calibration_report)

def test_oos_calibration_returns_bounded_probabilities_and_reliability():
    y=np.array([0,1]*50); p=np.linspace(.05,.95,100)
    calibrator=fit_probability_calibrator(y,p,"isotonic")
    calibrated=apply_probability_calibrator(calibrator,p)
    assert ((calibrated>=0)&(calibrated<=1)).all()
    report=calibration_report(y,calibrated,n_bins=5)
    assert 0<=report["brier_score"]<=1
    assert report["expected_calibration_error"]>=0
    assert len(report["bins"])>0

def test_platt_calibration_supported():
    y=np.array([0,1]*30); p=np.tile([.2,.8],30)
    result=apply_probability_calibrator(fit_probability_calibrator(y,p,"platt"),p)
    assert ((result>=0)&(result<=1)).all()
