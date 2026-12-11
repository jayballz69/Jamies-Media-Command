from unittest.mock import patch
import pytest
from test_web_new_arrivals import setup, response
from collection_web.auto_arrivals import apply_clear_matches


def prepare(store, service):
    with patch('collection_web.integrations.call_llm',return_value=response()):
        service.review_new_arrivals(lambda _:None)
    store.update(lambda s:s['settings']['advanced'].update(auto_add_clear_arrivals=True))
    return store.read()['new_arrivals']['suggestions'][0]['id']


def verdict(identity, **changes):
    return {'decisions':[dict(id=identity,unambiguous=True,evidence_sufficient=True,competing_collection_ids=[],reason='The disguise is the central comic premise.',**changes)]}


def test_clear_match_uses_existing_publish_guards(setup):
    store,service=setup;identity=prepare(store,service)
    with patch('collection_web.integrations.publish') as publish:
        assert apply_clear_matches(service,lambda p:verdict(identity),lambda _:None)==1
    assert publish.call_args.kwargs['expected_source']['id']=='c'
    row=store.read()['new_arrivals']['suggestions'][0]
    assert row['status']=='added' and row['auto_added_at']


@pytest.mark.parametrize('mode',['uncertain','competing','already_elsewhere','duplicate_suggestion','malformed','publish_failure','disabled'])
def test_uncertain_conflicting_or_failed_matches_stay_pending(setup,mode):
    store,service=setup;identity=prepare(store,service)
    if mode=='already_elsewhere':
        store.update(lambda s:s['collections'].append(dict(s['collections'][0],id='other',items=[s['library'][1]])))
    if mode=='duplicate_suggestion':
        store.update(lambda s:s['new_arrivals']['suggestions'].append(dict(s['new_arrivals']['suggestions'][0],id='another',collection_id='other')))
    if mode=='disabled':store.update(lambda s:s['settings']['advanced'].update(auto_add_clear_arrivals=False))
    result=verdict(identity)
    if mode=='uncertain':result['decisions'][0]['unambiguous']=False
    if mode=='competing':result['decisions'][0]['competing_collection_ids']=['other']
    if mode=='malformed':result['decisions'][0]['id']='invented'
    from collection_web.store import DomainError
    with patch('collection_web.integrations.publish',side_effect=DomainError('Plex changed') if mode=='publish_failure' else None) as publish:
        assert apply_clear_matches(service,lambda p:result,lambda _:None)==0
        if mode!='publish_failure':publish.assert_not_called()
    assert store.read()['new_arrivals']['suggestions'][0]['status']=='pending'
