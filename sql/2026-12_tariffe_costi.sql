-- Tariffe per la valorizzazione dei costi nel report "Ricavi vs Costi"
-- Da eseguire una sola volta sul DB di test e su artincloud_prod.
ALTER TABLE people ADD COLUMN costo_orario DECIMAL(10,2) NULL;
ALTER TABLE tool   ADD COLUMN costo_orario DECIMAL(10,2) NULL,
                   ADD COLUMN costo_km     DECIMAL(10,2) NULL;
