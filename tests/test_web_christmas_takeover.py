from unittest.mock import patch
from datetime import date
from collection_web.christmas_home import choices, enabled
from test_web_rotation import runtime, shelf


def setup_pool(store):
    def seed(s):
        s['settings']['advanced'].update(seasonal_enabled=True,seasonal_christmas=True,seasonal_christmas_takeover=True)
        rows=[]
        for i in range(7):
            c=shelf('festive-'+str(i),drift=True)
            c['items']=[{'id':str(i*10+j)} for j in range(5)]
            c['seasonal_events']=[{'id':'christmas:2026-12-11','reason':'Christmas stories.'}]
            rows.append(c)
        pin=shelf('First Dibs');pin.update(pinned_home=True,rotation_enabled=False,home=True)
        s['collections']+=rows+[pin]
        s['drift']['pool_ids']=[c['id'] for c in rows]
    store.update(seed)


def test_christmas_window_and_toggle(runtime):
    store,_=runtime;setup_pool(store);s=store.read()
    assert enabled(s,date(2026,12,11))
    assert not enabled(s,date(2026,12,26))
    s['settings']['advanced']['seasonal_christmas_takeover']=False
    assert not enabled(s,date(2026,12,20))


def test_takeover_replaces_ordinary_slots_and_restores_without_changing_pool(runtime):
    store,service=runtime;setup_pool(store)
    with patch('collection_web.curation.validate_candidate',return_value=[]), patch('collection_web.integrations.set_visibility'):
        with patch('collection_web.seasonal.local_day',return_value=date(2026,12,20)):
            service.rotate(lambda _:None)
            first={c['id'] for c in store.read()['collections'] if c['home']}
            assert len(first)==7 and 'First Dibs' in first
            assert all(i=='First Dibs' or i.startswith('festive-') for i in first)
            service.rotate(lambda _:None)
            assert first!={c['id'] for c in store.read()['collections'] if c['home']}
        with patch('collection_web.seasonal.local_day',return_value=date(2026,12,26)):
            service.rotate(lambda _:None)
    s=store.read()
    assert not s['drift'].get('christmas_takeover_active')
    assert sum(c['home'] and c['permanent'] and not c.get('pinned_home') for c in s['collections'])==4
    assert all(c['rotation_enabled'] for c in s['collections'] if c['id'].startswith(('movie-','tv-')))
