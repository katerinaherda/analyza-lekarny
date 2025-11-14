import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, MultiPolygon
import numpy as np 

# --- KROK 1: NAČÍTÁNÍ VSTUPNÍCH DAT (LÉKÁRNY) ---
lekarny_df = pd.read_csv('lekarny.csv')
lekarny_gdf = gpd.GeoDataFrame(
    lekarny_df, 
    geometry=gpd.points_from_xy(lekarny_df.lng, lekarny_df.lat),
    crs="EPSG:4326"
)
print(f"Načteno {len(lekarny_gdf)} lékáren.")


# --- KROK 2: NAČÍTÁNÍ GEOMETRIE OBCÍ ---
try:
    obce_gdf_mapy = gpd.read_file(r'C:\Lekarny_Analyza\polygony-obce/OBCE_P.shp', encoding='Windows-1250')
    obce_gdf_mapy = obce_gdf_mapy.to_crs(epsg=4326) 
    print(f"Načteno {len(obce_gdf_mapy)} geometrií obcí.")
    print("Dostupné sloupce v RÚIAN datech:", obce_gdf_mapy.columns.tolist())
except Exception as e:
    print(f"CHYBA při načítání RÚIAN dat (OBCE_P.shp). Zkontrolujte cestu a název souboru. Chyba: {e}")


# --- KROK 3: NAČÍTÁNÍ ZSJ DAT (PRO ZASTAVĚNOU PLOCHU) ---
try:
    # ZSJ data načítáme a rovnou převádíme do 5514 pro pozdější prostorové operace
    ruian_zsj = gpd.read_file(r'C:\Lekarny_Analyza\polygony-obce/ZSJ_P.shp', encoding='Windows-1250')
    # převod geometrie do souřadnicového systému - český národní souřadnicový systém pro RÚIAN data
    ruian_zsj = ruian_zsj.to_crs(epsg=5514) 
    # print(ruian_zsj['OBEC_KOD'].head())
    print(f"Načteno {len(ruian_zsj)} ZSJ geometrií.")
except Exception as e:
    print(f"CHYBA při načítání ZSJ dat (ZSJ_P.shp). Zkontrolujte cestu. Chyba: {e}")


# --- KROK 4: PŘÍPRAVA DEMOGRAFICKÝCH DAT ---
obce_data = pd.read_csv('obce.csv', dtype={'kod_obec': str})

# Spojení lékáren s obcemi
# Ke každé lékárně najdi, v jaké obci se nachází, podle toho, že její bod leží uvnitř polygonu obce, a přidej k ní kód této obce
lekarny_s_obcemi = gpd.sjoin(lekarny_gdf, obce_gdf_mapy[['KOD', 'geometry']], how="left", predicate='within')

# Součet stávajících lékáren na obec
aktualni_lekarny = lekarny_s_obcemi.groupby('KOD').size().reset_index(name='Aktualni_Pocet_Lekaren')
aktualni_lekarny.rename(columns={'KOD': 'kod_obec'}, inplace=True)

# Spojení demografie a počtu lékáren
master_obce_df = obce_data.merge(aktualni_lekarny, on='kod_obec', how='left').fillna(0)
master_obce_df['Aktualni_Pocet_Lekaren'] = master_obce_df['Aktualni_Pocet_Lekaren'].astype(int)

print("\n--- DEMOGRAFICKÁ DATA PŘIPRAVENA ---")
print(master_obce_df.head())


# --- KROK 5: VÝPOČET LEGISLATIVNÍHO POTENCIÁLU ---
def vypocet_max_limitu(row):
    obyvatel = row['pocet_obyv']
    if obyvatel < 5000:
        return 1
    else:
        return np.floor(obyvatel / 3000)

master_obce_df['Max_Legis_Lek'] = master_obce_df.apply(vypocet_max_limitu, axis=1)
master_obce_df['Volny_Potencial'] = master_obce_df['Max_Legis_Lek'] - master_obce_df['Aktualni_Pocet_Lekaren']
master_obce_df['Volny_Potencial'] = master_obce_df['Volny_Potencial'].astype(int)

# Filtrování obcí s kladným potenciálem
cilove_obce_df = master_obce_df[master_obce_df['Volny_Potencial'] > 0]
print(cilove_obce_df['kod_obec'].head())

print("\n--- LEGISLATIVNÍ POTENCIÁL VYPOČTEN ---")
print(f"Celkový počet obcí s kladným potenciálem (demograficky): {len(cilove_obce_df)}")
print(cilove_obce_df[['nazev', 'pocet_obyv', 'Aktualni_Pocet_Lekaren', 'Max_Legis_Lek', 'Volny_Potencial']].head(10))


# --- KROK 6: PŘÍPRAVA GEO-DAT PRO PROSTOROVOU ANALÝZU ---

# 6a. Příprava lékáren (transformace)
lekarny_v_cilovych_obcich = lekarny_s_obcemi[
    lekarny_s_obcemi['KOD'].isin(cilove_obce_df['kod_obec'])
].copy()
lekarny_5514 = lekarny_v_cilovych_obcich.to_crs(epsg=5514)

# 6b. Příprava ZSJ pro zastavěné území - kompletni tabulka viz zsj-kody-kategorie.csv
ZASTAVENE_KODY = ["1", "4", "5", "11", "13", "14"]

ruian_zsj['OBEC_KOD'] = ruian_zsj['OBEC_KOD'].astype(str).str.strip()
cilove_obce_df['kod_obec'] = cilove_obce_df['kod_obec'].astype(str).str.strip()

cilove_zastavene_zsj_5514 = ruian_zsj[
    (ruian_zsj['CHAR_KOD'].isin(ZASTAVENE_KODY)) &
    (ruian_zsj['OBEC_KOD'].isin(cilove_obce_df['kod_obec']))
].copy()


print(f"Zjištěno {len(cilove_zastavene_zsj_5514)} cílových ZSJ se zastavěným územím k analýze.")


# Podívej se, jestli vůbec existují ZSJ v cílových obcích
cilove_obce_kody = set(cilove_obce_df['kod_obec'])
zsj_obce_kody = set(ruian_zsj['OBEC_KOD'])
print("Počet cílových obcí:", len(cilove_obce_kody))
print("Počet ZSJ obcí:", len(zsj_obce_kody))
print("Počet obcí s ZSJ, které jsou zároveň cílové:", len(cilove_obce_kody & zsj_obce_kody))

# Zkontroluj unikátní CHAR_KODy
print("Unikátní CHAR_KOD v ZSJ:", ruian_zsj['CHAR_KOD'].unique())

# 6c. Geometrie celých obcí (Potřeba pro finální GeoJSON výstup)
cilove_obce_mapy = obce_gdf_mapy[
    obce_gdf_mapy['KOD'].isin(cilove_obce_df['kod_obec'])
].copy()

# Globální proměnná pro body, aby byla dostupná v KROKU 13
doporucene_body_gdf = gpd.GeoDataFrame(pd.DataFrame(columns=['OBEC_KOD']), geometry=[], crs="EPSG:4326")


# --- KROK 10: VÝPOČET OCHRANÝCH ZÓN A REALISTICKÉ VOLNÉ PLOCHY + GENERACE BODŮ ---

# DŮLEŽITÁ KONTROLA: Zda je co analyzovat (kontrolujeme cílové ZSJ)
if cilove_zastavene_zsj_5514.empty:
    print("\nŽádné ZSJ se zastavěným územím v obcích s demografickým potenciálem. Přeskočeno prostorová analýza.")
    volna_plocha_dle_obce = pd.DataFrame(columns=['KOD', 'Volna_Plocha_km2'])

else:
    # 1. Vytvoření 400m kruhových zón
    if lekarny_5514.empty:
        print("Upozornění: V cílových obcích nejsou žádné stávající lékárny, ochranné zóny budou prázdné.")
        sjednocene_zony = MultiPolygon() 
    else:
        ochranne_zony = lekarny_5514.geometry.buffer(400)
        sjednocene_zony = ochranne_zony.union_all()
    
    ochranne_zony_gdf = gpd.GeoDataFrame(geometry=[sjednocene_zony], crs='EPSG:5514')

    # 2. Odčítání (Difference) - Získáme polygony volné plochy
    volna_plocha = gpd.overlay(
        cilove_zastavene_zsj_5514, 
        ochranne_zony_gdf, 
        how='difference'
    )
    
    # --------------------------------------------------------------------------------
    # 3. VÝPOČET PŘESNÝCH LOKACÍ (BODY) PRO EXPORT
    # Získáme bod (centroid) pro každý polygon volné plochy
    doporucene_body_raw = volna_plocha.copy()
    
    if not doporucene_body_raw.empty:
        # Použijeme representative_point, který vždy leží uvnitř polygonu
        doporucene_body_raw['geometry'] = doporucene_body_raw.geometry.apply(
            lambda geom: geom.representative_point() if geom.geom_type != 'Point' else geom
        )
        doporucene_body_raw = doporucene_body_raw.to_crs(epsg=4326) # WGS 84 pro export
        
        # Přiřazení ke globální proměnné
        doporucene_body_gdf = gpd.GeoDataFrame(
            doporucene_body_raw[['OBEC_KOD', 'geometry']], 
            crs="EPSG:4326"
        )
    # --------------------------------------------------------------------------------

    # 4. Agregace volné plochy zpět na úroveň OBCE (Dissolve) - Potřeba pro tabulkový výstup
    if not volna_plocha.empty:
        volna_plocha_dle_obce = volna_plocha.dissolve(by='OBEC_KOD', aggfunc='sum')
        volna_plocha_dle_obce['Volna_Plocha_km2'] = volna_plocha_dle_obce.geometry.area / 1_000_000
        volna_plocha_dle_obce = volna_plocha_dle_obce.reset_index()[['OBEC_KOD', 'Volna_Plocha_km2']].rename(columns={'OBEC_KOD': 'KOD'})
    else:
        volna_plocha_dle_obce = pd.DataFrame(columns=['KOD', 'Volna_Plocha_km2'])


# --- KROK 11: FINÁLNÍ SESTAVA DAT (Merge s výsledkem prostorové analýzy) ---
finalni_analyza = cilove_obce_df.merge(
    volna_plocha_dle_obce, 
    left_on='kod_obec', 
    right_on='KOD', 
    how='left'
).drop(columns=['KOD']).fillna({'Volna_Plocha_km2': 0})
finalni_analyza['Volna_Plocha_km2'] = finalni_analyza['Volna_Plocha_km2'].astype(float)


# --- KROK 12: FILTROVÁNÍ A EXPORT VÝSLEDKŮ ---
doporucene_obce = finalni_analyza[finalni_analyza['Volna_Plocha_km2'] > 0]
doporucene_obce = doporucene_obce.sort_values(by='Volny_Potencial', ascending=False)


print("\n--- FINÁLNÍ DOPORUČENÍ (DEMOGRAFIE + PROSTOR) ---")
print(f"Celkový počet obcí, kde existuje volný potenciál (Volná plocha > 0): {len(doporucene_obce)}")
print("\nTOP 10 DOPORUČENÝCH OBCÍ:")
print(doporucene_obce[[
    'nazev', 
    'pocet_obyv', 
    'Aktualni_Pocet_Lekaren', 
    'Max_Legis_Lek', 
    'Volny_Potencial',
    'Volna_Plocha_km2'
]].head(10))

doporucene_obce.to_csv('vysledky_analyzy.csv', index=False, encoding='utf-8')
print("\nVýsledná tabulka uložena do 'vysledky_analyzy.csv'")

# Příprava GeoJSON pro QGIS (POLYGONY)
doporucene_obce_geo = obce_gdf_mapy[
    obce_gdf_mapy['KOD'].isin(doporucene_obce['kod_obec'])
].copy()

doporucene_obce_final_geo = doporucene_obce_geo.merge(
    doporucene_obce, 
    left_on='KOD', 
    right_on='kod_obec', 
    how='left'
)

# Nový název pro GeoJSON obcí
doporucene_obce_final_geo.to_file("obce-s-volnym-potencialem.geojson", driver='GeoJSON', encoding='utf-8')

print("\nGeoJSON s polygony obcí připraven a uložen jako 'obce-s-volnym-potencialem.geojson'")


# --- KROK 13: FILTRACE A EXPORT DOPORUČENÝCH BODŮ (VČETNĚ VZDÁLENOSTI MEZI NOVÝMI) ---

if not doporucene_body_gdf.empty:
    # 1. Spojení bodů s potenciálem obcí
    doporucene_body_s_potencialem = doporucene_body_gdf.merge(
        doporucene_obce[['kod_obec', 'Volny_Potencial']], 
        left_on='OBEC_KOD', 
        right_on='kod_obec', 
        how='inner'
    ).drop(columns=['kod_obec']).to_crs(epsg=5514) # Převedeme do metrů (S-JTSK) pro buffer

    finalni_doporucene_body = gpd.GeoDataFrame()

    # Iterujeme přes každou obec s potenciálem
    for kod_obce, group in doporucene_body_s_potencialem.groupby('OBEC_KOD'):
        
        max_body = group['Volny_Potencial'].iloc[0] # Kolik bodů můžeme maximálně umístit
        kandidati = group.copy()
        vybrane_body_list = []
        
        # Iterativní výběr bodů s kontrolou vzdálenosti
        while len(vybrane_body_list) < max_body and not kandidati.empty:
            
            # Náhodně vybereme jeden bod z aktuálních kandidátů
            novy_bod = kandidati.sample(n=1, random_state=42)
            vybrane_body_list.append(novy_bod)
            
            # Vytvoříme 400m zónu kolem nově vybraného bodu
            ochranna_zona = novy_bod.geometry.buffer(400).union_all()
            
            # Odstraníme z kandidátů všechny body, které spadají do této zóny
            # Používáme index pro efektivnější odstranění
            body_v_zone = kandidati.within(ochranna_zona)
            kandidati = kandidati[~body_v_zone]

        if vybrane_body_list:
            finalni_doporucene_body = pd.concat([finalni_doporucene_body, gpd.GeoDataFrame(pd.concat(vybrane_body_list), crs=5514)])

    # Návrat k CRS pro export
    finalni_doporucene_body = finalni_doporucene_body.to_crs(epsg=4326)

    # 3. Export doporučených bodů
    finalni_doporucene_body.to_file(
        "navrh_umisteni_lekaren.geojson", 
        driver='GeoJSON', 
        encoding='utf-8'
    )
   
    print(f"\nGeoJSON s doporučenými BODY pro QGIS připraven. Vybráno {len(finalni_doporucene_body)} bodů (max. dle legislativního limitu).")

    # Volitelný export do CSV s Lat/Lng
    finalni_doporucene_body['Lat'] = finalni_doporucene_body.geometry.y
    finalni_doporucene_body['Lng'] = finalni_doporucene_body.geometry.x
    finalni_doporucene_body.drop(columns=['geometry']).to_csv(
        'doporucene_body_lekaren.csv', 
        index=False, 
        encoding='utf-8'
    )
    print("Soubor s doporučenými body v CSV formátu uložen jako 'doporucene_body_lekaren.csv'.")

else:
    print("\nŽádné body k doporučení (Volná plocha je nulová). GeoJSON body nebyly vygenerovány.")