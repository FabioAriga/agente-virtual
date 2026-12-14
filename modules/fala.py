import datetime
import re
import unicodedata

UNIDADES = {
    'zero': 0, 'um': 1, 'uma': 1, 'dois': 2, 'duas': 2, 'tres': 3, 'quatro': 4, 'cinco': 5,
    'seis': 6, 'sete': 7, 'oito': 8, 'nove': 9, 'dez': 10, 'onze': 11, 'doze': 12,
    'treze': 13, 'catorze': 14, 'quatorze': 14, 'quinze': 15, 'dezesseis': 16,
    'dezessete': 17, 'dezoito': 18, 'dezenove': 19, 'vinte': 20, 'trinta': 30,
    'quarenta': 40, 'cinquenta': 50,
}
ORDINAIS = {
    'primeiro': 1, 'primeira': 1, 'segundo': 2, 'segunda': 2, 'terceiro': 3, 'terceira': 3,
    'quarto': 4, 'quarta': 4, 'quinto': 5, 'quinta': 5, 'sexto': 6, 'sexta': 6,
    'setimo': 7, 'oitavo': 8, 'nono': 9, 'decimo': 10,
}
MESES = ['janeiro', 'fevereiro', 'marco', 'abril', 'maio', 'junho',
         'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
DIAS_SEMANA = ['segunda', 'terca', 'quarta', 'quinta', 'sexta', 'sabado', 'domingo']

def sem_acento(texto):
    nfd = unicodedata.normalize('NFD', texto)
    return ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')

def normaliza(texto):
    return re.sub(r'\s+', ' ', sem_acento(texto.lower())).strip()

_PALAVRAS = re.compile(r'\b(' + '|'.join(sorted(UNIDADES, key=len, reverse=True)) + r')\b')

def palavras_para_digitos(texto):
    t = normaliza(texto)
    t = _PALAVRAS.sub(lambda m: str(UNIDADES[m.group(1)]), t)
    return re.sub(r'\b([2-5]0) e ([1-9])\b', lambda m: str(int(m.group(1)) + int(m.group(2))), t)

def parse_numero(texto):
    t = normaliza(texto)
    for palavra, valor in ORDINAIS.items():
        if re.search(rf'\b{palavra}\b', t) and not re.search(r'\d', t):
            return valor
    m = re.search(r'\d+', palavras_para_digitos(t))
    return int(m.group()) if m else None

def parse_hora(texto):
    t = palavras_para_digitos(texto)
    if re.search(r'meio[ -]?dia', t):
        return datetime.time(12, 0)
    if re.search(r'meia[ -]?noite', t):
        return datetime.time(0, 0)

    m = re.search(r'(\d{1,2})\s*(?::|horas?\b|hs\b|h)?\s*(?:e\s+)?(\d{1,2}|meia)?', t)
    if not m:
        return None
    hora = int(m.group(1))
    minuto = 30 if m.group(2) == 'meia' else int(m.group(2) or 0)

    if re.search(r'\b(tarde|noite)\b', t) and hora < 12:
        hora += 12
    elif re.search(r'\bmanha\b', t) and hora == 12:
        hora = 0
    if not (0 <= hora <= 23 and 0 <= minuto <= 59):
        return None
    return datetime.time(hora, minuto)

def _data_segura(ano, mes, dia):
    try:
        return datetime.date(ano, mes, dia)
    except ValueError:
        return None

def parse_data(texto, hoje=None):
    hoje = hoje or datetime.date.today()
    t = palavras_para_digitos(texto)

    if 'depois de amanha' in t:
        return hoje + datetime.timedelta(days=2)
    if 'amanha' in t:
        return hoje + datetime.timedelta(days=1)
    if re.search(r'\bhoje\b', t):
        return hoje

    m = re.search(r'\b(\d{1,2})\s*[/-]\s*(\d{1,2})(?:\s*[/-]\s*(\d{2,4}))?\b', t)
    if m:
        dia, mes, ano = int(m.group(1)), int(m.group(2)), m.group(3)
        if ano:
            ano = int(ano) + (2000 if int(ano) < 100 else 0)
            return _data_segura(ano, mes, dia)
        data = _data_segura(hoje.year, mes, dia)
        if data and data < hoje:
            data = _data_segura(hoje.year + 1, mes, dia)
        return data

    m = re.search(r'\b(\d{1,2})\s+de\s+([a-z]+)(?:\s+de\s+(\d{4}))?', t)
    if m and m.group(2) in MESES:
        dia, mes = int(m.group(1)), MESES.index(m.group(2)) + 1
        if m.group(3):
            return _data_segura(int(m.group(3)), mes, dia)
        data = _data_segura(hoje.year, mes, dia)
        if data and data < hoje:
            data = _data_segura(hoje.year + 1, mes, dia)
        return data

    m = re.search(r'\bdia\s+(\d{1,2})\b', t)
    if m:
        dia = int(m.group(1))
        data = _data_segura(hoje.year, hoje.month, dia)
        if data is None or data < hoje:
            ano, mes = (hoje.year + 1, 1) if hoje.month == 12 else (hoje.year, hoje.month + 1)
            data = _data_segura(ano, mes, dia)
        return data

    for indice, nome in enumerate(DIAS_SEMANA):
        if re.search(rf'\b{nome}\b', t):
            falta = (indice - hoje.weekday()) % 7 or 7
            return hoje + datetime.timedelta(days=falta)
    return None

def fala_data(data, hoje=None):
    hoje = hoje or datetime.date.today()
    if data == hoje:
        return 'hoje'
    if data == hoje + datetime.timedelta(days=1):
        return 'amanhã'
    mes = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho',
           'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'][data.month - 1]
    return f'dia {data.day} de {mes}'
