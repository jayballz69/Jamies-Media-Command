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
            assert sum(i.startswith('tv-') for i in first)==2
            assert sum(i.startswith('festive-') for i in first)==4
            service.rotate(lambda _:None)
            assert first!={c['id'] for c in store.read()['collections'] if c['home']}
        with patch('collection_web.seasonal.local_day',return_value=date(2026,12,26)):
            service.rotate(lambda _:None)
    s=store.read()
    assert not s['drift'].get('christmas_takeover_active')
    assert sum(c['home'] and c['permanent'] and not c.get('pinned_home') for c in s['collections'])==4
    assert all(c['rotation_enabled'] for c in s['collections'] if c['id'].startswith(('movie-','tv-')))


def test_reuse_preserves_shelf_and_checks_live_plex_before_restoring(runtime):
    from collection_web.christmas_home import reuse
    store,service=runtime;setup_pool(store)
    def old(s):
        c=next(c for c in s['collections'] if c['id']=='festive-0')
        c.update(status='archived',plex_id='77',home=False)
        c['seasonal_events'][0]['id']='christmas:2025-12-11'
        s['drift']['pool_ids'].remove(c['id'])
    store.update(old)
    with patch('collection_web.seasonal.local_day',return_value=date(2026,12,20)), patch('collection_web.curation.validate_candidate',return_value=[]), patch('collection_web.integrations.publish',return_value='77') as publish:
        reuse(service,'festive-0',lambda _:None)
    c=next(c for c in store.read()['collections'] if c['id']=='festive-0')
    assert c['plex_id']=='77' and not c['permanent'] and c['status']=='published'
    assert c['seasonal_events'][0]['id']=='christmas:2026-12-11'
    assert publish.call_args.kwargs['expected_source']['status']=='archived'
    assert 'festive-0' in store.read()['drift']['pool_ids']


def test_reuse_stale_review_keeps_archive_unchanged(runtime):
    import pytest
    from collection_web.christmas_home import reuse
    from collection_web.store import DomainError
    store,service=runtime;setup_pool(store)
    before=store.read()
    with patch('collection_web.seasonal.local_day',return_value=date(2026,12,20)), patch('collection_web.curation.validate_candidate',return_value=['Metadata changed']), patch('collection_web.integrations.publish') as publish:
        with pytest.raises(DomainError,match='fresh review'):reuse(service,'festive-0',lambda _:None)
        publish.assert_not_called()
    assert store.read()==before


def test_movie_takeover_preserves_tv_drift_across_repeated_rotations(runtime):
    store,service=runtime;setup_pool(store)
    def seed(s):
        rows=[shelf('drift-tv-'+str(i),'show',drift=True) for i in range(2)]
        s['collections'].extend(rows)
        s['drift']['current_batch_ids']=['festive-'+str(i) for i in range(4)]+[c['id'] for c in rows]
        s['drift']['pool_ids'] += [c['id'] for c in rows]
        s['drift']['incremental']=True
    store.update(seed)
    with patch('collection_web.seasonal.local_day',return_value=date(2026,12,20)), patch('collection_web.curation.validate_candidate',return_value=[]), patch('collection_web.integrations.set_visibility'):
        for _ in range(2):
            service.rotate(lambda _:None)
            homes=[c for c in store.read()['collections'] if c['home']]
            assert sum(c['media_type']=='show' and c['permanent'] for c in homes)==2
            assert {c['id'] for c in homes if c['media_type']=='show' and not c['permanent']}=={'drift-tv-0','drift-tv-1'}
            assert sum(c['media_type']=='movie' and not c.get('pinned_home') for c in homes)==4
        preview=service.rotation_preview()
        assert len(preview['permanent'])==2
        assert sum(c['media_type']=='show' for c in preview['drift'])==2
