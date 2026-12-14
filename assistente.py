import os

os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '2')

import warnings

warnings.filterwarnings('ignore', category=UserWarning, module=r'keras.*')

import datetime
import random
import re
import urllib.parse
import webbrowser as wb

import librosa
import numpy as np
import pyttsx3
import speech_recognition as sr
import tensorflow as tf
from playsound import playsound

from modules import carrega_agenda, comandos_respostas, fala, previsao_tempo

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PASTA_GRAVACOES = os.path.join(BASE_DIR, 'recordings')
ARQUIVO_AUDIO = os.path.join(PASTA_GRAVACOES, 'speech.wav')
ARQUIVO_MODELO = os.path.join(BASE_DIR, 'models', 'speech_emotion_recognition.hdf5')

NOME_ASSISTENTE = 'nina'

MIC_INDEX = None

CAMINHO_NAVEGADOR = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe %s'

MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho',
         'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']

cr = comandos_respostas
respostas = cr.respostas

def tocar(nome_som):
    try:
        playsound(os.path.join(BASE_DIR, nome_som))
    except Exception as erro:
        print(f'[AVISO] Não consegui tocar {nome_som}: {erro}')

def speak(texto):
    engine = pyttsx3.init()
    engine.setProperty('rate', 120)
    engine.setProperty('volume', 1)
    engine.say(texto)
    engine.runAndWait()

def limpa(texto):
    texto = texto.lower().strip(' .,!?;:')
    return re.sub(r'\s+', ' ', texto)

def search(frase):
    url = 'https://www.google.com/search?q=' + urllib.parse.quote_plus(frase)
    caminho_exe = CAMINHO_NAVEGADOR.replace(' %s', '')
    if os.path.exists(caminho_exe):
        wb.get(CAMINHO_NAVEGADOR).open(url)
    else:
        wb.open(url)

def listen_microphone(timeout=8, limite_frase=12):
    reconhecedor = sr.Recognizer()
    reconhecedor.dynamic_energy_threshold = True
    reconhecedor.pause_threshold = 0.8

    with sr.Microphone(device_index=MIC_INDEX) as source:
        reconhecedor.adjust_for_ambient_noise(source, duration=0.9)
        print('Ouvindo:')
        try:
            audio = reconhecedor.listen(source, timeout=timeout, phrase_time_limit=limite_frase)
        except sr.WaitTimeoutError:
            return ''

    os.makedirs(PASTA_GRAVACOES, exist_ok=True)
    with open(ARQUIVO_AUDIO, 'wb') as f:
        f.write(audio.get_wav_data())

    try:
        frase = reconhecedor.recognize_google(audio, language='pt-BR')
        print('Você disse: ' + frase)
    except sr.UnknownValueError:
        frase = ''
        print('Não entendi')
    except sr.RequestError as erro:
        frase = ''
        print(f'[ERRO] Falha no serviço de reconhecimento de voz: {erro}')
    return frase

print('[INFO] Carregando modelo de emoção...')
modelo_emocao = tf.keras.models.load_model(ARQUIVO_MODELO, compile=False)
CLASSES_EMOCAO = sorted(['neutra', 'calma', 'feliz', 'triste', 'nervosa', 'medo', 'nojo', 'surpreso'])
SAMPLE_RATE = 48000

def predict_sound(arquivo_audio, sample_rate=SAMPLE_RATE):
    dados, sr_ = librosa.load(arquivo_audio, sr=sample_rate)
    trecho, _ = librosa.effects.trim(dados, top_db=60, frame_length=512, hop_length=64)
    if len(trecho) == 0:
        return None

    partes = tf.signal.frame(trecho, sr_, sr_, pad_end=True, pad_value=0).numpy()
    resultados = []
    for parte in partes:
        mfccs = librosa.feature.mfcc(y=parte, sr=sr_, n_mfcc=40)
        entrada = np.mean(mfccs.T, axis=0).reshape(1, -1)[:, :, np.newaxis]  # (1, 40, 1)
        previsao = modelo_emocao.predict(entrada, verbose=0)
        resultados.append(CLASSES_EMOCAO[int(previsao.argmax(axis=1)[0])])

    return max(set(resultados), key=resultados.count)

def play_music_youtube(emocao):
    if emocao in ('triste', 'medo'):
        link = 'https://www.youtube.com/watch?v=k32IPg4dbz0&ab_channel=Amelhorm%C3%BAsicainstrumental'
    elif emocao in ('nervosa', 'surpreso', 'feliz'):
        link = 'https://www.youtube.com/watch?v=pWjmpSD-ph0&ab_channel=CassioToledo'
    else:
        return False
    wb.get(CAMINHO_NAVEGADOR).open(link)
    return True

def cmd_funcoes():
    speak('Até agora minhas funções são: ' + respostas[0])

def pergunta(texto):
    speak(texto)
    return listen_microphone().strip()

def pergunta_valor(texto, interpreta):
    for _ in range(2):
        valor = interpreta(pergunta(texto))
        if valor is not None:
            return valor
        speak('Não entendi.')
    return None

def pergunta_numero(texto, maximo):
    numero = pergunta_valor(texto, lambda r: fala.parse_numero(r) if r else None)
    if numero is None or not 1 <= numero <= maximo:
        speak('Cancelado.')
        return None
    return numero

def confirma(texto):
    return limpa(pergunta(texto)) in ('sim', 'pode', 'pode ser', 'confirmo', 'confirmar', 'isso', 'claro', 'isso mesmo')

LIMITE_LISTA = 10

def descreve(e):
    quem = f', com {e["responsavel"]}' if e['responsavel'] else ''
    return f'{e["descricao"]}{quem}, {fala.fala_data(e["data"])} às {e["hora"].strftime("%H:%M")}'

def fala_lista(itens):
    for i, e in enumerate(itens, start=1):
        speak(f'{i}: {descreve(e)}')

def anotacoes_para_escolher():
    itens = carrega_agenda.eventos(desde_hoje=True)[:LIMITE_LISTA]
    if not itens:
        speak('Você não tem anotações.')
        return None
    fala_lista(itens)
    return itens

def cmd_anotar():
    descricao = pergunta('O que devo anotar?')
    if not descricao:
        speak('Não entendi, tente de novo.')
        return
    data = pergunta_valor('Para qual dia? Pode dizer hoje.', fala.parse_data)
    if data is None:
        speak('Cancelado.')
        return
    if data < datetime.date.today():
        speak('Essa data já passou. Cancelado.')
        return
    hora = pergunta_valor('A que horas?', fala.parse_hora)
    if hora is None:
        speak('Cancelado.')
        return
    responsavel = pergunta('Quem é o responsável? Diga ninguém para deixar em branco.').strip(' .,!?')
    if limpa(responsavel) in ('ninguém', 'ninguem', 'nenhum', 'não', 'nao'):
        responsavel = ''

    nova = {'descricao': descricao, 'responsavel': responsavel, 'data': data, 'hora': hora}
    if confirma(f'Anotar {descreve(nova)}. Confirma?'):
        carrega_agenda.adicionar_evento(data, hora, descricao, responsavel)
        speak(random.choice(respostas[1]))
    else:
        speak('Cancelado.')

def cmd_ler_anotacoes():
    itens = carrega_agenda.eventos(desde_hoje=True)
    if not itens:
        speak('Você não tem anotações.')
        return
    speak('Você tem 1 anotação:' if len(itens) == 1 else f'Você tem {len(itens)} anotações:')
    fala_lista(itens[:LIMITE_LISTA])
    if len(itens) > LIMITE_LISTA:
        speak(f'Esses foram os {LIMITE_LISTA} primeiros.')

def cmd_agenda():
    eventos = carrega_agenda.carrega_agenda()
    if not eventos:
        speak('Não há anotações para hoje a partir do horário atual!')
        return
    descricoes, responsaveis, horas = eventos
    speak('Estas são as anotações de hoje:')
    for desc, resp, hora in zip(descricoes, responsaveis, horas):
        quem = f'{resp}, ' if resp else ''
        speak(f'{quem}{desc}, às {hora}')

def cmd_excluir_anotacao():
    itens = anotacoes_para_escolher()
    if not itens:
        return
    numero = pergunta_numero('Qual número você quer excluir?', len(itens))
    if numero is None:
        return
    escolhida = itens[numero - 1]
    if confirma(f'Excluir {descreve(escolhida)}?'):
        carrega_agenda.excluir_evento(escolhida['linha'])
        speak(random.choice(respostas[1]))
    else:
        speak('Cancelado.')

def cmd_editar_anotacao():
    itens = anotacoes_para_escolher()
    if not itens:
        return
    numero = pergunta_numero('Qual número você quer editar?', len(itens))
    if numero is None:
        return
    escolhida = itens[numero - 1]

    campo = fala.normaliza(pergunta('O que deseja alterar? Texto, data, hora ou responsável.'))
    if 'texto' in campo or 'descri' in campo or 'anotacao' in campo or 'compromisso' in campo or 'nome' in campo:
        novo = pergunta('Fale o novo texto.')
        mudanca = {'descricao': novo} if novo else None
    elif 'data' in campo or 'dia' in campo:
        nova = pergunta_valor('Para qual dia?', fala.parse_data)
        mudanca = {'data': nova} if nova else None
    elif 'hora' in campo:
        nova = pergunta_valor('A que horas?', fala.parse_hora)
        mudanca = {'hora': nova} if nova else None
    elif 'respons' in campo:
        novo = pergunta('Quem é o novo responsável?')
        mudanca = {'responsavel': novo} if novo else None
    else:
        speak('Não entendi o que alterar. Cancelado.')
        return

    if not mudanca:
        speak('Cancelado.')
        return
    carrega_agenda.editar_evento(escolhida['linha'], **mudanca)
    speak(random.choice(respostas[1]))

def cmd_pesquisa():
    speak(random.choice(respostas[2]))
    termo = listen_microphone()
    if termo:
        search(termo)
    else:
        speak('Não entendi o que pesquisar.')

def cmd_hora():
    speak('Agora são ' + datetime.datetime.now().strftime('%H:%M'))

def cmd_data():
    hoje = datetime.date.today()
    speak(f'Hoje é dia {hoje.day} de {MESES[hoje.month - 1]}')

def cmd_emocao():
    speak('Modo de análise de emoção ativado! Fale uma frase para eu analisar.')
    if not listen_microphone():
        speak('Não ouvi nada.')
        return
    emocao = predict_sound(ARQUIVO_AUDIO)
    if emocao is None:
        speak('O áudio ficou muito baixo para analisar.')
        return
    print(f'Notei {emocao} na sua voz')
    speak(f'Notei emoção {emocao} na sua voz')
    if play_music_youtube(emocao):
        speak('Ouça uma musiquinha!')

def cmd_tempo():
    previsao = previsao_tempo.previsao_tempo()
    if previsao:
        speak(previsao)
    else:
        speak('Não consegui buscar a previsão do tempo agora.')

TABELA_COMANDOS = [
    (cr.funcoes, cmd_funcoes),
    (cr.ajuda, cmd_pesquisa),
    (cr.horas, cmd_hora),
    (cr.data, cmd_data),
    (cr.analysis_mode, cmd_emocao),
    (cr.tempo, cmd_tempo),
    (cr.anotar, cmd_anotar),
    (cr.ler_anotacoes, cmd_ler_anotacoes),
    (cr.excluir_anotacao, cmd_excluir_anotacao),
    (cr.editar_anotacao, cmd_editar_anotacao),
    (cr.agenda, cmd_agenda),
]

def executa(comando):
    if comando in cr.encerrar:
        speak(random.choice(respostas[4]))
        return False
    for frases, funcao in TABELA_COMANDOS:
        if comando in frases:
            try:
                funcao()
            except carrega_agenda.AgendaErro as erro:
                print(f'[AGENDA] {erro}')
                speak(str(erro))
            return True
    speak('Não conheci esse comando.')
    return True

def main():
    os.makedirs(PASTA_GRAVACOES, exist_ok=True)
    print('[INFO] Pronto para começar!')
    tocar('n1.mp3')

    while True:
        frase = limpa(listen_microphone())
        if not frase:
            continue

        achou = re.search(rf'\b{NOME_ASSISTENTE}\b\s*(.*)', frase)
        if not achou:
            tocar('n3.mp3')
            continue

        print('Acionou a assistente!')
        comando = limpa(achou.group(1))
        if not comando:
            speak(random.choice(respostas[2]))
            comando = limpa(listen_microphone())
            comando = limpa(re.sub(rf'^{NOME_ASSISTENTE}\b', '', comando))
            if not comando:
                continue

        print('Comando:', comando)
        tocar('n2.mp3')
        if not executa(comando):
            break

if __name__ == '__main__':
    import sys
    main()
