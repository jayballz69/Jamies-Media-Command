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
          and c.get('managed') and not c.get('pinned_home')
          and any(t.get('id') in events and t.get('reason') for t in c.get('seasonal_events',[]))
          and not validate_candidate(c,state['library'])]
    pool.sort(key=lambda c:(bool(c.get('home')),c.get('last_christmas_shown_at',0),c['id']))
    s=state['settings'];slots=s['permanent_movie_slots']+s['permanent_show_slots']+s['drift_slots']
    # Leave one shelf in reserve when possible so each switch has a fresh option.
    limit=min(max(1,slots),max(1,len(pool)-1))
    chosen=[]
    for c in pool:
        if not any(repeated_lineup(c,other) for other in chosen):chosen.append(c)
        if len(chosen)>=limit:break
    return chosen
