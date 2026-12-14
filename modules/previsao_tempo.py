import json
import urllib.parse
import urllib.request

CIDADE = 'São Paulo'

URL_GEOCODING = 'https://geocoding-api.open-meteo.com/v1/search'
URL_PREVISAO = 'https://api.open-meteo.com/v1/forecast'

CLIMA = {
    0: 'com céu limpo', 1: 'com poucas nuvens', 2: 'parcialmente nublado', 3: 'nublado',
    45: 'com neblina', 48: 'com neblina',
    51: 'com garoa leve', 53: 'com garoa', 55: 'com garoa forte',
    61: 'com chuva fraca', 63: 'com chuva', 65: 'com chuva forte',
    66: 'com chuva congelante', 67: 'com chuva congelante',
    71: 'com neve fraca', 73: 'com neve', 75: 'com neve forte', 77: 'com grãos de neve',
    80: 'com pancadas de chuva fracas', 81: 'com pancadas de chuva', 82: 'com pancadas de chuva fortes',
    85: 'com neve em pancadas', 86: 'com neve forte em pancadas',
    95: 'com trovoadas', 96: 'com trovoadas e granizo', 99: 'com trovoadas e granizo forte',
}

def _get_json(url, params):
    with urllib.request.urlopen(url + '?' + urllib.parse.urlencode(params), timeout=10) as resp:
        return json.loads(resp.read().decode('utf-8'))

def previsao_tempo(cidade=CIDADE):
    try:
        geo = _get_json(URL_GEOCODING, {'name': cidade, 'count': 1, 'language': 'pt', 'format': 'json'})
        if not geo.get('results'):
            print(f'[TEMPO] Cidade não encontrada: {cidade}')
            return None
        lugar = geo['results'][0]

        dados = _get_json(URL_PREVISAO, {
            'latitude': lugar['latitude'],
            'longitude': lugar['longitude'],
            'current': 'temperature_2m,apparent_temperature,weather_code',
            'daily': 'temperature_2m_max,temperature_2m_min,precipitation_probability_max',
            'timezone': 'auto',
            'forecast_days': 1,
        })
        return formata(lugar['name'], dados)
    except Exception as erro:
        print(f'[TEMPO] Falha ao buscar a previsão: {erro}')
        return None

def formata(nome_cidade, dados):
    atual = dados['current']
    dia = dados['daily']
    clima = CLIMA.get(atual['weather_code'], 'sem informação do clima')
    texto = (f'Em {nome_cidade} agora está {clima}, com {round(atual["temperature_2m"])} graus '
             f'e sensação de {round(atual["apparent_temperature"])}. '
             f'Hoje a mínima é {round(dia["temperature_2m_min"][0])} e a máxima {round(dia["temperature_2m_max"][0])} graus.')
    chuva = dia['precipitation_probability_max'][0]
    if chuva is not None:
        texto += f' Chance de chuva de {round(chuva)} por cento.'
    return texto

if __name__ == '__main__':
    print(previsao_tempo())
