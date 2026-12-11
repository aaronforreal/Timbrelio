from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_hierarchy_drilldown_and_return(tmp_path):
    script=tmp_path/'browse.py'
    script.write_text('import pandas as pd\nfrom timbrelio.ui.hierarchy import navigate\nimport streamlit as st\nf=pd.DataFrame({"track_id":["001","002","003"],"hierarchy_1":["All/1","All/1","All/2"],"hierarchy_2":["All/1/1","All/1/2","All/2"]})\nf,p=navigate(f,"test")\nst.text(",".join(f.track_id))\n')
    app=AppTest.from_file(str(script)).run()
    assert not app.exception
    app.selectbox[0].set_value('All/1').run()
    assert app.text[0].value=='001,002'
    app.selectbox[1].set_value('All/1/2').run()
    assert app.text[0].value=='002'
    app.selectbox[0].set_value('All in this group').run()
    assert app.text[0].value=='001,002,003'
