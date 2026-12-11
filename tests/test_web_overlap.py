from unittest.mock import patch
from collection_web.service import Service
from collection_web.store import Store
from collection_web.curation import generate_batch
from test_web_curation import library_rows, proposal
from test_web_editorial import editor


def test_editor_rejects_renamed_near_duplicate():
    rows=library_rows(20)
    existing={'id':'old','name':'Original','media_type':'movie','items':rows[:6]}
    def model(prompt):
        answer=editor(prompt)
        if 'concepts' in answer:
            answer['concepts'][0]=proposal(rows[:5],0)
        return answer
    result=generate_batch(rows,[existing],[],{'batch_size':4,'creative_editor':True},model)
    assert all({i['id'] for i in c['items']} != {i['id'] for i in rows[:5]} for c in result['collections'])
    assert any('lineup' in r['reason'] for r in result['diagnostics']['rejected'])


def test_pool_does_not_display_near_duplicates_even_in_fallback(tmp_path):
    store=Store(tmp_path);service=Service(store)
    def row(identity, ids):
        return dict(id=identity,name=identity,media_type='show',origin='drift',permanent=False,
                    managed=True,rotation_enabled=True,status='published',home=True,
                    items=[{'id':str(i)} for i in ids])
    a=row('a',range(12));b=row('b',list(range(8))+[20]);other=row('other',range(30,40))
    state=store.read();state['collections']=[a,b,other]
    state['settings'].update(drift_slots=2,drift_tv_slots=2)
    state['drift'].update(pool_ids=['a','other'],active_batch_ids=['b'])
    with patch('collection_web.curation.validate_candidate',return_value=[]):
        assert service._choose_pool(state)==['a','other']
        state['drift']['pool_ids']=['a']
        assert service._choose_pool(state)==['a']
    service.close()


def test_overlap_allows_shared_titles_and_broad_parent_collections():
    from collection_web.overlap import repeated_lineup
    def row(ids):return {'media_type':'movie','items':[{'id':str(i)} for i in ids]}
    assert repeated_lineup(row(range(12)),row(list(range(8))+[20]))
    assert not repeated_lineup(row(range(9)),row(range(5,14)))
    assert not repeated_lineup(row(range(9)),row(range(100)))
