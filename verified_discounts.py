"""Exact, non-additive action consultation. Dates and memberships from Chess."""
from __future__ import annotations
import json, re, unicodedata
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
from collections import defaultdict

def fold(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value)) if not unicodedata.combining(c)).upper().strip()

def today():
    return datetime.now(ZoneInfo('America/Argentina/Buenos_Aires')).date().isoformat()

def load_snapshot(path):
    data=json.loads(Path(path).read_text(encoding='utf-8'))
    return validate_snapshot(data)

def validate_snapshot(data):
    if data.get('schema')!=2:
        raise ValueError('Formato de relevamiento no válido')
    if data.get('complete'):
        return data
    coverage=data.get('coverage',{})
    pending=set(data.get('pending_group_ids',[]))
    actions=data.get('actions',[])
    members=data.get('members',{})
    missing={a['group_id'] for a in actions+data.get('scheduled_actions',[]) if a['group_id'] not in members}
    if (not coverage.get('action_catalog_complete') or not pending or pending!=missing
        or any(a['group_id'] in pending and a.get('status')!='scope_pending' for a in actions+data.get('scheduled_actions',[]))
        or coverage.get('actions_verified')!=len(actions) or coverage.get('actions_total')!=len(actions)
        or coverage.get('groups_verified')!=len(members) or coverage.get('groups_total')!=len(members)+len(pending)
        or coverage.get('actions_scope_pending')!=sum(a.get('status')=='scope_pending' for a in actions)
        or coverage.get('actions_scope_verified')!=sum(a.get('status')=='verified' for a in actions)):
        raise ValueError('Cobertura incompleta sin estado verificable')
    return data

def render_coverage(st,snapshot):
    coverage=snapshot.get('coverage',{})
    if not coverage: return
    st.caption(f"Fichas de acciones: {coverage['actions_verified']}/{coverage['actions_total']} · Grupos verificados: {coverage['groups_verified']}/{coverage['groups_total']} · Alcance confirmado: {coverage['actions_scope_verified']}/{coverage['actions_total']}")
    pending=[a for a in snapshot['actions']+snapshot.get('scheduled_actions',[]) if a.get('status')=='scope_pending']
    if pending:
        st.warning(f"Alcance pendiente de verificación: {len(pending)} acciones del grupo {', '.join(snapshot['pending_group_ids'])}. No se evalúa su elegibilidad por cliente hasta consultar sus integrantes en Chess.")
        with st.expander("Ver acciones con alcance pendiente", expanded=False):
            for action in pending: render_action(st,action)

def matching_clients(snapshot, query):
    query=fold(query)
    if not query: return []
    if query.isdigit():
        if query in snapshot['clients']: return [query]
        canonical=query.lstrip('0') or '0'
        return [canonical] if canonical in snapshot['clients'] else []
    terms=query.split()
    return [code for code, name in snapshot['clients'].items() if all(t in fold(name) for t in terms)]

def applicable_actions(snapshot, code, as_of=None):
    as_of=as_of or today()
    groups={g for g,codes in snapshot['members'].items() if code in codes}
    return [a for a in snapshot['actions']+snapshot.get('scheduled_actions',[]) if a.get('status')!='scope_pending' and a['group_id'] in groups and a['start']<=as_of<=a['end']]

def fmt(value):
    return str(value).replace('.',',')

def tier_label(t):
    minimum, maximum=t['min'],t['max']
    return f"Desde {fmt(minimum)} · sin límite" if maximum is None else f"{fmt(minimum)} a {fmt(maximum)}"

def tier_at(action, qty):
    qty=Decimal(str(qty))
    return [t for t in action.get('tiers',[]) if Decimal(t['min'])<=qty and (t['max'] is None or qty<=Decimal(t['max']))]

def categories(action):
    # Only classify with explicit product label, never name-derived eligibility.
    labels=[fold(p) for p in action['products']]
    cats=set()
    for p in labels:
        if 'VALUE' in p or '1890' in p or 'BAJO CERO' in p:
            seg='VALUE'
        elif p.split(' ',1)[0] in {'1240','4397','3458','2646','3761','3897','2115','1677','3896','4070','3892'}:
            # Explicit beer product groups observed in Chess. CORE 3L is a soft-drink group.
            seg='CORE'
        else:
            continue
        sub='LATON' if 'LATON' in p else 'LATA' if 'LATA' in p else 'LITRO' if 'LITRO' in p else seg
        cats.add((seg,sub))
    return sorted(cats) or [('OTRAS','GRUPO DE PRODUCTOS')]

def action_rows(snapshot, as_of=None):
    as_of=as_of or today()
    for a in snapshot['actions']+snapshot.get('scheduled_actions',[]):
        if a.get('status')=='scope_pending' or not a['start']<=as_of<=a['end']: continue
        for code in snapshot['members'].get(a['group_id'],[]):
            for segment, subsegment in categories(a):
                ts=a.get('tiers',[])
                yield dict(fecha=snapshot['as_of'], cliente=code, fantasia=snapshot['clients'].get(code,''), segmento=segment, subsegmento=subsegment, supervisor='',promotor='',ruta='',grupos=a['group'],origen='Chess ERP',accion_id=a['id'],descripcion=a['name'],productos=' | '.join(a['products']),desde_bultos=ts[0]['min'] if ts else '',escalas=' | '.join(f"{tier_label(t)}: {fmt(t['pct'])}%" for t in ts),tope=a.get('cap',''),renovacion=a.get('renewal',''),estado=a.get('status',''),porcentaje_total=max((float(t['pct'])/100 for t in ts),default=float('nan')),tiers=json.dumps(ts),vigencia_desde=a['start'],vigencia_hasta=a['end'])

def render_action(st, action):
    st.subheader(f"{action['id']} · {action['name']}")
    st.caption(f"Grupo de clientes: {action['group']} · Vigencia: {action['start']} a {action['end']}")
    st.write('**Productos:** ' + ' · '.join(action['products']))
    if action.get('local_group'): st.caption('Alcance local: ' + action['local_group'])
    if action.get('status')=='scope_pending':
        st.warning('Alcance pendiente de verificación: no se conoce la membresía actual de este grupo. No afirmar que un cliente es apto ni no apto.')
    elif action.get('status')!='verified':
        st.warning('Requiere validar condiciones adicionales en Chess antes de aplicar. No se calcula descuento automático.')
    if action.get('tiers'):
        st.table([{'Bultos':tier_label(t),'Descuento':fmt(t['pct'])+'%'} for t in action['tiers']])
    if action.get('requirements'): st.write('**Requerimientos:**', action['requirements'])
    if action.get('benefits'): st.write('**Beneficios:**', action['benefits'])
    if action.get('cap'): st.caption(f"Tope: {action['cap']} bultos · Renovación: {action['renewal']}")
    elif action.get('renewal') and action['renewal']!='SIN ESPECIFICAR': st.caption('Renovación: '+action['renewal'])

def render_client(st, snapshot, query, key='client'):
    choices=matching_clients(snapshot, query)
    if not str(query).strip():
        st.info('Ingresá un código o nombre de fantasía para consultar sus acciones y escalas.')
        return
    if not choices:
        st.warning('No encontré el cliente en el relevamiento.')
        return
    code=choices[0] if len(choices)==1 else st.selectbox('Coincidencias',choices,format_func=lambda c:f"{c} · {snapshot['clients'][c]}",key=key)
    st.header(f"{code} · {snapshot['clients'][code] or 'Sin fantasía informada'}")
    name_source=snapshot.get('name_sources',{}).get(code,'')
    if 'previo' in fold(name_source).lower(): st.caption('Nombre de fantasía: relevamiento anterior; pertenencia a grupos verificada en Chess.')
    items=applicable_actions(snapshot,code)
    future=[a for a in snapshot.get('scheduled_actions',[]) if today()<a['start'] and code in snapshot['members'].get(a['group_id'],[])]
    if not items:
        st.info('No encontré acciones vigentes para este cliente en los grupos verificados. El alcance pendiente no se evaluó.' if snapshot.get('pending_group_ids') else 'No tiene acciones vigentes en los grupos relevados.')
    if future:
        with st.expander(f'{len(future)} acción(es) programada(s), aún no vigente(s)'):
            for action in future:
                render_action(st,action)
    if not items: return
    st.caption('Acciones por pertenencia al grupo. No se suman porcentajes; el beneficio depende del producto, cantidad, topes y condiciones de cada acción.')
    if today()>snapshot['as_of']:
        st.warning(f"La composición de grupos corresponde al {snapshot['as_of']}; confirmar cambios posteriores en Chess.")
    st.caption(f'{len(items)} acciones vigentes en sus grupos')
    if len(items)>4:
        action_query=fold(st.text_input('Filtrar acción o producto',placeholder='Ej. 3688, LATA CORE, GATORADE',key=key+'_action_filter'))
        if action_query:
            items=[a for a in items if all(t in fold(' '.join([a['id'],a['name'],*a['products']])) for t in action_query.split())]
            if not items: st.info('No hay acciones con ese término.')
    for action in items:
        with st.expander(f"{action['id']} · {action['name']} | " + (f"desde {fmt(action['tiers'][0]['min'])} bultos" if action.get('tiers') else 'ver condiciones'),expanded=len(items)<=3):
            render_action(st, action)

def load_shared_snapshot():
    """Single discount source; no fallback to unverified legacy aggregates."""
    import urllib.request
    local=Path(__file__).resolve().parent/'data'/'processed'/'verified_actions.json'
    if local.exists():
        return load_snapshot(local)
    url='https://raw.githubusercontent.com/tomasddv/consultaacciones/main/data/verified_actions.json'
    with urllib.request.urlopen(url,timeout=20) as response:
        payload=json.load(response)
    return validate_snapshot(payload)
