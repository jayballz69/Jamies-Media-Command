"""Calendar-bound Christmas Home takeover; saved rotation preferences survive."""
from .seasonal import active_events
from .overlap import repeated_lineup


def enabled(state, now=None):
    return bool(state['settings']['advanced'].get('seasonal_christmas_takeover') and
                any(e['kind']=='christmas' for e in active_events(state['settings'],now)))


def choices(state):
    if not enabled(state):return None
    from .curation import validate_candidate
    events={e['id'] for e in active_events(state['settings']) if e['kind']=='christmas'}
    pool=[c for c in state['collections'] if c['status'] in {'draft','published'}
          and c.get('managed') and c.get('media_type')=='movie' and not c.get('pinned_home')
          and any(t.get('id') in events and t.get('reason') for t in c.get('seasonal_events',[]))
          and not validate_candidate(c,state['library'])]
    pool.sort(key=lambda c:(bool(c.get('home')),c.get('last_christmas_shown_at',0),c['id']))
    s=state['settings'];slots=s['permanent_movie_slots']+s['drift_slots']-s['drift_tv_slots']
    if slots<=0:return []
    # Leave one shelf in reserve when possible so each switch has a fresh option.
    limit=min(max(1,slots),max(1,len(pool)-1))
    chosen=[]
    for c in pool:
        if not any(repeated_lineup(c,other) for other in chosen):chosen.append(c)
        if len(chosen)>=limit:break
    return chosen


def reuse(service, identity, progress):
    """Return a saved Christmas shelf to this season without a duplicate copy."""
    import copy
    from .service import collection_by_id
    from .curation import validate_candidate
    from .store import DomainError, event
    from . import integrations
    state=service.store.read();source=collection_by_id(state,identity)
    tags=[t for t in source.get('seasonal_events',[]) if str(t.get('id','')).startswith('christmas:') and t.get('reason')]
    if not tags or source.get('origin')!='drift' or source.get('permanent'):
        raise DomainError('Choose a saved temporary Christmas collection.')
    current=next((e for e in active_events(state['settings']) if e['kind']=='christmas'),None)
    if not current:
        raise DomainError('Saved Christmas collections can return during the Christmas window. They remain available to browse all year.')
    if validate_candidate(source,state['library']):
        raise DomainError('This saved shelf needs a fresh review against your current library before reuse.')
    for other in state['collections']:
        if other['id']!=identity and other['id'] in state['drift'].get('pool_ids',[]) and other['status']!='archived' and repeated_lineup(source,other):
            raise DomainError('A near-identical lineup is already in this Christmas pool: '+other['name'])
    replacement=copy.deepcopy(source)
    replacement.update(status='published',rotation_enabled=True,managed=True)
    replacement['seasonal_events']=[{'id':current['id'],'reason':tags[0]['reason']}]
    years=set(source.get('christmas_years',[]))
    years.update(t['id'].split(':',1)[1][:4] for t in tags)
    years.add(current['start'][:4]);replacement['christmas_years']=sorted(years)
    service.store.backup()
    progress('Checking saved Christmas titles and the original Plex collection...')
    replacement['plex_id']=integrations.publish(state['settings'],replacement,state['server_id'],
        **({'expected_source':source} if source.get('plex_id') else {}))
    def save(s):
        collection_by_id(s,identity).update(replacement)
        s['drift']['pool_ids']=list(dict.fromkeys(s['drift'].get('pool_ids',[])+[identity]))
        event(s,'Returned '+source['name']+' to the Christmas rotation pool.')
    service.store.update(save)
    return 'Saved Christmas collection ready for rotation: '+source['name']
