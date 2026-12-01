from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.exceptions import RefreshError

# Definição de caminhos e escopos de acesso à API do Google Drive
BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
CREDENTIALS_PATH = next(CONFIG_DIR.glob("client_secret_*.json"))
TOKEN_PATH = CONFIG_DIR / "token.json"
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

def get_credentials():
    """Obtém, renova ou gera novas credenciais OAuth2 para acessar o Google Drive."""
    creds = None
    
    # Tenta carregar o token existente e renová-lo se necessário, tratando tokens expirados ou revogados
    if TOKEN_PATH.exists():
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
        except RefreshError:
            # Token expirado ou revogado no servidor; apaga o token inválido para forçar novo login
            creds = None

    # Se não houver credenciais válidas, executa o fluxo de autenticação local no navegador
    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
        creds = flow.run_local_server(port=0)
        # Salva o novo token gerado em disco
        TOKEN_PATH.write_text(creds.to_json())
        
    return creds
