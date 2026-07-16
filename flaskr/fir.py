from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, current_app, jsonify, json, session
)
from flask_paginate import Pagination, get_page_args, get_page_parameter
from werkzeug.exceptions import abort

from flaskr.auth import login_required
from flaskr.db import get_db
from flask import send_file, send_from_directory
import requests
import base64
import hashlib
import jwt
import time
import uuid
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import Encoding
from cryptography import x509
import os
import fitz  # PyMuPDF
from datetime import datetime
from zoneinfo import ZoneInfo
import re
import unicodedata
import difflib

def create_analog_fir(
            fir_date,prod_denom,prod_address,prod_cf, 
            prod_iscr_n,prod_iscr_type,site_desc,dest_denom,dest_address,dest_cf,
            dest_act,dest_auth_n, 
            dest_auth_type,trasp_denom,trasp_cf,trasp_iscr_n, weight,
            license_plate_tractor,license_plate_trailer,
            driver_name, driver_surname,transp_date,transp_time):
        driver = f"{driver_surname} {driver_name}"
        returnTuple = authorize('POST')
        headers = returnTuple[0]
        cert = returnTuple[1]
        current_app.config.from_file("config.json", load=json.load)
        rentri_url = current_app.config["RENTRI_URL"]
        rentri_blocco = current_app.config["RENTRI_BLOCCO_VIRTUALE"]
        response = requests.post(rentri_url + "vidimazione-formulari/v1.0/" + rentri_blocco,
            headers=headers,
            cert=cert,
            verify=True) 
        if response.status_code != 202:
            msg = "Errore. Codice restituito dal RENTRY: " + str(response.status_code) + " - " + response.reason
            category = 'error'
            return("","",msg,category)
        data = response.json()
        tr_id = data["transazione_id"]
        returnTuple = authorize('GET')
        headers = returnTuple[0]
        cert = returnTuple[1]
        response = requests.get(f"{rentri_url}vidimazione-formulari/v1.0/{tr_id}/result",
            headers=headers,
            cert=cert,
            verify=True)
        if response.status_code != 200:
            msg = "Errore. Codice restituito dal RENTRY: " + str(response.status_code) + " - " + response.reason
            category = 'error'
            return("","",msg,category)
        data = response.json()
        numero_fir = data.get("esito").get("numero_fir")
        progressivo = data.get("esito").get("progressivo")
        codice_blocco = data.get("esito").get("codice_blocco")
        returnTuple = authorize('GET')
        headers = returnTuple[0]
        cert = returnTuple[1]
        response = requests.get(f"{rentri_url}vidimazione-formulari/v1.0/{codice_blocco}/{progressivo}/pdf",
            headers=headers,
            cert=cert,
            verify=True)
        if response.status_code != 200:
            msg = "Errore. Codice restituito dal RENTRY: " + str(response.status_code) + " - " + response.reason
            category = 'error'
            return("","",msg,category)
        # Estrai i dati dalla risposta JSON
        data = response.json()
        nome_file = data.get("nome_file")
        mime = data.get("mime")
        content_base64 = data.get("content")
        # Controllo di sicurezza
        if not content_base64:
            msg = "Errore: contenuto PDF mancante."
            category = 'error'
            return("","",msg,category)
        # Decodifica da Base64 a bytes
        file_bytes = base64.b64decode(content_base64)
        # Percorso di salvataggio (es. in una cartella 'downloads' nel progetto Flask)
        #current_app.config.from_file("config.json", load=json.load)
        path = current_app.config["WS_PATH"]
        output_path = os.path.join(path, nome_file)
        # Scrivi il file nel file system
        with open(output_path, "wb") as f:
            f.write(file_bytes)

        # Apri il PDF
        doc = fitz.open(output_path)
        #Elimina la terza pagina perché non usata e opzionale
        doc.delete_page(2)
        # Scegli su quale pagina scrivere (es. la prima)
        page = doc[0]  # attenzione: è zero-based (0 = prima pagina)
        # Scrivi del testo alla posizione (x, y)
        # Le coordinate sono in punti; 1 cm = circa 29 punti (28,57)
        page.insert_text(
            (365, 47),  # coordinate in punti
            fir_date,  # Data formulario .strftime("%d/%m/%Y")
            fontsize=10,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 83),  # coordinate X, Y in punti
            prod_denom,  # Denominazione produttore
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 108),  # coordinate in punti
            prod_address,  # Unità locale
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 119),  # coordinate in punti
            site_desc,  # luogo di produzione
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 137),  # coordinate in punti
            prod_cf,  # Codice fiscale produttore
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (365, 137),  # coordinate in punti
            prod_iscr_n,  # N. iscrizione albo gestori ambientali
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (365, 151),  # coordinate in punti
            prod_iscr_type,  # Tipo di iscrizione albo gestori ambientali
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 179),  # coordinate in punti
            dest_denom,  # Denominazione destinatario
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 204),  # coordinate in punti
            dest_address,  # Unità locale destinatario
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 218),  # coordinate in punti
            dest_cf,  # C.F destinatario
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (510, 218),  # coordinate in punti
            dest_act,  # Attività destinatario (n. dopo la R)
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 233),  # coordinate in punti
            dest_auth_n,  # N. autorizz. destinatario
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (365, 233),  # coordinate in punti
            dest_auth_type,  # Tipo autorizz. destinatario
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 263),  # coordinate in punti
            trasp_denom,  # Denominazione trsportatore
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 290),  # coordinate in punti
            trasp_cf,  # C.F. trasportatore
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (365, 290),  # coordinate in punti
            trasp_iscr_n,  # N. iscrizione albo gest. amb. trasportatore
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (543, 354),  # coordinate in punti
            "X",  # Provenienza rifiuto: Speciale
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 368),  # coordinate in punti
            "20.02.01",  # Codice rifiuto EER
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (233, 368),  # coordinate in punti
            "solido",  # Stato fisico rifiuto
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 382),  # coordinate in punti
            "Rifiuti biodegradabili",  # Descrizione rifiuto EER
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (112, 399),  # coordinate in punti
            str(weight),  # Peso rifiuti
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (218, 399),  # coordinate in punti
            "X",  # Unità di misura Kg
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (543, 399),  # coordinate in punti
            "X",  # Alla rinfusa
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (98, 495),  # coordinate in punti
            license_plate_tractor,  # Targa automezzo
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (210, 495),  # coordinate in punti
            license_plate_trailer,  # Targa rimorchio
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (98, 538),  # coordinate in punti
            driver,  # Cognome e nome conducente
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (365, 538),  # coordinate in punti
            transp_date,  # Data inizio trasporto
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        page.insert_text(
            (510, 538),  # coordinate in punti
            transp_time,  # Ora inizio trasporto
            fontsize=8,
            fontname="helv",  # Helvetica
            color=(0, 0, 0),  # nero (RGB da 0 a 1)
        )
        # Salva il file modificato
        doc.save(output_path, incremental=True, encryption=fitz.PDF_ENCRYPT_KEEP)
        doc.close()
        msg = f"FIR {numero_fir} generato con successo."
        category = 'info'
        return (path, nome_file, msg, category)

def create_digital_fir(
            fir_date,prod_denom,prod_address,prod_cf, 
            prod_iscr_n,prod_iscr_type,site_desc,site_city,dest_denom,dest_address,dest_istat_code,dest_cf,
            dest_act,dest_auth_n, 
            dest_auth_type,trasp_denom,trasp_cf,trasp_iscr_n, weight,
            license_plate_tractor,license_plate_trailer,
            driver_name, driver_surname,transp_date,transp_time):
        print("create_digital_fir")
        returnTuple = authorize('POST')
        headers = returnTuple[0]
        cert = returnTuple[1]
        current_app.config.from_file("config.json", load=json.load)
        rentri_url = current_app.config["RENTRI_URL"]
        rentri_blocco = current_app.config["RENTRI_BLOCCO_VIRTUALE"]
        num_iscr_sito = current_app.config["RENTRI_NUMERO_ISCRIZIONE"]
        comune_tuple = get_codice_istat(site_city)
        comune_id = comune_tuple[0]
        print(f"comune_id: {comune_id}")
        if comune_id == "NON_TROVATO":
            msg = "Errore: il codice ISTAT del comune del luogo di produzione non è stato trovato.S"
            category = 'error'
            return("","",msg,category)

        # Converti da DD/MM/YYYY a YYYY-MM-DD e aggiungi il fuso orario 
        transp_datetime_obj = datetime.strptime(transp_date + " " + transp_time, "%d/%m/%Y %H:%M")
        fuso_utc = ZoneInfo("UTC")
        data_roma = transp_datetime_obj.replace(tzinfo=ZoneInfo("Europe/Rome"))
        data_utc = data_roma.astimezone(fuso_utc)
        dt_str = data_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        #print(f"dt_str: {dt_str}")
                    
        fir_payload = {
                "num_iscr_sito": num_iscr_sito,
                "dati_partenza": {
                    "produttore": {
                        "denominazione": prod_denom,
                        "codice_fiscale": prod_cf,
                        "indirizzo": {
                            "citta": {"comune_id": "016132"},
                            "indirizzo": prod_address
                        },
                        "luogo_produzione": {
                            "citta": {"comune_id": comune_id},
                            "indirizzo": site_desc
                        }
                    },
                    "destinatario": {
                        "denominazione": dest_denom,
                        "codice_fiscale": dest_cf,
                        "indirizzo": {
                            "citta": {"comune_id": dest_istat_code},
                            "indirizzo": dest_address
                        },
                        "attivita": dest_act
                    },
                    "trasportatori": [
                        {
                            "denominazione": trasp_denom,
                            "codice_fiscale": trasp_cf,
                            "tipo_trasporto": "Terrestre"
                        }
                    ],
                    "rifiuto": {
                        "codice_eer": "200201",
                        "descrizione": "Rifiuti biodegradabili",
                        "provenienza": "S",
                        "caratteristiche_chimico_fisiche": "Solido",
                        "stato_fisico": "S",
                        "quantita": {
                            "valore": weight,
                            "unita_misura": "kg"
                        },
                        "rinfusa": True
                    }
                }, 
                "dati_trasporto_partenza": {
                    "conducente": {
                        "nome": driver_name,
                        "cognome": driver_surname
                    },
                    "targa_automezzo": license_plate_tractor,
                    "targa_rimorchio": license_plate_trailer, 
                    "data_ora_inizio_trasporto": dt_str  # es. "2026-06-30T14:30:00Z"
                }
            }
        # 1. Generiamo gli header passando il dizionario dei dati per fare il Digest corretto
        
        returnTuple = authorize('POST',payload=fir_payload)
        headers = returnTuple[0]
        cert = returnTuple[1]
        #endpoint = rentri_url + "formulari/v1.0/" + rentri_blocco
        endpoint = rentri_url + "formulari/v1.0"
        print(f"endpoint: {endpoint}")
        query_params = { "codice_blocco": rentri_blocco }
        # 2. Trasformiamo in stringa compatta per l'invio
        body_compresso = json.dumps(fir_payload, separators=(',', ':'))
        # 3. Inviamo usando data= per essere sicuri che coincida al 100% con il Digest
        response = requests.post(endpoint,
            headers=headers,data=body_compresso,params=query_params,cert=cert,verify=True)
        if response.status_code != 202:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nella creazione del FIR digitale."
            category = 'error'
            return("","",msg,category)
        data = response.json()
        tr_id = data["transazione_id"]
        print(f"tr_id: {tr_id}")
        
        #Legge il risultato della transazione
        returnTuple = authorize('GET')
        headers = returnTuple[0]
        cert = returnTuple[1]
        response = requests.get(f"{rentri_url}formulari/v1.0/{tr_id}/result",
            headers=headers,cert=cert,verify=True)
        if response.status_code != 200:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nel recupero del risultato del FIR digitale."
            category = 'error'
            return("","",msg,category)
        data = response.json()
        print(f"get POST result data (response.json): {data}")
        numero_fir = data.get("esito").get("numero_fir")
        print(f"numero_fir: {numero_fir}")
        #Leggo il dettaglio del FIR
        returnTuple = authorize('GET')
        headers = returnTuple[0]
        cert = returnTuple[1]
        response = requests.get(f"{rentri_url}formulari/v1.0/{numero_fir}",
            headers=headers,cert=cert,verify=True)
        if response.status_code != 200:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nel recupero del dettaglio del FIR digitale."
            category = 'error'
            return("","",msg,category)
        # Estrai i dati dalla risposta JSON
        data = response.json()
        #print(f"get FIR detail data (response.json): {data}")

        #Processo di firma del FIR digitale
        #---------------------------
        # Carica il certificato .cer (chiave pubblica del sigillo RENTRI)
        cert_path = current_app.config["RENTRI_CERT_PATH"]
        print(f"cert_path: {cert_path}")
        nome_file = "04721650168.cer"
        cert_file = os.path.join(cert_path, nome_file)
        with open(cert_file, "rb") as f:
            cer_data = f.read()
        try:
            cert_obj = x509.load_der_x509_certificate(cer_data)
        except Exception:
            cert_obj = x509.load_pem_x509_certificate(cer_data)
        certificato_b64 = base64.b64encode(cert_obj.public_bytes(Encoding.DER)).decode()
        credentials_id = current_app.config["RENTRI_CREDENTIALS_ID"]
        #Richiesta hash al Rentri
        hash_payload = {"certificato": certificato_b64}
        body_compresso = json.dumps(hash_payload, separators=(',', ':'))
        returnTuple = authorize('POST',payload=hash_payload)
        headers = returnTuple[0]
        cert = returnTuple[1]
        endpoint = f"{rentri_url}formulari/v1.0/{numero_fir}/hash"
        print(f"endpoint: {endpoint}")
        response = requests.post(endpoint,
            headers=headers,data=body_compresso,cert=cert,verify=True)
        if response.status_code != 202:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nel calcolo del hash per la firma."
            category = 'error'
            return("","",msg,category)
        data = response.json()
        tr_id = data["transazione_id"]
        print(f"tr_id: {tr_id}")
        #Legge il risultato della transazione
        time.sleep(5)
        returnTuple = authorize('GET',payload=None)
        headers = returnTuple[0]
        cert = returnTuple[1]
        response = requests.get(f"{rentri_url}formulari/v1.0/{tr_id}/result",
            headers=headers,cert=cert,verify=True)
        if response.status_code != 200:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nel recupero del hash."
            return("","",msg)
        data = response.json()
        #print(f"hash data (response.json): {data}")
        hash_algorithm = data.get("esito").get("hash_algorithm")
        digest_to_sign = data.get("esito").get("digest_to_sign")
        token = data.get("esito").get("token")
        versione = data.get("esito").get("versione")
        print(f"hash_algorithm: {hash_algorithm} - versione: {versione}")
        print(f"token.len: {len(token)} - digest_to_sign.len: {len(digest_to_sign)}")

        #Firma del FIR digitale col certificato RENTRI
        #In teoria si potrebbe usare una firma certificata esterna
        
        #Prima si chiede l'autorizzazione alla firma, che avverrà dal dispositivo
        payload = {
            "credentials_id": credentials_id,
            "num_signatures": 1,
            "hashes": [digest_to_sign],
            "hash_algo": "2.16.840.1.101.3.4.2.1",
            "description": "firma digitale FIR"
            }
        
        body_compresso = json.dumps(payload, separators=(',', ':'))
        returnTuple = authorize('POST',payload=payload)
        headers = returnTuple[0]
        cert = returnTuple[1]
        endpoint = f"{rentri_url}ca-rentri/v1.0/credentials/authorize"
        print(f"endpoint: {endpoint}")
        response = requests.post(endpoint,
            headers=headers,data=body_compresso,cert=cert,verify=True)
        if response.status_code != 200:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nella richiesta di autorizzazione per la firma."
            return("","",msg)
        data = response.json()
        sad = data["sad"]
        handle = data["handle"]
        expires_in = data["expires_in"]
        #print(f"sad: {sad} - handle: {handle} - expires_in: {str(expires_in)}")

        #Polling ciclico finché il dispositivo non autorizza o c'è un errore o time-out
        returnTuple = authorize('GET', payload=None)
        headers = returnTuple[0]
        cert = returnTuple[1]
        response = requests.get(f"{rentri_url}ca-rentri/v1.0/credentials/authorize-check/{handle}",
                headers=headers,
                cert=cert,
                verify=True) 
        retry = 0
        while response.status_code == 202 and retry < 30 :
            returnTuple = authorize('GET', payload=None)
            headers = returnTuple[0]
            cert = returnTuple[1]
            response = requests.get(f"{rentri_url}ca-rentri/v1.0/credentials/authorize-check/{handle}",
                headers=headers,
                cert=cert,
                verify=True)     
            print(f"retry: {retry}")
            time.sleep(2)
            retry += 1
        if response.status_code != 200:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore: nessuna autorizzazione pervenuta dal dispositivo. "
            category = 'error'
            return("","",msg,category)
        data = response.json()
        sad = data["sad"]
        handle = data["handle"]
        expires_in = data["expires_in"]
        #print(f"sad: {sad} - handle: {handle} - expires_in: {str(expires_in)}")
        
        #Firma digitale del FIR
        payload = {
            "credentials_id": credentials_id,
            "sad": sad,
            "hashes": [digest_to_sign],
            "sign_algo": "1.2.840.10045.4.3.2"
            }
        
        body_compresso = json.dumps(payload, separators=(',', ':'))
        returnTuple = authorize('POST',payload=payload)
        headers = returnTuple[0]
        cert = returnTuple[1]
        endpoint = f"{rentri_url}ca-rentri/v1.0/signatures/sign-hash"
        print(f"endpoint: {endpoint}")
        response = requests.post(endpoint,
            headers=headers,data=body_compresso,cert=cert,verify=True)
        if response.status_code != 200:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nella firma digitale del FIR."
            return("","",msg)
        data = response.json()
        signatures = data["signatures"]
        #print(f"signatures: {signatures}")

        #Acquisizione firma  nel FIR
        payload = {
            "certificato": certificato_b64,
            "token": token,
            "firma": signatures[0]
            }
        body_compresso = json.dumps(payload, separators=(',', ':'))
        returnTuple = authorize('POST',payload=payload)
        headers = returnTuple[0]
        cert = returnTuple[1]
        endpoint = f"{rentri_url}formulari/v1.0/{numero_fir}/acquisizione-firma"
        print(f"endpoint: {endpoint}")
        response = requests.post(endpoint,
            headers=headers,data=body_compresso,cert=cert,verify=True)
        if response.status_code != 202:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nell'acquisizione della firma del FIR."
            return("","",msg)
        data = response.json()
        tr_id = data["transazione_id"]
        print(f"tr_id: {tr_id}")
        #Legge il risultato della transazione
        time.sleep(5)
        returnTuple = authorize('GET')
        headers = returnTuple[0]
        cert = returnTuple[1]
        response = requests.get(f"{rentri_url}formulari/v1.0/{tr_id}/result",
            headers=headers,cert=cert,verify=True)
        if response.status_code != 200:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nel recupero del risultato acquisizione firma."
            return("","",msg)
        data = response.json()
        #print(f"get POST acquisizione-firma result data (response.json): {data}")

        #Leggo lo stato del FIR dopo la firma
        returnTuple = authorize('GET', payload=None)
        headers = returnTuple[0]
        cert = returnTuple[1]
        response = requests.get(f"{rentri_url}formulari/v1.0/{numero_fir}/stato",
            headers=headers,cert=cert,verify=True)
        if response.status_code != 200:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nella lettura dello stato del FIR digitale."
            return("","",msg)
        data = response.json()
        print(f"stato FIR data (response.json): {data}")
        stato_formulario = data.get("stato_formulario")
        versione = data.get("versione")
        print(f"stato_formulario: {stato_formulario} - versione: {versione}")

        #Download della copia PDF
        returnTuple = authorize('GET')
        headers = returnTuple[0]
        cert = returnTuple[1]
        response = requests.get(f"{rentri_url}formulari/v1.0/{numero_fir}/pdf",
            headers=headers,
            cert=cert,
            verify=True)
        if response.status_code != 200:
            get_rentri_error(response.status_code,response.json())            
            msg = "Errore nella lettura del PDF del FIR digitale"
            return("","",msg)
        # Estrai i dati dalla risposta JSON
        data = response.json()
        nome_file = data.get("nome_file")
        #mime = data.get("mime")
        content_base64 = data.get("content")
        # Controllo di sicurezza
        if not content_base64:
            flash("Errore: contenuto PDF mancante.")
            return render_template('rentri/index.html')
        # Decodifica da Base64 a bytes
        file_bytes = base64.b64decode(content_base64)
        # Percorso di salvataggio (es. in una cartella 'downloads' nel progetto Flask)
        #current_app.config.from_file("config.json", load=json.load)
        path = current_app.config["WS_PATH"]
        output_path = os.path.join(path, nome_file)
        print(f"path: {path} - nome_file: {nome_file}")
        # Scrivi il file nel file system
        with open(output_path, "wb") as f:
            f.write(file_bytes)
        
        msg = f"FIR {numero_fir} generato con successo."
        category = 'info'
        return (path, nome_file, msg, category)

def authorize(method, payload=None):
    print(f"authorize method: {method}")
    current_app.config.from_file("config.json", load=json.load)
    cert_path = current_app.config["RENTRI_CERT_PATH"]
    cert_file = current_app.config["RENTRI_CERT_FILE"]
    key_file = current_app.config["RENTRI_KEY_FILE"]
    CERT_FILE = cert_path + cert_file
    KEY_FILE = cert_path + key_file
    api_audience = current_app.config["RENTRI_API_AUDIENCE"]
    
    print(f"{CERT_FILE} - {KEY_FILE} - {api_audience}")
    cert = (CERT_FILE, KEY_FILE)

    # === 1. GESTIONE DEL BODY PER IL DIGEST ===
    if payload is not None:
        BODY = json.dumps(payload, separators=(',', ':'))
    else:
        BODY = ""

    # === 2. CARICA CERTIFICATO E CHIAVE PRIVATA ===
    with open(CERT_FILE, "rb") as cert_file_obj:
        cert_data = cert_file_obj.read()
        cert_obj = x509.load_pem_x509_certificate(cert_data)
        cert_b64 = base64.b64encode(cert_obj.public_bytes(serialization.Encoding.DER)).decode("utf-8")
        
    with open(KEY_FILE, "rb") as key_file_obj:
        private_key = serialization.load_pem_private_key(key_file_obj.read(), password=None)
        
    # === 3. GENERA IL JWT PER Authorization (Bearer) ===
    now = int(time.time())
    
    jwt_payload = {
        "iss": "04721650168",
        "aud": api_audience,  # Costante
        "exp": now + 300,
        "jti": str(uuid.uuid4())
    }
    auth_headers = {
        "alg": "ES256",
        "typ": "JWT",
        "x5c": [cert_b64]
    }
    jwt_token = jwt.encode(jwt_payload, private_key, algorithm="ES256", headers=auth_headers)
    
    # === 4. GENERA DIGEST SHA-256 ===
    digest_value = base64.b64encode(hashlib.sha256(BODY.encode('utf-8')).digest()).decode("utf-8")
    digest_header = f"SHA-256={digest_value}"
    
    # === 5. COSTRUISCI Agid-JWT-Signature ===
    # Prepariamo i signed_headers di base (il Digest c'è sempre)
    signed_headers_list = [
        {"Digest": digest_header}
    ]
    
    # Se è una POST, AgID richiede tassativamente di firmare anche il Content-Type
    if method == 'POST':
        signed_headers_list.append({"Content-Type": "application/json"})
    
    signature_payload = {
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": str(uuid.uuid4()),
        "iss": "04721650168",
        "aud": api_audience,
        "identificativo": "04721650168",
        "signed_headers": signed_headers_list  # <--- Usiamo la lista dinamica
    }
    agid_jwt_signature = jwt.encode(signature_payload, private_key, algorithm="ES256", headers=auth_headers)    
    
    # === 6. COSTRUZIONE HEADERS CORRETTI ===
    base_headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Digest": digest_header,
        "Agid-JWT-Signature": agid_jwt_signature,
        "X-Codice-Fiscale": "04721650168"
    }

    if method == 'POST':
        base_headers["Content-Type"] = "application/json"
    else:
        base_headers["Accept"] = "application/json, application/problem+json"
        
    return (base_headers, cert)

def get_rentri_error(status_code,error_data):
    print(json.dumps(error_data))
    dettaglio_errore = ""
    try:
        # Il RENTRI restituisce un JSON con la struttura dell'errore
        # Lo standard RFC 7807 usa campi come 'detail', 'title' o 'errors'
        dettaglio_errore = error_data.get("detail") or error_data.get("title") or str(error_data)
    except Exception:
        # Se non è un JSON, prendiamo il testo grezzo (es. HTML o stringa)
            dettaglio_errore = error_data.text[:500] # Limita a 500 caratteri per evitare flash troppo grandi
    print("--- DETTAGLIO ERRORE RENTRI ---")
    print(dettaglio_errore) 
    print(f"Errore: {status_code} - {dettaglio_errore}")
    print("-------------------------------------")

def get_codice_istat(site_city):
    """Stessa identica funzione usata per l'importazione"""
    if not site_city: return ""
    t = str(site_city).strip().lower()
    t = t.replace("'", " ").replace("’", " ")
    t = "".join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn')
    comune_normalizzato = re.sub(r'\s+', ' ', t).strip()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    query_esatta = "SELECT comune, codice_istat FROM anagrafica_comuni WHERE comune_normalizzato = %s"
    cursor.execute(query_esatta, (comune_normalizzato,))
    risultato = cursor.fetchone()
    if risultato:
        cursor.close()
        db.close()
        return risultato['codice_istat'], risultato['comune'], "Esatto"
    # 3. Se fallisce, tiriamo fuori TUTTI i comuni dal DB per il confronto Fuzzy
    cursor.execute("SELECT comune, codice_istat, comune_normalizzato FROM anagrafica_comuni")
    tutti_i_comuni = cursor.fetchall()
    cursor.close()
    db.close()
    
    # Creiamo un dizionario di supporto { nome_normalizzato: {comune_originale, codice} }
    mappa_comuni = {c['comune_normalizzato']: c for c in tutti_i_comuni}
    
    # 4. Applichiamo il Fuzzy Matching nativo di Python
    # get_close_matches(stringa_da_cercare, lista_di_possibilita, n_risultati, cutoff/soglia_somiglianza)
    # cutoff=0.6 significa somiglianza al 60%
    match_trovati = difflib.get_close_matches(comune_normalizzato, mappa_comuni.keys(), n=1, cutoff=0.6)
    
    if match_trovati:
        miglior_match_normalizzato = match_trovati[0]
        dati_comune = mappa_comuni[miglior_match_normalizzato]
        return dati_comune['codice_istat'], dati_comune['comune'], "Fuzzy"
        
    return "NON_TROVATO", None, None
