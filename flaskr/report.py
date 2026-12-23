from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, current_app, jsonify, json, session
)
from flask_paginate import Pagination, get_page_args, get_page_parameter
from werkzeug.exceptions import abort

from flaskr.auth import login_required
from flaskr.db import get_db
from flask import send_file, send_from_directory

from datetime import datetime, timedelta
import calendar
from dateutil.easter import *
#import openpyxl
from openpyxl import Workbook, load_workbook
from openpyxl.styles import PatternFill, Border, Side, Font, Alignment 
from openpyxl.utils import get_column_letter
#from openpyxl.styles import Font
#from openpyxl.styles import Alignment
import io

bp = Blueprint('report', __name__)

@bp.route('/report', methods=('GET',))
@login_required
def index():
    if g.role != "ADMIN" and g.role != "SEGRETERIA":
         error = 'Non sei autorizzato a questa funzione.'
         flash(error)
         return redirect(url_for("home.index"))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        'SELECT o.id AS order_id, CONCAT(DATE_FORMAT(o.date,"%d/%m/%y"), " - ", c.full_name, " - ", REPLACE(o.description,"""","")) AS order_desc'
        ' FROM p_order o ' 
        ' INNER JOIN customer c ON o.customer_id = c.id ' 
        ' WHERE o.closed=0'
        ' ORDER BY c.full_name ASC, o.date DESC'
    )
    orders=cursor.fetchall()
    anag_people = get_anag_people()

    return render_template('report/index.html', orders=orders, anag_people=anag_people)

@bp.route('/report/ore_lav_people', methods=['POST'])
def ore_lav_people():
    # Recupero i parametri dal form della card
    start = request.form.get('date1')
    end = request.form.get('date2')
    people_ids_list = request.form.getlist('people')
    # 1. Creo una stringa di segnaposto: "%s, %s, %s"
    placeholders = ', '.join(['%s'] * len(people_ids_list))
    # 3. Costruisci la tupla dei parametri: (start, end, id1, id2, ...)
    params = [start, end] + people_ids_list
    db = get_db()
    cursor = db.cursor(dictionary=True)
    query = f'''select CONCAT(p.surname, " ",p.name) as Operatore, DATE_FORMAT(t.date,"%d/%m/%y") as Data_presenza,at.description as tipo,t.ore_lav as Ore_lavorate,c.full_name as Cliente, o.id as ID_Ordine, o.description as Attività, DATE_FORMAT(o.date,"%d/%m/%y") as Data_ordine  
        from timesheet t
        inner join people p on p.id = t.people_id
        inner join act_type at on at.id = t.act_type_id 
        left join  p_order o on o.id = t.order_id  
        left join customer c on c.id = o.customer_id 
        where  t.date >= %s and t.date <=%s and p.id in ({placeholders}) 
        order by t.date '''
    cursor.execute(query,params)
    rows=cursor.fetchall()
    
# 1. Calcoliamo la somma delle ore per ogni operatore usando un dizionario
    totali_operatori = {}
    for r in rows:
        operatore = r['Operatore']
        # Gestiamo il caso in cui Ore_lavorate sia None o una stringa, convertendo in float
        ore = float(r['Ore_lavorate']) if r['Ore_lavorate'] is not None else 0.0
        totali_operatori[operatore] = totali_operatori.get(operatore, 0.0) + ore

    # 2. Creiamo i dizionari di "riga totale" e li appendiamo alla lista dei risultati
    for operatore, totale_ore in totali_operatori.items():
        riga_totale = {
            'Operatore': f"TOTALE {operatore}",
            'Data_presenza': '',
            'tipo': '',
            'Ore_lavorate': totale_ore,
            'Cliente': '',
            'ID_Ordine': '',
            'Attività': '',
            'Data_ordine': ''
        }
        rows.append(riga_totale)

    excel_file = generate_excel_response(rows,sheet_name="ore_lav_people")
    if not excel_file:
        flash("Nessun dato trovato")
        return redirect(url_for('report.index')) # Torna alla pagina dei report
    return send_file(
            excel_file,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="report_ore_lav_people.xlsx")


@bp.route('/report/order_activities', methods=['POST'])
def order_activities():
    # Recupero i parametri dal form della card
    #start = request.form.get('start')
    #end = request.form.get('end')
    order_id = request.form.get('order_id')
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        'SELECT a.title AS Titolo, c.full_name AS Cliente, DATE_FORMAT(a.start,"%d/%m/%y") AS Data_inizio, DATE_FORMAT(a.end,"%d/%m/%y") AS Data_fine, s.address AS Indirizzo, s.city AS Città '
        ' FROM activity a ' 
        ' INNER JOIN p_order o ON o.id = a.p_order_id '
        ' INNER JOIN site s ON s.id = a.site_id '
        ' INNER JOIN customer c ON o.customer_id = c.id ' 
        ' WHERE o.closed=0 AND a.p_order_id = %s'
        ' ORDER BY c.full_name ASC, o.date DESC',(order_id,)
    )
    rows=cursor.fetchall()
    excel_file = generate_excel_response(rows,sheet_name="attivita_ordine")
    if not excel_file:
        flash("Nessun dato trovato")
        return redirect(url_for('report.index')) # Torna alla pagina dei report
    return send_file(
            excel_file,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="report_attivita_ordine.xlsx")

@bp.route('/report/order_teams', methods=['POST'])
def order_teams():
    # Recupero i parametri dal form della card
    #start = request.form.get('start')
    #end = request.form.get('end')
    order_id = request.form.get('order_id')
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        'SELECT a.title AS Titolo, c.full_name AS Cliente, ' 
        ' DATE_FORMAT(a.start,"%d/%m/%y") AS Inizio_attività, ' 
        ' DATE_FORMAT(a.end,"%d/%m/%y") AS Fine_attività, s.address AS Indirizzo, s.city AS Città, '
        ' CONCAT(p.surname, " ",p.name) AS Operatore, DATE_FORMAT(ts.date,"%d/%m/%y") AS Data, '
        ' ts.ore_lav AS Ore_lavorate '
        ' FROM activity a ' 
        ' INNER JOIN p_order o ON o.id = a.p_order_id '
        ' INNER JOIN site s ON s.id = a.site_id '
        ' INNER JOIN customer c ON o.customer_id = c.id ' 
        ' INNER JOIN timesheet ts ON a.id = ts.act_id '
        ' INNER JOIN people p ON p.id = ts.people_id '
        ' WHERE o.closed=0 AND a.p_order_id = %s'
        ,(order_id,)
    )
    rows=cursor.fetchall()
    excel_file = generate_excel_response(rows,sheet_name="operatori_attivita")
    if not excel_file:
        flash("Nessun dato trovato")
        return redirect(url_for('report.index')) # Torna alla pagina dei report
    return send_file(
            excel_file,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="report_operatori_attivita.xlsx")

@bp.route('/report/activity_cost', methods=['POST'])
def activity_cost():
    # Recupero i parametri dal form della card
    start = request.form.get('date1')
    end = request.form.get('date2')
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        '''select a.id as id_attivita,a.title as titolo, a.start as inizio, a.end as fine, 
        o.id as id_ordine,o.description as desc_ordine,c.id as id_cliente, 
        c.full_name as nome_cliente,s.address as indirizzo_sito,s.city as città_sito,tg.code as tag, 
        'ore_uomo' as tipo,
        tm.ore_lav as ore_uomo, "" as ore_mezzo,"" as km_mezzo, "" as costo_materiale,CONCAT(p.surname," ",p.name) as risorsa,tm.date as data 
        from activity a 
        inner join p_order o on o.id = a.p_order_id 
        inner join customer c on c.id = o.customer_id  
        inner join site s on s.id = a.site_id 
        left join rel_tag_activity rta on rta.activity_id = a.id 
        left join tag tg on rta.tag_id  = tg.id 
        inner join timesheet tm on tm.act_id = a.id 
        inner join people p on p.id = tm.people_id 
        where a.start >= %s and a.start <= %s
        union all
        select a.id as id_attivita,a.title as titolo, a.start as inizio, a.end as fine, 
        o.id as id_ordine,o.description as desc_ordine,c.id as id_cliente, 
        c.full_name as nome_cliente,s.address as indirizzo_sito,s.city as città_sito,tg.code as tag, 
        'ore_mezzo' as tipo,
        "" as ore_uomo, tu.ore_lav as ore_mezzo,"" as km_mezzo, "" as costo_materiale, CONCAT(t.brand," ",t.model," ",t.license_plate ) as risorsa,tu.date as data
        from activity a 
        inner join p_order o on o.id = a.p_order_id 
        inner join customer c on c.id = o.customer_id  
        inner join site s on s.id = a.site_id 
        left join rel_tag_activity rta on rta.activity_id = a.id 
        left join tag tg on rta.tag_id  = tg.id 
        inner join tool_usage tu on tu.act_id = a.id 
        inner join tool t on tu.tool_id = t.id 
        where a.start >= %s and a.start <= %s and tu.ore_lav <> 0
        union all
        select a.id as id_attivita,a.title as titolo, a.start as inizio, a.end as fine, 
        o.id as id_ordine,o.description as desc_ordine,c.id as id_cliente, 
        c.full_name as nome_cliente,s.address as indirizzo_sito,s.city as città_sito,tg.code as tag, 
        'km_mezzo' as tipo,
        "" as ore_uomo, "" as ore_mezzo,tu.km as km_mezzo, "" as costo_materiale, CONCAT(t.brand," ",t.model," ",t.license_plate ) as risorsa,tu.date as data
        from activity a 
        inner join p_order o on o.id = a.p_order_id 
        inner join customer c on c.id = o.customer_id  
        inner join site s on s.id = a.site_id 
        left join rel_tag_activity rta on rta.activity_id = a.id 
        left join tag tg on rta.tag_id  = tg.id 
        inner join tool_usage tu on tu.act_id = a.id 
        inner join tool t on tu.tool_id = t.id 
        where a.start >= %s and a.start <= %s and tu.km <> 0
        union all
        select a.id as id_attivita,a.title as titolo, a.start as inizio, a.end as fine, 
        o.id as id_ordine,o.description as desc_ordine,c.id as id_cliente, 
        c.full_name as nome_cliente,s.address as indirizzo_sito,s.city as città_sito,tg.code as tag, 
        'costo_materiale' as tipo,
        "" as ore_uomo, "" as ore_mezzo,"" as km_mezzo, mu.cost as costo_materiale, mu.description  as risorsa,'' as data
        from activity a 
        inner join p_order o on o.id = a.p_order_id 
        inner join customer c on c.id = o.customer_id  
        inner join site s on s.id = a.site_id 
        left join rel_tag_activity rta on rta.activity_id = a.id 
        left join tag tg on rta.tag_id  = tg.id 
        inner join material_usage mu on mu.activity_id = a.id 
        where a.start >= %s and a.start <= %s
        order by id_attivita,tipo''',(start,end,start,end,start,end,start,end)
    )
    rows=cursor.fetchall()
    excel_file = generate_excel_response(rows,sheet_name="costi_attivita")
    if not excel_file:
        flash("Nessun dato trovato")
        return redirect(url_for('report.index')) # Torna alla pagina dei report
    return send_file(
            excel_file,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="report_costi_attivita.xlsx")

@bp.route('/report/revenue', methods=['POST'])
def revenue():
    # Recupero i parametri dal form della card
    start = request.form.get('date1')
    end = request.form.get('date2')
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        select r.number,r.date as date,r.object,r.amount_net,r.comp_start,r.comp_end,r.order_id as order_id, o.description as order_desc,o.date as order_date,o.order_type, o.closed, 
        o.amount as order_amount,r.customer_id,c.full_name as customer_name
        from revenue r
        inner join p_order o on o.id = r.order_id
        inner join customer c on c.id = r.customer_id 
        where r.date >= %s and r.date <= %s 
        order by o.date """,(start,end)
        )
    rows=cursor.fetchall()
    excel_file = generate_excel_response(rows,sheet_name="Ricavi")
    if not excel_file:
        flash("Nessun dato trovato")
        return redirect(url_for('report.index')) # Torna alla pagina dei report
    return send_file(
            excel_file,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="report_ricavi.xlsx")

REVENUE_COST_TYPES = ('ore_uomo', 'ore_mezzo', 'km_mezzo', 'materiale')
REVENUE_COST_MONEY_COLS = {
    'Ricavo_netto', 'Costo_ore_uomo', 'Costo_ore_mezzo', 'Costo_km', 'Costo_materiali',
    'Totale_costi', 'Margine', 'Tariffa', 'Importo',
}
REVENUE_COST_PCT_COLS = {'Margine_perc'}


def _to_date(value):
    """Normalizza date/datetime/stringa ISO in datetime.date (None se assente)."""
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        return value.date()
    if hasattr(value, 'year') and hasattr(value, 'month'):
        return value
    return datetime.strptime(str(value)[:10], '%Y-%m-%d').date()


def _num(value):
    return float(value) if value is not None else None


def _rc_parse_range(start, end):
    """Converte date1/date2 del form in date; (None, None) se il range non è valido."""
    try:
        d_start = _to_date(start)
        d_end = _to_date(end)
    except ValueError:
        return None, None
    if not d_start or not d_end or d_start > d_end:
        return None, None
    return d_start, d_end


def _rc_extract(d_start, d_end):
    """Estrazione comune ai report Ricavi vs Costi (Excel e HTML).
    Ricavi con data nel range, abbinati ai costi della stessa commessa nel periodo di
    competenza del ricavo (comp_start-comp_end; se mancano, il range del report).
    Restituisce:
      revenues     ricavi con commessa; ognuno ha period_from, period_to, comp_missing
                   e cost_lines (righe di costo abbinate)
      unreconciled ricavi senza commessa
      assignments  coppie (riga di costo, ricavo) nell'ordine data/tipo delle righe di costo"""
    start, end = d_start.isoformat(), d_end.isoformat()
    db = get_db()
    cursor = db.cursor(dictionary=True)

    # A) Ricavi nel range (con e senza commessa)
    cursor.execute("""
        select r.id, r.date, r.number, r.type, r.object, r.amount_net, r.comp_start, r.comp_end,
        r.order_id, o.description as order_desc, r.customer_id,
        COALESCE(c.full_name, r.customer_name) as customer_name
        from revenue r
        left join p_order o on o.id = r.order_id
        left join customer c on c.id = r.customer_id
        where r.date >= %s and r.date <= %s
        order by r.date, r.number""", (start, end))
    all_revenues = cursor.fetchall()
    revenues = [r for r in all_revenues if r['order_id'] is not None]
    unreconciled = [r for r in all_revenues if r['order_id'] is None]

    for r in revenues:
        r['period_from'] = _to_date(r['comp_start']) or d_start
        r['period_to'] = _to_date(r['comp_end']) or d_end
        r['comp_missing'] = r['comp_start'] is None or r['comp_end'] is None

    # B) Righe di costo delle commesse coinvolte, nell'arco complessivo dei periodi
    cost_rows = []
    if revenues:
        order_ids = sorted({r['order_id'] for r in revenues})
        dmin = min(r['period_from'] for r in revenues)
        dmax = max(r['period_to'] for r in revenues)
        ph = ', '.join(['%s'] * len(order_ids))
        query = f"""
            select 'ore_uomo' as tipo, COALESCE(t.order_id, a.p_order_id) as order_id, t.date as data,
                p.id as risorsa_id, CONCAT(p.surname, " ", p.name) as risorsa, a.title as attivita,
                t.ore_lav as quantita, p.costo_orario as tariffa, NULL as costo
            from timesheet t
            inner join people p on p.id = t.people_id
            left join activity a on a.id = t.act_id
            where COALESCE(t.order_id, a.p_order_id) in ({ph}) and DATE(t.date) between %s and %s and t.ore_lav <> 0
            union all
            select 'ore_mezzo', COALESCE(u.order_id, a.p_order_id), u.date,
                tl.id, CONCAT_WS(" ", tl.brand, tl.model, tl.license_plate), a.title,
                u.ore_lav, tl.costo_orario, NULL
            from tool_usage u
            inner join tool tl on tl.id = u.tool_id
            left join activity a on a.id = u.act_id
            where COALESCE(u.order_id, a.p_order_id) in ({ph}) and DATE(u.date) between %s and %s and u.ore_lav <> 0
            union all
            select 'km_mezzo', COALESCE(u.order_id, a.p_order_id), u.date,
                tl.id, CONCAT_WS(" ", tl.brand, tl.model, tl.license_plate), a.title,
                u.km, tl.costo_km, NULL
            from tool_usage u
            inner join tool tl on tl.id = u.tool_id
            left join activity a on a.id = u.act_id
            where COALESCE(u.order_id, a.p_order_id) in ({ph}) and DATE(u.date) between %s and %s and u.km <> 0
            union all
            select 'materiale', a.p_order_id, DATE(a.start), NULL, m.description, a.title,
                NULL, NULL, m.cost
            from material_usage m
            inner join activity a on a.id = m.activity_id
            where a.p_order_id in ({ph}) and DATE(a.start) between %s and %s
            order by data, tipo"""
        params = []
        for _ in range(4):
            params += order_ids + [dmin, dmax]
        cursor.execute(query, params)
        cost_rows = cursor.fetchall()

    # Abbinamento costo -> ricavi della stessa commessa il cui periodo copre la data del costo
    revenues_by_order = {}
    for r in revenues:
        revenues_by_order.setdefault(r['order_id'], []).append(r)
        r['cost_lines'] = []

    assignments = []
    for c in cost_rows:
        c_date = _to_date(c['data'])
        matches = [r for r in revenues_by_order.get(c['order_id'], [])
                   if c_date and r['period_from'] <= c_date <= r['period_to']]
        if not matches:
            continue
        qty = _num(c['quantita'])
        rate = _num(c['tariffa'])
        if c['tipo'] == 'materiale':
            amount = _num(c['costo'])
        else:
            amount = round(qty * rate, 2) if (qty is not None and rate is not None) else None
        line = {
            'tipo': c['tipo'], 'data': c_date, 'risorsa_id': c['risorsa_id'], 'risorsa': c['risorsa'],
            'attivita': c['attivita'], 'qty': qty, 'rate': rate, 'amount': amount,
            'shared': len(matches) > 1,
        }
        for r in matches:
            r['cost_lines'].append(line)
            assignments.append((line, r))

    return {'revenues': revenues, 'unreconciled': unreconciled, 'assignments': assignments}


@bp.route('/report/revenue_costs', methods=['POST'])
@login_required
def revenue_costs():
    """Report Excel Ricavi vs Costi (4 fogli: riepilogo, dettaglio costi, senza commessa,
    competenza ereditata)."""
    if g.role != "ADMIN" and g.role != "SEGRETERIA":
        flash('Non sei autorizzato a questa funzione.')
        return redirect(url_for("home.index"))
    start = request.form.get('date1')
    end = request.form.get('date2')
    d_start, d_end = _rc_parse_range(start, end)
    if not d_start:
        flash("Intervallo di date non valido")
        return redirect(url_for('report.index'))

    data = _rc_extract(d_start, d_end)
    revenues = data['revenues']
    unreconciled = data['unreconciled']

    detail = [{
        'Numero_ricavo': r['number'],
        'Data_ricavo': _to_date(r['date']),
        'ID_Commessa': r['order_id'],
        'Commessa': r['order_desc'],
        'Tipo_costo': line['tipo'],
        'Data': line['data'],
        'Risorsa': line['risorsa'],
        'Attività': line['attivita'],
        'Quantità': line['qty'],
        'Tariffa': line['rate'],
        'Importo': line['amount'],
        'Condiviso': 'Sì' if line['shared'] else '',
        'Mancante': ('costo materiale mancante' if line['tipo'] == 'materiale' else 'tariffa mancante') if line['amount'] is None else '',
    } for line, r in data['assignments']]

    # Riepilogo per ricavo
    summary = []
    tot = {k: 0.0 for k in ('Ricavo_netto', 'Ore_uomo', 'Costo_ore_uomo', 'Ore_mezzo', 'Costo_ore_mezzo',
                            'Km', 'Costo_km', 'Costo_materiali', 'Totale_costi', 'Margine')}
    for r in revenues:
        qty = {t: 0.0 for t in REVENUE_COST_TYPES}
        cost = {t: 0.0 for t in REVENUE_COST_TYPES}
        missing = False
        for line in r['cost_lines']:
            qty[line['tipo']] += line['qty'] or 0.0
            if line['amount'] is None:
                missing = True
            else:
                cost[line['tipo']] += line['amount']
        ricavo = _num(r['amount_net']) or 0.0
        totale_costi = round(sum(cost.values()), 2)
        margine = round(ricavo - totale_costi, 2)
        note = []
        if r['comp_missing']:
            note.append('competenza non impostata: usato range del report')
        if missing:
            note.append('tariffe/costi mancanti: costi sottostimati')
        row = {
            'Data': _to_date(r['date']),
            'Numero': r['number'],
            'Tipo': r['type'],
            'Cliente': r['customer_name'],
            'ID_Commessa': r['order_id'],
            'Commessa': r['order_desc'],
            'Competenza_dal': r['period_from'],
            'Competenza_al': r['period_to'],
            'Ricavo_netto': ricavo,
            'Ore_uomo': round(qty['ore_uomo'], 2),
            'Costo_ore_uomo': round(cost['ore_uomo'], 2),
            'Ore_mezzo': round(qty['ore_mezzo'], 2),
            'Costo_ore_mezzo': round(cost['ore_mezzo'], 2),
            'Km': round(qty['km_mezzo'], 2),
            'Costo_km': round(cost['km_mezzo'], 2),
            'Costo_materiali': round(cost['materiale'], 2),
            'Totale_costi': totale_costi,
            'Margine': margine,
            'Margine_perc': (margine / ricavo) if ricavo else None,
            'Note': '; '.join(note),
        }
        for k in tot:
            tot[k] += row[k]
        summary.append(row)

    if summary:
        total_row = {k: '' for k in summary[0]}
        total_row['Data'] = 'TOTALE'
        for k, v in tot.items():
            total_row[k] = round(v, 2)
        total_row['Margine_perc'] = (tot['Margine'] / tot['Ricavo_netto']) if tot['Ricavo_netto'] else None
        summary.append(total_row)

    to_reconcile = [{
        'Data': _to_date(r['date']),
        'Numero': r['number'],
        'Tipo': r['type'],
        'Cliente': r['customer_name'],
        'Oggetto': r['object'],
        'Ricavo_netto': _num(r['amount_net']),
    } for r in unreconciled]

    comp_inherited = [{
        'Data': _to_date(r['date']),
        'Numero': r['number'],
        'Tipo': r['type'],
        'Cliente': r['customer_name'],
        'ID_Commessa': r['order_id'],
        'Commessa': r['order_desc'],
        'Ricavo_netto': _num(r['amount_net']),
    } for r in revenues if r['comp_missing']]

    excel_file = generate_excel_multi(
        [("Riepilogo", summary), ("Dettaglio costi", detail), ("Senza commessa", to_reconcile),
         ("Competenza ereditata", comp_inherited)],
        money_cols=REVENUE_COST_MONEY_COLS, pct_cols=REVENUE_COST_PCT_COLS)
    if not excel_file:
        flash("Nessun dato trovato")
        return redirect(url_for('report.index'))
    return send_file(
            excel_file,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=f"report_ricavi_costi_{start}_{end}.xlsx")

def _rc_new_totals():
    return {'ricavo': 0.0, 'ore_uomo': 0.0, 'costo_uomo': 0.0, 'ore_mezzo': 0.0, 'km': 0.0,
            'costo_mezzi': 0.0, 'costo_materiali': 0.0, 'costi': 0.0, 'margine': 0.0,
            'perc': None, 'missing': False, 'comp_missing': False, 'shared': False}


def _rc_add_totals(target, source):
    for k in ('ricavo', 'ore_uomo', 'costo_uomo', 'ore_mezzo', 'km', 'costo_mezzi',
              'costo_materiali', 'costi', 'margine'):
        target[k] += source[k]
    for k in ('missing', 'comp_missing', 'shared'):
        target[k] = target[k] or source[k]


def _rc_close_totals(t):
    for k in ('ricavo', 'ore_uomo', 'costo_uomo', 'ore_mezzo', 'km', 'costo_mezzi',
              'costo_materiali', 'costi', 'margine'):
        t[k] = round(t[k], 2)
    t['perc'] = (t['margine'] / t['ricavo']) if t['ricavo'] else None


def _rc_group_cost_lines(cost_lines):
    """Raggruppa le righe di costo di un ricavo per risorsa, senza distinzione di giorno:
    una riga per persona, una per mezzo (ore + km), una per descrizione di materiale.
    Ordine: persone, mezzi, materiali; dentro ogni categoria per nome."""
    category = {'ore_uomo': 'persona', 'ore_mezzo': 'mezzo', 'km_mezzo': 'mezzo', 'materiale': 'materiale'}
    groups = {}
    for line in cost_lines:
        cat = category[line['tipo']]
        key = (cat, line['risorsa_id'] if line['risorsa_id'] is not None else line['risorsa'])
        grp = groups.setdefault(key, {
            'categoria': cat, 'risorsa': line['risorsa'], 'ore': 0.0, 'km': 0.0,
            'amount': 0.0, 'righe': 0, 'giorni': set(), 'missing': False, 'shared': False})
        grp['righe'] += 1
        if line['data']:
            grp['giorni'].add(line['data'])
        if line['tipo'] in ('ore_uomo', 'ore_mezzo'):
            grp['ore'] += line['qty'] or 0.0
        elif line['tipo'] == 'km_mezzo':
            grp['km'] += line['qty'] or 0.0
        if line['amount'] is None:
            grp['missing'] = True
        else:
            grp['amount'] += line['amount']
        grp['shared'] = grp['shared'] or line['shared']
    order = {'persona': 0, 'mezzo': 1, 'materiale': 2}
    result = sorted(groups.values(), key=lambda g_: (order[g_['categoria']], (g_['risorsa'] or '').upper()))
    for grp in result:
        grp['ore'] = round(grp['ore'], 2)
        grp['km'] = round(grp['km'], 2)
        grp['amount'] = round(grp['amount'], 2)
        grp['giorni'] = len(grp['giorni'])
    return result


@bp.route('/report/revenue_costs/detail', methods=['GET'])
@login_required
def revenue_costs_detail():
    """Dettaglio giornaliero delle righe di costo abbinate a un ricavo nel report
    Ricavi vs Costi. Richiede lo stesso range del report (date1/date2), perché da esso
    dipendono la competenza ereditata e la condivisione dei costi tra ricavi."""
    if g.role != "ADMIN" and g.role != "SEGRETERIA":
        flash('Non sei autorizzato a questa funzione.')
        return redirect(url_for("home.index"))
    start = request.args.get('date1', '')
    end = request.args.get('date2', '')
    revenue_id = request.args.get('revenue_id', type=int)
    d_start, d_end = _rc_parse_range(start, end)
    if not d_start or revenue_id is None:
        flash("Parametri non validi")
        return redirect(url_for('report.revenue_costs_view'))
    data = _rc_extract(d_start, d_end)
    revenue = next((r for r in data['revenues'] if r['id'] == revenue_id), None)
    if revenue is None:
        flash("Ricavo non trovato nel periodo selezionato")
        return redirect(url_for('report.revenue_costs_view', date1=start, date2=end))
    total = round(sum(line['amount'] for line in revenue['cost_lines'] if line['amount'] is not None), 2)
    # Stesso ordine dei gruppi della vista: persone, mezzi, materiali; poi risorsa e data
    cat_order = {'ore_uomo': 0, 'ore_mezzo': 1, 'km_mezzo': 1, 'materiale': 2}
    lines = sorted(revenue['cost_lines'], key=lambda l: (
        cat_order[l['tipo']], (l['risorsa'] or '').upper(), l['data'] or d_start, l['tipo']))
    return render_template('report/revenue_costs_detail.html', start=start, end=end,
                           r=revenue, lines=lines, total=total)


@bp.route('/report/revenue_costs/view', methods=['GET'])
@login_required
def revenue_costs_view():
    """Versione HTML con drill-down (Cliente > Commessa > Ricavo > righe di costo)
    del report Ricavi vs Costi. Usa la stessa estrazione dell'Excel (_rc_extract)."""
    if g.role != "ADMIN" and g.role != "SEGRETERIA":
        flash('Non sei autorizzato a questa funzione.')
        return redirect(url_for("home.index"))
    start = request.args.get('date1', '')
    end = request.args.get('date2', '')
    if not start or not end:
        return render_template('report/revenue_costs.html', start=start, end=end,
                               customers=None, grand=None, unreconciled=[])
    d_start, d_end = _rc_parse_range(start, end)
    if not d_start:
        flash("Intervallo di date non valido")
        return render_template('report/revenue_costs.html', start=start, end=end,
                               customers=None, grand=None, unreconciled=[])

    data = _rc_extract(d_start, d_end)
    revenues = data['revenues']
    unreconciled = data['unreconciled']

    # Albero Cliente > Commessa > Ricavo, con totali per livello
    customers = {}
    grand = _rc_new_totals()
    for r in revenues:
        t = _rc_new_totals()
        t['ricavo'] = _num(r['amount_net']) or 0.0
        t['comp_missing'] = r['comp_missing']
        for line in r['cost_lines']:
            if line['tipo'] == 'ore_uomo':
                t['ore_uomo'] += line['qty'] or 0.0
            elif line['tipo'] == 'ore_mezzo':
                t['ore_mezzo'] += line['qty'] or 0.0
            elif line['tipo'] == 'km_mezzo':
                t['km'] += line['qty'] or 0.0
            if line['shared']:
                t['shared'] = True
            if line['amount'] is None:
                t['missing'] = True
                continue
            if line['tipo'] == 'ore_uomo':
                t['costo_uomo'] += line['amount']
            elif line['tipo'] == 'materiale':
                t['costo_materiali'] += line['amount']
            else:
                t['costo_mezzi'] += line['amount']
        t['costi'] = t['costo_uomo'] + t['costo_mezzi'] + t['costo_materiali']
        t['margine'] = t['ricavo'] - t['costi']
        _rc_close_totals(t)
        r['totals'] = t
        r['groups'] = _rc_group_cost_lines(r['cost_lines'])

        ckey = r['customer_id'] or r['customer_name'] or '?'
        cust = customers.setdefault(ckey, {'key': f"c{len(customers)}", 'name': r['customer_name'] or '(senza cliente)',
                                           'totals': _rc_new_totals(), 'orders': {}})
        order = cust['orders'].setdefault(r['order_id'], {'key': f"{cust['key']}o{len(cust['orders'])}",
                                                          'id': r['order_id'], 'desc': r['order_desc'],
                                                          'totals': _rc_new_totals(), 'revenues': []})
        r['key'] = f"{order['key']}r{len(order['revenues'])}"
        order['revenues'].append(r)
        _rc_add_totals(order['totals'], t)
        _rc_add_totals(cust['totals'], t)
        _rc_add_totals(grand, t)

    customer_list = sorted(customers.values(), key=lambda c: (c['name'] or '').upper())
    for cust in customer_list:
        _rc_close_totals(cust['totals'])
        cust['orders'] = list(cust['orders'].values())
        for order in cust['orders']:
            _rc_close_totals(order['totals'])
    _rc_close_totals(grand)

    return render_template('report/revenue_costs.html', start=start, end=end,
                           customers=customer_list, grand=grand if revenues else None,
                           unreconciled=unreconciled,
                           comp_missing=[r for r in revenues if r['comp_missing']])

@bp.route('/report/order', methods=['POST'])
def order():
    # Recupero i parametri dal form della card
    start = request.form.get('date1')
    end = request.form.get('date2')
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        select o.id as order_id,o.description as order_desc,o.date as order_date,o.order_type, o.closed, 
        o.amount as order_amount,o.customer_id,c.full_name as customer_name,
        GROUP_CONCAT(t.code SEPARATOR ',') AS tag 
        from p_order o 
        inner join customer c on c.id = o.customer_id 
        left join rel_tag_order rto on rto.p_order_id = o.id 
        left join tag t on t.id = rto.tag_id 
        where o.date >= %s and o.date <= %s 
        GROUP BY o.id 
        order by o.date """,(start,end)
        )
    rows=cursor.fetchall()
    excel_file = generate_excel_response(rows,sheet_name="Ordini")
    if not excel_file:
        flash("Nessun dato trovato")
        return redirect(url_for('report.index')) # Torna alla pagina dei report
    return send_file(
            excel_file,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="report_ordini.xlsx")


def generate_excel_response(query_results, sheet_name="Report"):
    if not query_results:
        return None
    # Creo un nuovo workbook
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    #ws.row_dimensions[1].height = 25
    #ws.row_dimensions[2].height = 25
    #ws.column_dimensions['A'].width = 10  # Imposta la larghezza della colonna in caratteri
    #ws.column_dimensions['B'].width = 5 
    #ws.column_dimensions['AH'].width = 7
    # 3. Estrai le intestazioni dalle chiavi del primo dizionario
    headers = list(query_results[0].keys())
    ws.append(headers)
    # Styling opzionale: Intestazione in grassetto
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for record in query_results:
        # Usiamo una list comprehension per velocità
        ws.append([record.get(h) for h in headers])
        #row_data = [record.get(key) for key in headers]
        #ws.append(row_data) 
    #Adatto la larghezza delle colonne al contenuto
    for col in ws.columns:
        max_length = 0
        column = col[0].column_letter # Ottiene la lettera (A, B, C...)
        for cell in col:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        ws.column_dimensions[column].width = max_length + 2
    #Imposto la larghezza delle colonne
    '''ws.column_dimensions['A'].width = 25
    ws.column_dimensions['B'].width = 12
    ws.column_dimensions['C'].width = 40
    ws.column_dimensions['D'].width = 15
    ws.column_dimensions['E'].width = 25
    ws.column_dimensions['F'].width = 15
    ws.column_dimensions['G'].width = 15'''

    # 5. Salva in un buffer di memoria invece che su disco
    output = io.BytesIO()
    wb.save(output)
    output.seek(0) #Riavvolge "il nastro" all'inizio
    return output
        
def generate_excel_multi(sheets, money_cols=(), pct_cols=()):
    """Crea un workbook con più fogli.
    sheets: lista di (nome_foglio, lista di dict). Le colonne in money_cols hanno formato
    #,##0.00, quelle in pct_cols 0.0%, le date dd/mm/yyyy. Le righe che iniziano con
    'TOTALE' sono in grassetto. Restituisce None se tutti i fogli sono vuoti."""
    if not any(rows for _, rows in sheets):
        return None
    wb = Workbook()
    wb.remove(wb.active)
    bold = Font(bold=True)
    for sheet_name, rows in sheets:
        ws = wb.create_sheet(title=sheet_name[:31])
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        if not rows:
            ws.append(["Nessun dato"])
            continue
        headers = list(rows[0].keys())
        ws.append(headers)
        for cell in ws[1]:
            cell.font = bold
        ws.freeze_panes = "A2"
        for record in rows:
            ws.append([record.get(h) for h in headers])
            if str(record.get(headers[0], '')).startswith('TOTALE'):
                for cell in ws[ws.max_row]:
                    cell.font = bold
        for idx, header in enumerate(headers, start=1):
            letter = get_column_letter(idx)
            max_length = len(str(header))
            for cell in ws[letter][1:]:
                if header in money_cols:
                    cell.number_format = '#,##0.00'
                elif header in pct_cols:
                    cell.number_format = '0.0%'
                elif hasattr(cell.value, 'year'):
                    cell.number_format = 'DD/MM/YYYY'
                if cell.value is not None:
                    max_length = max(max_length, len(str(cell.value)))
            ws.column_dimensions[letter].width = min(max_length + 2, 60)
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output

def get_anag_people():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        'SELECT id, CONCAT(surname," ",name) AS name FROM people WHERE cessato=0 ORDER BY surname,name ASC'
    )
    anag_people=cursor.fetchall()
    return anag_people


