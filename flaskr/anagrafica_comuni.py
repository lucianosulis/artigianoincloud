from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, current_app, jsonify, json,session
)
from flask_paginate import Pagination, get_page_args, get_page_parameter
from werkzeug.exceptions import abort

from flaskr.auth import login_required
from flaskr.db import get_db

import pandas as pd
import re
import unicodedata
import requests
import io

bp = Blueprint('anagrafica_comuni', __name__)

@bp.route('/anagrafica_comuni', methods=('GET', 'POST'))
@login_required
def importa_dati_istat():
    # URL permanente dell'elenco ufficiale dei comuni italiani fornito dall'ISTAT
    url_istat = "https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv"
    
    try:
        # Usiamo requests impostando verify=False per ignorare l'errore del certificato
        # Inseriamo anche un User-Agent per evitare che il server ISTAT ci blocchi come bot
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url_istat, headers=headers, verify=False)
        response.raise_for_status() # Verifica che il download sia andato a buon fine
        
        # Leggiamo il contenuto testuale scaricato tramite io.StringIO
        # Nota: usiamo l'encoding corretto restituito dalla risposta o 'latin1'
        contenuto_file = io.StringIO(response.content.decode('latin1'))
        
        df = pd.read_csv(contenuto_file, sep=';')
        print("File scaricato con successo!")
        
    except Exception as e:
        print(f"Errore durante il download: {e}")
        flash(f"Si è verificato un errore durante l'importazione: {str(e)}", "danger")
        return redirect(url_for('home.index'))
    
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    # Svuota la tabella prima dell'importazione (opzionale per aggiornamenti)
    cursor.execute("TRUNCATE TABLE anagrafica_comuni")
    
    query_insert = """
        INSERT INTO anagrafica_comuni (comune, codice_istat, comune_normalizzato) 
        VALUES (%s, %s, %s)
    """
    
    valori_da_inserire = []
    
    for _, row in df.iterrows():
        # Usiamo gli indici di posizione esatti del tuo file CSV:
        nome_originale = row.iloc[6]   # Colonna 'Denominazione in italiano'
        codice_grezzo = row.iloc[15]   # Colonna 'Codice Comune formato numerico'
        
        # --- SICUREZZA: Salta la riga se uno dei due campi è vuoto (NaN) ---
        if pd.isna(nome_originale) or pd.isna(codice_grezzo):
            continue # Salta questa riga e va alla successiva
            
        try:
            # Convertiamo in int per rimuovere eventuali decimali (es. 1001.0 -> 1001)
            codice_int = int(float(codice_grezzo)) 
            codice_numerico = str(codice_int).zfill(6)
        except ValueError:
            # Se il codice non è un numero valido (es. testo spurio nelle note a fine file), salta la riga
            continue
        
        # Applichiamo la funzione di normalizzazione testo che abbiamo creato prima
        nome_normalizzato = normalizza_testo(nome_originale)
        
        valori_da_inserire.append((nome_originale, codice_numerico, nome_normalizzato))
        
    print(f"File elaborato correttamente. {len(valori_da_inserire)} comuni pronti per MySQL.")
    
    # Inserimento bulk efficiente
    cursor.executemany(query_insert, valori_da_inserire)
    db.commit()
    
    print(f"Importazione completata! Inseriti {cursor.rowcount} comuni.")
    cursor.close()
    db.close()

    flash(f"Importazione completata con successo! Inseriti {len(valori_da_inserire)} comuni.", "success")
    # Sostituisci 'index' con il nome della funzione della tua pagina di amministrazione
    return redirect(url_for('home.index'))
    
def normalizza_testo(testo):
    """Rimuove accenti, spazi extra, apostrofi e rende tutto minuscolo"""
    if not testo or pd.isna(testo):
        return ""
    # Converti in stringa e pulisci spazi iniziali/finali
    t = str(testo).strip().lower()
    # Sostituisci l'apostrofo con uno spazio o rimuovilo a seconda dello standard (es: nell'emilia -> nell emilia)
    t = t.replace("'", " ").replace("’", " ")
    # Rimuove gli accenti (es. à -> a)
    t = "".join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn')
    # Sostituisci spazi multipli con uno spazio singolo
    t = re.sub(r'\s+', ' ', t).strip()
    return t

