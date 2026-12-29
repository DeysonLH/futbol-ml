"""Cada fuente escribe los clubes a su manera. Aquí se unen y se les da nombre, sigla y colores."""
import unicodedata

LIGAS = {
    "E0": {"nombre": "Premier League", "pais": "Inglaterra", "carpeta": "ENG_1_premier-league"},
    "SP1": {"nombre": "LaLiga", "pais": "España", "carpeta": "ESP_1_la-liga"},
    "I1": {"nombre": "Serie A", "pais": "Italia", "carpeta": "ITA_1_serie-a"},
    "D1": {"nombre": "Bundesliga", "pais": "Alemania", "carpeta": "GER_1_bundesliga"},
    "F1": {"nombre": "Ligue 1", "pais": "Francia", "carpeta": "FRA_1_ligue-1"},
}

# clave del historial | nombre visible | sigla | color principal | color secundario | otras formas de escribirlo
_TABLA = """
Arsenal|Arsenal|ARS|#e0263c|#ffffff|
Aston Villa|Aston Villa|AVL|#7b1e46|#95c8ef|
Bournemouth|Bournemouth|BOU|#d71f2b|#111111|AFC Bournemouth
Brentford|Brentford|BRE|#e3222b|#ffffff|
Brighton|Brighton|BHA|#1a62c4|#ffffff|Brighton & Hove Albion
Chelsea|Chelsea|CHE|#1c4bb5|#ffffff|
Coventry|Coventry|COV|#6fb7e9|#ffffff|Coventry City
Crystal Palace|Crystal Palace|CRY|#2456b8|#d4213a|
Everton|Everton|EVE|#1f49a8|#ffffff|
Fulham|Fulham|FUL|#f2f2f2|#111111|
Hull|Hull City|HUL|#f39a1f|#111111|Hull City
Ipswich|Ipswich|IPS|#2b56b5|#ffffff|Ipswich Town
Leeds|Leeds United|LEE|#f5f5f5|#f2c418|Leeds United
Liverpool|Liverpool|LIV|#cf1f32|#f4e1c1|
Man City|Manchester City|MCI|#79b8e8|#ffffff|Manchester City
Man United|Manchester United|MUN|#d3222a|#f7d33c|Man Utd;Manchester United
Newcastle|Newcastle|NEW|#1b1b1b|#ffffff|Newcastle United
Nott'm Forest|Nottingham Forest|NFO|#d9202c|#ffffff|Nottingham Forest
Tottenham|Tottenham|TOT|#f4f4f6|#1b2350|Spurs;Tottenham Hotspur
Sunderland|Sunderland|SUN|#e02a30|#ffffff|
Alaves|Alavés|ALA|#2353ab|#ffffff|Deportivo Alavés
Ath Bilbao|Athletic Club|ATH|#dd2430|#ffffff|Athletic Club
Ath Madrid|Atlético de Madrid|ATM|#d02f38|#2a4a9c|Atlético de Madrid;Atlético Madrid
Barcelona|Barcelona|BAR|#a11b49|#1c4c9c|FC Barcelona
Betis|Real Betis|BET|#1d9a55|#ffffff|Real Betis
Celta|Celta de Vigo|CEL|#8fc4ec|#d3354a|Celta Vigo
Elche|Elche|ELC|#f1f4ef|#17804a|Elche CF
Espanol|Espanyol|ESP|#2b7cd0|#ffffff|RCD Espanyol de Barcelona;Espanyol
Getafe|Getafe|GET|#2158b4|#ffffff|Getafe CF
La Coruna|Deportivo de La Coruña|DEP|#2f6fd0|#ffffff|RC Deportivo;Deportivo
Levante|Levante|LEV|#254a9e|#c02a4b|Levante UD
Malaga|Málaga|MLG|#4f9ade|#ffffff|Málaga CF
Osasuna|Osasuna|OSA|#c5202e|#1b2a55|CA Osasuna
Real Madrid|Real Madrid|RMA|#f7f7f8|#d8b04a|
Santander|Racing de Santander|RAC|#1f8f52|#ffffff|R. Racing Club;Racing Santander
Sevilla|Sevilla|SEV|#f6f6f6|#d3222e|Sevilla FC
Sociedad|Real Sociedad|RSO|#2465bb|#ffffff|Real Sociedad
Valencia|Valencia|VAL|#f6f6f4|#f0911f|Valencia CF
Vallecano|Rayo Vallecano|RAY|#f7f7f7|#e02e33|Rayo Vallecano
Villarreal|Villarreal|VIL|#f3d92f|#20508f|Villarreal CF
Atalanta|Atalanta|ATA|#2164b2|#141414|
Bologna|Bologna|BOL|#a32638|#1d2f5c|
Cagliari|Cagliari|CAG|#a5243b|#1c2f5a|
Como|Como|COM|#2a5fb8|#ffffff|
Fiorentina|Fiorentina|FIO|#6b3fa8|#ffffff|
Frosinone|Frosinone|FRO|#f4d62c|#2258ad|
Genoa|Genoa|GEN|#b3202f|#16294f|
Inter|Inter|INT|#1d5fc0|#121212|Internazionale
Juventus|Juventus|JUV|#f4f4f4|#151515|
Lazio|Lazio|LAZ|#8ec8ec|#ffffff|
Lecce|Lecce|LEC|#f0cf2b|#cf2a35|
Milan|Milan|MIL|#d1232d|#121212|AC Milan
Monza|Monza|MON|#d9202f|#ffffff|
Napoli|Napoli|NAP|#2b8fd8|#ffffff|
Parma|Parma|PAR|#f4d33b|#22489b|
Roma|Roma|ROM|#97213a|#f0b32c|AS Roma
Sassuolo|Sassuolo|SAS|#1c9a56|#141414|
Torino|Torino|TOR|#8a2734|#ffffff|
Udinese|Udinese|UDI|#f4f4f4|#161616|
Venezia|Venezia|VEN|#1f6d4b|#ee7d2e|
FC Koln|Colonia|KOE|#e32a31|#ffffff|1. FC Köln;FC Cologne
Union Berlin|Union Berlín|FCU|#d8232c|#f3d13a|1. FC Union Berlin
Mainz|Mainz 05|M05|#c8233a|#ffffff|1. FSV Mainz 05
Leverkusen|Bayer Leverkusen|B04|#dc2430|#141414|Bayer 04 Leverkusen;Bayer Leverkusen
Dortmund|Borussia Dortmund|BVB|#f7de2a|#141414|Borussia Dortmund
M'gladbach|B. Mönchengladbach|BMG|#f3f5f2|#1a8a50|Borussia Mönchengladbach
Ein Frankfurt|Eintracht Frankfurt|SGE|#dd2530|#151515|Eintracht Frankfurt
Augsburg|Augsburgo|FCA|#f2f4f2|#b5263a|FC Augsburg
Bayern Munich|Bayern Múnich|FCB|#d6203a|#ffffff|FC Bayern München
Schalke 04|Schalke 04|S04|#2059b8|#ffffff|FC Schalke 04
Hamburg|Hamburgo|HSV|#f4f6f8|#2060b4|Hamburger SV;Hamburg SV
RB Leipzig|RB Leipzig|RBL|#f5f5f6|#db2240|
Freiburg|Friburgo|SCF|#d8242e|#141414|SC Freiburg
Paderborn|Paderborn|SCP|#2362b8|#141414|SC Paderborn 07
Elversberg|Elversberg|ELV|#f2f2f2|#141414|SV 07 Elversberg;SV Elversberg
Werder Bremen|Werder Bremen|SVW|#1f9a62|#ffffff|SV Werder Bremen
Hoffenheim|Hoffenheim|TSG|#2368bd|#ffffff|TSG Hoffenheim
Stuttgart|Stuttgart|VFB|#f5f5f5|#dc2630|VfB Stuttgart
Auxerre|Auxerre|AJA|#f4f6f8|#2c63b0|AJ Auxerre
Monaco|Mónaco|ASM|#df2736|#ffffff|AS Monaco
Angers|Angers|SCO|#f3f3f3|#161616|Angers SCO
Troyes|Troyes|TRO|#2c70c0|#ffffff|ESTAC Troyes
Lorient|Lorient|FCL|#f0762b|#161616|FC Lorient
Le Havre|Le Havre|HAC|#74b7e4|#1b2f5f|Havre Athletic Club;Le Havre AC
Lille|Lille|LOS|#d92a37|#1f2b52|LOSC Lille
Le Mans|Le Mans|MUC|#e0402e|#f2c52e|Le Mans FC
Nice|Niza|NIC|#d3232e|#141414|OGC Nice
Lyon|Lyon|LYO|#f4f5f8|#2350a5|Olympique Lyonnais
Marseille|Marsella|MAR|#f5f8fa|#35a6dc|Olympique de Marseille
Paris FC|Paris FC|PFC|#22386f|#66b4e6|
Paris SG|Paris Saint-Germain|PSG|#1b3c78|#d8283b|Paris Saint-Germain
Lens|Lens|RCL|#f2cf2c|#cf2433|RC Lens
Strasbourg|Estrasburgo|RCS|#2f8ad2|#ffffff|RC Strasbourg Alsace
Brest|Brest|SB2|#de2a34|#ffffff|Stade Brestois 29
Rennes|Rennes|REN|#d6283a|#141414|Stade Rennais FC;Stade Rennais
Toulouse|Toulouse|TFC|#6a4a9e|#ffffff|Toulouse FC
"""

EQUIPOS: dict[str, dict] = {}
_ALIAS: dict[str, str] = {}
for _linea in _TABLA.strip().splitlines():
    _clave, _nombre, _sigla, _c1, _c2, _otros = _linea.split("|")
    EQUIPOS[_clave] = {"nombre": _nombre, "sigla": _sigla, "colores": [_c1, _c2]}
    for _a in (_clave, _nombre, *filter(None, _otros.split(";"))):
        _ALIAS[_a.lower()] = _clave


def canonico(nombre: str) -> str:
    """Nombre del historial. Falla a propósito si el club es nuevo: mejor avisar que mezclar equipos."""
    clave = _ALIAS.get(str(nombre).strip().lower())
    if clave is None:
        raise KeyError(f"Club sin registrar en equipos.py: {nombre!r}")
    return clave


def ficha(clave: str) -> dict:
    return {"id": slug(clave), **EQUIPOS[clave]}


def slug(texto: str) -> str:
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return "-".join("".join(c if c.isalnum() else " " for c in plano).split())
