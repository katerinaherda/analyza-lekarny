# Analýza potenciálu lékáren

Tento projekt je **Python skript** (`analyza.py`), který provádí geografickou a demografickou analýzu za účelem nalezení **nejvhodnějších a právně nezávadných lokalit** pro zřízení nových lékáren v České republice.

Analýza respektuje jak **legislativní limit počtu lékáren** (dle počtu obyvatel obce), tak i **prostorová omezení (ochranná zóna 400 m)** od stávajících lékáren.

## Požadavky

* **Python 3.x**
* **Knihovny:**
    * `pandas`
    * `geopandas`
    * `numpy`
    * `shapely`
* **Datové soubory:** Všechny uvedené soubory musí být umístěny ve správných cestách.

## Spuštění

1.  Před spuštěním je třeba mít nainstalované všechny požadované knihovny a správně umístěné vstupní datové soubory (je potřeba změnit cesty k souborům v souboru analyza.py)
2.  Spusťte skript z příkazové řádky (ideálně v aktivovaném virtuálním prostředí): `python analyza.py`