"""
Serviço de Operações no Google Drive (Clonagem, Permissões e Resolução de Usuário)
"""

import logging
from typing import Optional
from src.config import TEMPLATE_PRESENTATION_ID, get_tenant_config
from src.services.auth_service import get_drive_service

logger = logging.getLogger(__name__)


class DriveService:
    def __init__(self, drive_client=None, user_token: Optional[str] = None):
        from src.services.auth_service import _request_user_token
        active_tok = user_token or _request_user_token.get()
        if active_tok:
            logger.info(f"DriveService inicializado com credencial OAuth de usuário delegado (prefixo: {active_tok[:10]}...)")
        else:
            logger.info("DriveService inicializado sem token delegado (usará credenciais padrão / Service Account).")
        self.client = drive_client or get_drive_service(user_token=user_token)

    def clone_matrix_template(self, title: str, folder_id: Optional[str] = "root") -> str:
        """
        Clona a apresentação matriz oficial homologada (TEMPLATE_PRESENTATION_ID)
        diretamente para o Google Drive do usuário final ("Meu Drive").
        """
        cfg = get_tenant_config()
        template_id = cfg.template.default_matrix_id or TEMPLATE_PRESENTATION_ID
        logger.info(f"Clonando apresentação matriz oficial {template_id} como '{title}'...")
        body = {
            "name": title,
            "parents": [folder_id] if folder_id else ["root"]
        }
        try:
            copied_file = self.client.files().copy(
                fileId=template_id,
                body=body,
                supportsAllDrives=True
            ).execute()
            new_id = copied_file.get("id")
            logger.info(f"Apresentação clonada da matriz oficial com sucesso! Novo ID: {new_id}")
            return new_id
        except Exception as e:
            logger.error(f"Erro ao clonar a apresentação matriz oficial ({template_id}): {e}", exc_info=True)
            raise RuntimeError(
                f"Erro ao clonar a apresentação matriz oficial ({template_id}): {e}. "
                f"Verifique se o usuário possui acesso de cópia e permissões ativas."
            )

    def share_with_domain(self, file_id: str, role: str = "writer") -> None:
        """Torna a apresentação editável para quem tiver o link no domínio."""
        try:
            self.client.permissions().create(
                fileId=file_id,
                body={"type": "anyone", "role": role},
                supportsAllDrives=True
            ).execute()
            logger.info(f"Permissão de acesso 'anyone' ({role}) configurada para {file_id}")
        except Exception as e:
            logger.warning(f"Não foi possível compartilhar como 'anyone' ({e}). Tentando compartilhar com 'domain'...")
            try:
                self.client.permissions().create(
                    fileId=file_id,
                    body={"type": "domain", "role": role},
                    supportsAllDrives=True
                ).execute()
                logger.info(f"Permissão de acesso 'domain' ({role}) configurada para {file_id}")
            except Exception as err2:
                logger.warning(f"Aviso ao ajustar permissão de compartilhamento: {err2}")

    def get_user_info(self) -> dict:
        """
        Obtém o nome e e-mail do usuário autenticado no Workspace via Drive API.
        Formata o nome a partir do displayName ou do padrão 'nome.sobrenome@'.
        """
        cfg = get_tenant_config()
        fallback_name = cfg.default_presenter_name
        fallback_email = cfg.default_contact_email

        try:
            about = self.client.about().get(fields="user").execute()
            user = about.get("user", {})
            display_name = user.get("displayName")
            email = user.get("emailAddress", "")
            
            if not display_name and email and "@" in email:
                user_part = email.split("@")[0]
                display_name = " ".join(p.capitalize() for p in user_part.split("."))

            if display_name and not email:
                email = format_corporate_email(display_name, domain=cfg.company_domain)

            logger.info(f"Identidade do usuário final detectada: {display_name} <{email}>")
            return {
                "name": display_name or fallback_name,
                "email": email or fallback_email
            }
        except Exception as e:
            logger.warning(f"Aviso ao consultar dados do usuário no Drive API: {e}")
            return {
                "name": fallback_name,
                "email": fallback_email
            }


def format_corporate_email(name: str, domain: Optional[str] = None) -> str:
    """
    Formata o e-mail corporativo no padrão nome.sobrenome@dominio.
    Remove acentos, caracteres especiais e palavras de ligação (de, da, do, das, dos, e, etc.).
    Exemplos:
        "Leonardo Moraes", "acme.com" -> "leonardo.moraes@acme.com"
        "Leonardo Vieira de Moraes", "acme.com" -> "leonardo.moraes@acme.com"
    """
    import unicodedata
    import re

    cfg = get_tenant_config()
    target_domain = domain or cfg.company_domain
    fallback_email = f"contato@{target_domain}"

    if not name:
        return fallback_email

    if "@" in name:
        return name.strip().lower()

    normalized = unicodedata.normalize("NFKD", name).encode("ASCII", "ignore").decode("ASCII").lower()
    clean = re.sub(r"[^a-z\s]", "", normalized)
    parts = [p for p in clean.split() if p not in {"de", "da", "do", "das", "dos", "e", "di"}]

    if len(parts) >= 2:
        return f"{parts[0]}.{parts[-1]}@{target_domain}"
    elif len(parts) == 1:
        return f"{parts[0]}@{target_domain}"
    return fallback_email


