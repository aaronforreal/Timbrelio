import pytest
from timbrelio.jamendo import metadata, score


def test_multilabel_overlap_and_missing_category():
    records={'a':{'tags':{'genre---rock','genre---pop'}},'b':{'tags':{'genre---pop'}},'c':{'tags':{'instrument---piano'}}}
    result=score({'a':['b','c','c','c','c'],'c':['a']},records,'genre')
    assert result==[{'track_id':'a','precision_at_5':.2}]


def test_variable_tags_and_duplicate_rejection(tmp_path):
    p=tmp_path/'tags.tsv';p.write_text('TRACK_ID\tARTIST_ID\tALBUM_ID\tPATH\tDURATION\tTAGS\na\tx\ty\t00/1.mp3\t30\tgenre---rock\tinstrument---guitar\n')
    assert metadata(p)['a']['tags']=={'genre---rock','instrument---guitar'}
    p.write_text(p.read_text()+p.read_text().splitlines(True)[1])
    with pytest.raises(ValueError):metadata(p)
