"""Envia e-mail com anexos via SMTP (Office365)."""
import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders


SMTP_SERVIDOR = "smtp.office365.com"
SMTP_PORTA = 587
REMETENTE = "analisedados.ak@almeidakruger.com.br"
# Senha fica em config_local.py ao lado deste arquivo (fora do git)
def _ler_senha_local():
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config_local.py")
    ns = {}
    with open(caminho, encoding="utf-8") as f:
        exec(f.read(), ns)
    return ns["SENHA"]


SENHA = _ler_senha_local()

# Ex-funcionárias — bloqueio definitivo, não podem receber nenhum e-mail
# independente do que a base Usuarios_Atual diga (ver DESTINATARIOS_BLOQUEADOS).
NOMES_BLOQUEADOS = {
    'ARIANE GONCALVES STRACCI FERNANDES',
    'JULIANE ZAVANELLA DE SOUSA',
}
EMAILS_BLOQUEADOS = {
    'ariane.fernandes@almeidakruger.com.br',
    'juliane.zavanella@almeidakruger.com.br',
}


def buscar_email(usr, nome):
    """Busca o e-mail de um usuário pelo nome na base Usuarios_Atual."""
    if nome.upper().strip() in NOMES_BLOQUEADOS:
        raise ValueError(f"Usuário '{nome}' está na lista de bloqueio e não pode receber e-mail.")
    match = usr[usr['NomeUsuario'].str.upper().str.strip() == nome.upper().strip()]
    if match.empty:
        raise ValueError(f"Usuário '{nome}' não encontrado na base de Usuarios.")
    email = match.iloc[0].get('Email', None)
    if not email or str(email).strip() == '' or str(email).lower() == 'nan':
        raise ValueError(f"Usuário '{nome}' encontrado mas sem e-mail preenchido.")
    return str(email).strip()


def enviar_email(destinatario, assunto, corpo, anexos=None):
    """Envia e-mail com anexos opcionais.

    Args:
        destinatario: e-mail do destinatário
        assunto: assunto do e-mail
        corpo: corpo do e-mail (texto plano)
        anexos: lista de caminhos de arquivos para anexar
    """
    if str(destinatario).strip().lower() in EMAILS_BLOQUEADOS:
        raise ValueError(f"Destinatário '{destinatario}' está na lista de bloqueio e não pode receber e-mail.")
    msg = MIMEMultipart()
    msg["From"] = REMETENTE
    msg["To"] = destinatario
    msg["Subject"] = assunto
    msg.attach(MIMEText(corpo, "plain"))

    for caminho in (anexos or []):
        nome_arquivo = os.path.basename(caminho)
        with open(caminho, 'rb') as f:
            parte = MIMEBase('application', 'octet-stream')
            parte.set_payload(f.read())
            encoders.encode_base64(parte)
            parte.add_header('Content-Disposition', f'attachment; filename="{nome_arquivo}"')
            msg.attach(parte)

    servidor = smtplib.SMTP(SMTP_SERVIDOR, SMTP_PORTA)
    servidor.starttls()
    servidor.login(REMETENTE, SENHA)
    servidor.send_message(msg)
    servidor.quit()
