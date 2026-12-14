import datetime
import os

from openpyxl import Workbook, load_workbook

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANILHA_AGENDA = os.path.join(BASE_DIR, 'agenda.xlsx')
CABECALHO = ['data', 'hora', 'descricao', 'responsavel']


class AgendaErro(Exception):
    """Erro com mensagem pronta para a assistente falar."""

def _para_data(valor):
    if isinstance(valor, datetime.datetime):
        return valor.date()
    if isinstance(valor, datetime.date):
        return valor
    texto = str(valor).strip()
    for formato in ('%d/%m/%Y', '%Y-%m-%d', '%d/%m/%y'):
        try:
            return datetime.datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    return None


def _para_hora(valor):
    if isinstance(valor, datetime.datetime):
        return valor.time()
    if isinstance(valor, datetime.time):
        return valor
    texto = str(valor).strip()
    for formato in ('%H:%M:%S', '%H:%M'):
        try:
            return datetime.datetime.strptime(texto, formato).time()
        except ValueError:
            pass
    return None


def _salva(wb):
    try:
        wb.save(PLANILHA_AGENDA)
    except PermissionError as erro:
        raise AgendaErro('Não consegui salvar. Feche o arquivo agenda.xlsx no Excel e tente de novo.') from erro


def _abre():
    if not os.path.exists(PLANILHA_AGENDA) or os.path.getsize(PLANILHA_AGENDA) == 0:
        wb = Workbook()
        wb.active.title = 'agenda'
        wb.active.append(CABECALHO)
        _salva(wb)
    try:
        wb = load_workbook(PLANILHA_AGENDA)
    except Exception as erro:
        raise AgendaErro('Não consegui abrir a planilha das anotações.') from erro
    ws = wb.active
    colunas = {str(c.value).strip().lower(): c.column for c in ws[1] if c.value}
    if not set(CABECALHO) <= set(colunas):
        raise AgendaErro('A planilha está sem as colunas data, hora, descricao e responsavel.')
    return wb, ws, colunas


def eventos(a_partir_de_agora=True, desde_hoje=False):
    wb, ws, col = _abre()
    agora = datetime.datetime.now().replace(second=0, microsecond=0)
    itens = []
    for linha in range(2, ws.max_row + 1):
        data = _para_data(ws.cell(linha, col['data']).value)
        hora = _para_hora(ws.cell(linha, col['hora']).value)
        descricao = ws.cell(linha, col['descricao']).value
        if data is None or hora is None or not descricao:
            continue  # linha vazia ou incompleta
        if desde_hoje and data < agora.date():
            continue
        if a_partir_de_agora and not desde_hoje and datetime.datetime.combine(data, hora) < agora:
            continue
        responsavel = ws.cell(linha, col['responsavel']).value
        itens.append({'linha': linha, 'data': data, 'hora': hora,
                      'descricao': str(descricao), 'responsavel': str(responsavel or '')})
    return sorted(itens, key=lambda e: (e['data'], e['hora']))


def adicionar_evento(data, hora, descricao, responsavel=''):
    wb, ws, col = _abre()
    linha = ws.max_row + 1
    ws.cell(linha, col['data'], data).number_format = 'DD/MM/YYYY'
    ws.cell(linha, col['hora'], hora).number_format = 'HH:MM'
    ws.cell(linha, col['descricao'], descricao)
    ws.cell(linha, col['responsavel'], responsavel)
    _salva(wb)


def excluir_evento(linha):
    wb, ws, _ = _abre()
    ws.delete_rows(linha)
    _salva(wb)


def editar_evento(linha, data=None, hora=None, descricao=None, responsavel=None):
    wb, ws, col = _abre()
    if data is not None:
        ws.cell(linha, col['data'], data).number_format = 'DD/MM/YYYY'
    if hora is not None:
        ws.cell(linha, col['hora'], hora).number_format = 'HH:MM'
    if descricao is not None:
        ws.cell(linha, col['descricao'], descricao)
    if responsavel is not None:
        ws.cell(linha, col['responsavel'], responsavel)
    _salva(wb)


def carrega_agenda():
    try:
        hoje = datetime.date.today()
        itens = [e for e in eventos() if e['data'] == hoje]
    except AgendaErro as erro:
        print(f'[AGENDA] {erro}')
        return False
    if not itens:
        return False
    return ([e['descricao'] for e in itens],
            [e['responsavel'] for e in itens],
            [e['hora'].strftime('%H:%M') for e in itens])


if __name__ == '__main__':
    for e in eventos():
        print(e)
