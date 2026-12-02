import numpy as np
import pandas as pd
from quantedge.scoring.score_daily_universe import score_daily_universe,write_daily_outputs

class Model:
    def predict_proba(self,x):
        p=np.asarray(x["x"],dtype=float)
        return np.column_stack([1-p,p])

def test_daily_scoring_filters_ineligible_and_writes_top_lists(tmp_path):
    frame=pd.DataFrame({"Date":pd.to_datetime(["2025-01-02"]*4),"Ticker":["A","B","C","D"],
        "x":[.2,.9,.7,.8],"eligible":[True,True,False,True],"is_filled":[False]*4})
    settings={"features":{"model_feature_columns":["x"]},"selection":{"top_n":2,"ranking_output_n":3}}
    ranking,picks=score_daily_universe(frame,Model(),settings)
    assert ranking.Ticker.tolist()==["B","D","A"] and picks.Ticker.tolist()==["B","D"]
    assert len(write_daily_outputs(ranking,picks,tmp_path))==2
