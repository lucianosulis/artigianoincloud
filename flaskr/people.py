from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, current_app, jsonify, json,session
)
from flask_paginate import Pagination, get_page_args, get_page_parameter
from werkzeug.exceptions import abort

from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('people', __name__)

def parse_rate(value):
    """Converte una tariffa dal form (accetta la virgola) in float; vuoto/non valido -> None."""
    if value is None:
        return None
    value = str(value).strip().replace(',', '.')
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None

@bp.route('/people', methods=('GET', 'POST'))
@login_required
def index():
    session["activity_first_page"] = 'Y'
    if g.role != "ADMIN":
         error = 'Non sei autorizzato a questa funzione.'
         flash(error)
         return redirect(url_for("calendar.show_cal"))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute('SELECT COUNT(*) AS count FROM people')
    rowCount = cursor.fetchone()
    total = rowCount['count']
    page = request.args.get('page')
    current_app.config.from_file("config.json", load=json.load)
    per_page = current_app.config["FL_PER_PAGE"]
    searchStr = ""
    if request.method == 'POST': 
        searchStr = request.form['search']
        searchQ = "%" + searchStr + "%"
        searchQ = searchQ.upper()
        cursor.execute(
            'SELECT COUNT(*) AS count FROM people WHERE CONCAT(surname, " ", name) LIKE %s',
            (searchQ,)
            )
        rowCount = cursor.fetchone()
        total = rowCount['count']
    if page != None:
        offset = (int(page)-1) * per_page
    else:
        page = "1"
        offset = 0   
    pagination = Pagination(page=page, per_page=per_page, total=total, 
                            css_framework='bootstrap4')
    
    if searchStr == "":
        cursor.execute(
            'SELECT id, CONCAT(surname, " ", name) AS people_name, type, cessato, user_id, costo_orario'
            ' FROM people '
            ' ORDER BY people_name ASC LIMIT %s OFFSET %s',
            (per_page, offset)
        )
        peoples = cursor.fetchall()
    else:
        searchQ = "%" + searchStr + "%"
        searchQ = searchQ.upper()
        cursor.execute(
            'SELECT id, CONCAT(surname, " ", name) AS people_name, type, cessato, user_id, costo_orario'
            ' FROM people '
            ' WHERE CONCAT(surname, " ", name) LIKE %s'
            ' ORDER BY people_name ASC LIMIT %s OFFSET %s',
            (searchQ, per_page, offset)
        )
        peoples = cursor.fetchall()
    return render_template('people/index.html', peoples=peoples, page=page,
                           per_page=per_page,pagination=pagination, search=searchStr)

@bp.route('/people/create', methods=('GET', 'POST'))
@login_required
def create():
    userList = get_userList()
    people_types = get_people_type()
    gg_week_descs = ['Lunedì','Martedì','Mercoledì','Giovedì','Venerdì' ] 
    gg_week_numbers = [0,1,2,3,4]
    if request.method == 'POST':
        surname = request.form.get('surname')
        name = request.form.get('name')
        cessato = request.form.get('cessato')
        overtime = request.form.get('overtime')
        team = request.form.get('team')
        parttime = request.form.get('parttime',0)
        type = request.form.get('type')
        user_id = request.form.get('user_id',None)
        if not user_id:
            user_id = None
        gg_paga = request.form.get('gg_paga',0)
        if not gg_paga:
            gg_paga = 0
        periodo_gg_paga = request.form.get('periodo_gg_paga','M')
        if not periodo_gg_paga:
            periodo_gg_paga = 'M'   
        if not parttime:
            parttime = 0.0
        else:
            parttime = parttime.replace(',', '.')
            parttime_val = float(parttime)
        gg_week_available_arr = request.form.getlist('gg_week_available')
        if gg_week_available_arr:
            gg_week_available = ",".join(gg_week_available_arr)
        else:
            gg_week_available = None
        costo_orario = parse_rate(request.form.get('costo_orario'))

        error = None

        if (not surname) or (not name) or (not type):
            error = 'Compila tutti i campi obbligatori.'
        if type=="P" and not gg_week_available:
            error = 'Per un dipendente a chiamata periodica devi compilare anche i giorni disponibili.'
        if type in {"P", "O"} and not gg_paga:
            error = 'Per un dipendente a chiamata devi compilare anche il numero delle giornate.'
        if error is not None:
            flash(error)
        else:
            db = get_db()
            cursor = db.cursor(dictionary=True)
            cursor.execute(
                'INSERT INTO people (surname, name, cessato, overtime, team, type, user_id, gg_paga, gg_week_available, parttime, periodo_gg_paga, costo_orario)'
                ' VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)',
                (surname, name, cessato, overtime, team, type, user_id, gg_paga, gg_week_available, parttime_val, periodo_gg_paga, costo_orario)
            )
            db.commit()
            cursor.execute('SELECT LAST_INSERT_ID() AS last_insert')
            row = cursor.fetchone()
            id = row['last_insert']
            cursor.execute(
                'INSERT INTO people_payment (people_id)'
                ' VALUES (%s)',
                (id,)
            )
            db.commit()
            return redirect(url_for('people.index'))

    return render_template('people/create.html', userList=userList, people_types=people_types, gg_week_numbers=gg_week_numbers, gg_week_descs=gg_week_descs)

@bp.route('/people/<int:id>/update', methods=('GET', 'POST'))
@login_required
def update(id):
    people = get_people(id)
    print(f"people['team']: {people['team']}")
    userList = get_userList()
    people_types = get_people_type()
    if people['type'] in ("P", "O"):
        gg_week_available = people['gg_week_available']
    else:
        gg_week_available = None  
    if gg_week_available:
        gg_week_available_arr = gg_week_available.split(",")
        gg_week_available_arr_int = [int(x) for x in gg_week_available_arr]
    else:
        gg_week_available_arr = None
        gg_week_available_arr_int = None
    gg_week_descs = ['Lunedì','Martedì','Mercoledì','Giovedì','Venerdì' ] 
    gg_week_numbers = [0,1,2,3,4,5]

    if request.method == 'POST':
        surname = request.form.get('surname')
        name = request.form.get('name')
        cessato = request.form.get('cessato')
        parttime = request.form.get('parttime')
        overtime = request.form.get('overtime')
        team = request.form.get('team')
        type = request.form.get('type')
        user_id = request.form.get('user_id',None)
        if not user_id:
            user_id = None
        gg_paga = request.form.get('gg_paga',0)
        if not gg_paga:
            gg_paga = 0
        periodo_gg_paga = request.form.get('periodo_gg_paga','M')
        if not periodo_gg_paga:
            periodo_gg_paga = 'M' 
        if not parttime:
            parttime = 0.0
        else:
            parttime = parttime.replace(',', '.')
            parttime_val = float(parttime)
        gg_week_available_arr = request.form.getlist('gg_week_available')
        if gg_week_available_arr:
            gg_week_available = ",".join(gg_week_available_arr)
        else:
            gg_week_available = None
        parttime = request.form.get('parttime',0)
        if not parttime:
            parttime = 0
        costo_orario = parse_rate(request.form.get('costo_orario'))

        error = None

        if (not surname) or (not name) or (not type):
            error = 'Compila tutti i campi obbligatori.'
        if type=="P" and not gg_week_available:
            error = 'Per un dipendente a chiamata devi compilare anche i giorni disponibili.'
        if type in {"P", "O"} and not gg_paga:
            error = 'Per un dipendente a chiamata devi compilare anche il numero delle giornate.'
        if error is not None:
            flash(error)
        else:
            db = get_db()
            cursor = db.cursor(dictionary=True)
            cursor.execute(
                'UPDATE people SET surname = %s, name = %s, cessato = %s, overtime = %s, team = %s, type = %s, user_id = %s, gg_paga = %s, gg_week_available = %s, parttime =  %s, periodo_gg_paga = %s, costo_orario = %s'
                ' WHERE id = %s',
                (surname, name, cessato, overtime, team, type, user_id, gg_paga, gg_week_available, parttime_val, periodo_gg_paga, costo_orario, id)
            )
            db.commit()
            print(f"gg_week_available: {gg_week_available}")
            return redirect(url_for('people.index'))
    return render_template('people/update.html', people=people, gg_week_available_arr_int=gg_week_available_arr_int, gg_week_numbers=gg_week_numbers, gg_week_descs=gg_week_descs, userList=userList, people_types=people_types)

@bp.route('/people/<int:id>/delete', methods=('POST',))
@login_required
def delete(id):
    db = get_db() 
    cursor = db.cursor(dictionary=True)
    cursor.execute('DELETE FROM people_payment WHERE people_id = %s', (id,))
    cursor.execute('DELETE FROM people WHERE id = %s', (id,))
    db.commit()
    return redirect(url_for('people.index'))

@bp.route('/people/<int:id>/detail', methods=('GET',))
@login_required
def detail(id):
    people = get_people(id)
    userList = get_userList()
    people_types = get_people_type()
    
    if people['type'] in ("P", "O"):
        gg_week_available = people['gg_week_available']
    else:
        gg_week_available = None  
    if gg_week_available:
        gg_week_available_arr = gg_week_available.split(",")
        gg_week_available_arr_int = [int(x) for x in gg_week_available_arr]
    else:
        gg_week_available_arr = None
        gg_week_available_arr_int = None
        #gg_week_descs = None 
        #gg_week_numbers = None
    gg_week_descs = ['Lunedì','Martedì','Mercoledì','Giovedì','Venerdì' ] 
    gg_week_numbers = [0,1,2,3,4,5]
    return render_template('people/detail.html', people=people, gg_week_available_arr_int=gg_week_available_arr_int, gg_week_numbers=gg_week_numbers, gg_week_descs=gg_week_descs, userList=userList, people_types=people_types)

def get_people(id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        'SELECT id, surname, name, cessato, overtime, team, type, user_id, gg_paga, gg_week_available, parttime, periodo_gg_paga, costo_orario '
        ' FROM people'
        ' WHERE id = %s',
        (id,)
    )
    people = cursor.fetchone()

    if people is None:
        abort(404, f"people id {id} non esiste.")

    return people

def get_userList():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        'SELECT id, username'
        ' FROM user ORDER BY username ASC'
    )
    userList=cursor.fetchall()

    if userList is None:
        abort(404, f"userList è vuota.")
    return userList

def get_people_type():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        'SELECT name, short_name'
        ' FROM people_type ORDER BY name ASC'
    )
    people_types=cursor.fetchall()

    if people_types is None:
        abort(404, f"people_types è vuota.")
    return people_types