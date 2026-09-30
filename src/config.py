"""
Configurações, Design System e Gerenciamento de Tenants (White-Label)
Suporta carregamento via tenant_config.yaml e variáveis de ambiente.
"""

import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()


def hex_to_rgb(hex_str: str) -> Dict[str, float]:
    """Converte código hexadecimal (#RRGGBB ou #RGB) em dicionário RGB (0.0 a 1.0) para Google Slides API."""
    hex_clean = hex_str.strip().lstrip("#")
    if len(hex_clean) == 3:
        hex_clean = "".join(c * 2 for c in hex_clean)
    if len(hex_clean) != 6:
        # Fallback para cinza neutro caso formato inválido
        return {"red": 0.5, "green": 0.5, "blue": 0.5}
    r = int(hex_clean[0:2], 16) / 255.0
    g = int(hex_clean[2:4], 16) / 255.0
    b = int(hex_clean[4:6], 16) / 255.0
    return {"red": round(r, 3), "green": round(g, 3), "blue": round(b, 3)}


class TenantInfo(BaseModel):
    """Identidade e Persona Institucional do Cliente"""
    company_name: str = Field(default="Enterprise", description="Nome oficial da empresa ou organização")
    company_slug: str = Field(default="enterprise", description="Identificador curto da empresa")
    company_domain: str = Field(default="empresa.com", description="Domínio oficial do Google Workspace")
    tagline: str = Field(default="Inovação & Eficiência Corporativa", description="Slogan ou assinatura corporativa")


class AgentInfo(BaseModel):
    """Identidade do Agente no Gemini Enterprise / ADK"""
    display_name: str = Field(default="Gerador de Apresentações Corporativas", description="Nome visível no Gemini Enterprise")
    description: str = Field(
        default="Criação automatizada de propostas e apresentações corporativas no Google Slides via IA.",
        description="Descrição funcional do agente"
    )
    icon_path: str = Field(default="logo.png", description="Caminho relativo para o ícone/logo do agente")
    default_presenter_name: str = Field(default="Equipe Especialista", description="Nome padrão caso não especificado")
    default_contact_email: Optional[str] = Field(default=None, description="E-mail de contato padrão")


class DesignSystemColors(BaseModel):
    """Paleta de Cores Homologada"""
    primary_color: str = Field(default="#1A73E8", description="Cor primária da marca (Hexadecimal)")
    secondary_color: str = Field(default="#F58120", description="Cor secundária / tags / destaque (Hexadecimal)")
    accent_color: str = Field(default="#34A853", description="Cor de ênfase complementar (Hexadecimal)")
    text_primary: str = Field(default="#202124", description="Cor de texto principal")
    text_secondary: str = Field(default="#5F6368", description="Cor de texto secundário")
    card_bg: str = Field(default="#FFFFFF", description="Fundo dos cartões de conteúdo")
    slide_bg: str = Field(default="#F5F7FA", description="Fundo dos slides")
    card_border: str = Field(default="#E8EAED", description="Borda dos cartões")
    font_title: str = Field(default="Poppins", description="Fonte padrão para títulos")
    font_body: str = Field(default="Inter", description="Fonte padrão para corpo de texto")


class TemplateConfig(BaseModel):
    """Configurações da Apresentação Matriz no Google Slides"""
    default_matrix_id: str = Field(
        default="19F33ff11h0p2NF6GEcYAPj3se0eGzWKwzir3szAZpiI",
        description="ID da apresentação matriz homologada no Google Slides"
    )
    dynamic_content_start_index: int = Field(
        default=5,
        description="Índice do slide onde começa a inserção dos cards dinâmicos"
    )
    name_placeholders: List[str] = Field(
        default_factory=lambda: ["Nome Sobrenome", "[Nome do Apresentador]", "Consultor Responsável", "{{NOME}}"],
        description="Placeholders para substituição do nome do apresentador no slide de contato"
    )
    email_placeholders: List[str] = Field(
        default_factory=lambda: [
            "email@empresa.com",
            "contato@empresa.com",
            "[E-mail]",
            "{{EMAIL}}"
        ],
        description="Placeholders para substituição do e-mail no slide de contato"
    )
    lead_placeholders: List[str] = Field(
        default_factory=lambda: ["Nome do Lead", "[Nome do Lead]", "{{CLIENTE}}", "{{LEAD}}"],
        description="Placeholders para o nome do cliente na capa oficial"
    )
    date_placeholders: List[str] = Field(
        default_factory=lambda: ["[Data de Envio]", "Data de Envio", "{{DATA}}"],
        description="Placeholders para a data de envio na capa oficial"
    )


class LLMConfig(BaseModel):
    """Parâmetros do Modelo de Linguagem"""
    model_name: str = Field(default="gemini-3.7-flash", description="Versão do Gemini")
    temperature: float = Field(default=0.2, description="Temperatura do modelo")


class TenantConfig(BaseModel):
    """Configuração Completa do Tenant Corporativo"""
    tenant: TenantInfo = Field(default_factory=TenantInfo)
    agent: AgentInfo = Field(default_factory=AgentInfo)
    design_system: DesignSystemColors = Field(default_factory=DesignSystemColors)
    template: TemplateConfig = Field(default_factory=TemplateConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)

    @property
    def company_name(self) -> str:
        return self.tenant.company_name

    @property
    def company_domain(self) -> str:
        return self.tenant.company_domain

    @property
    def tagline(self) -> str:
        return self.tenant.tagline

    @property
    def default_presenter_name(self) -> str:
        return self.agent.default_presenter_name

    @property
    def default_contact_email(self) -> str:
        if self.agent.default_contact_email:
            return self.agent.default_contact_email
        return f"contato@{self.tenant.company_domain}"


_cached_tenant_config: Optional[TenantConfig] = None


def load_tenant_config(config_path: Optional[str] = None) -> TenantConfig:
    """
    Carrega a configuração do tenant a partir de:
    1. Arquivo YAML especificado ou 'tenant_config.yaml' no diretório raiz do projeto.
    2. Sobrescrita via variáveis de ambiente (TENANT_*, COMPANY_*, DESIGN_*).
    3. Valores padrão corporativos homologados.
    """
    import yaml

    data: Dict[str, Any] = {}

    # 1. Tentar ler do arquivo YAML se existir
    search_paths = [
        config_path,
        os.getenv("TENANT_CONFIG_FILE"),
        "tenant_config.yaml",
        Path(__file__).resolve().parent.parent / "tenant_config.yaml",
    ]

    for p in search_paths:
        if p and os.path.exists(str(p)):
            try:
                with open(str(p), "r", encoding="utf-8") as f:
                    loaded = yaml.safe_load(f)
                    if isinstance(loaded, dict):
                        data = loaded
                        break
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"Erro ao ler arquivo de tenant {p}: {e}")

    # 2. Inicializa o modelo base
    config = TenantConfig.model_validate(data)

    # 3. Sobrescritas por variáveis de ambiente
    if os.getenv("COMPANY_NAME"):
        config.tenant.company_name = os.getenv("COMPANY_NAME")
    elif os.getenv("TENANT_COMPANY_NAME"):
        config.tenant.company_name = os.getenv("TENANT_COMPANY_NAME")

    if os.getenv("COMPANY_DOMAIN"):
        config.tenant.company_domain = os.getenv("COMPANY_DOMAIN")
    elif os.getenv("TENANT_COMPANY_DOMAIN"):
        config.tenant.company_domain = os.getenv("TENANT_COMPANY_DOMAIN")

    if os.getenv("COMPANY_TAGLINE"):
        config.tenant.tagline = os.getenv("COMPANY_TAGLINE")

    if os.getenv("AGENT_DISPLAY_NAME"):
        config.agent.display_name = os.getenv("AGENT_DISPLAY_NAME")

    if os.getenv("DEFAULT_PRESENTER_NAME"):
        config.agent.default_presenter_name = os.getenv("DEFAULT_PRESENTER_NAME")

    if os.getenv("DEFAULT_CONTACT_EMAIL"):
        config.agent.default_contact_email = os.getenv("DEFAULT_CONTACT_EMAIL")

    if os.getenv("PRIMARY_COLOR"):
        config.design_system.primary_color = os.getenv("PRIMARY_COLOR")

    if os.getenv("SECONDARY_COLOR"):
        config.design_system.secondary_color = os.getenv("SECONDARY_COLOR")

    if os.getenv("ACCENT_COLOR"):
        config.design_system.accent_color = os.getenv("ACCENT_COLOR")

    if os.getenv("TEMPLATE_PRESENTATION_ID"):
        config.template.default_matrix_id = os.getenv("TEMPLATE_PRESENTATION_ID")

    if os.getenv("DYNAMIC_CONTENT_START_INDEX"):
        try:
            config.template.dynamic_content_start_index = int(os.getenv("DYNAMIC_CONTENT_START_INDEX"))
        except ValueError:
            pass

    if os.getenv("GEMINI_MODEL"):
        config.llm.model_name = os.getenv("GEMINI_MODEL")

    return config


def get_tenant_config() -> TenantConfig:
    """Retorna a configuração singleton do tenant atual."""
    global _cached_tenant_config
    if _cached_tenant_config is None:
        _cached_tenant_config = load_tenant_config()
    return _cached_tenant_config


def reload_tenant_config(config_path: Optional[str] = None) -> TenantConfig:
    """Recarrega a configuração do tenant (útil para testes ou hot-reloading)."""
    global _cached_tenant_config
    _cached_tenant_config = load_tenant_config(config_path)
    return _cached_tenant_config


# =====================================================================
# CONSTANTES DE AMBIENTE GCP & RUNTIME
# =====================================================================
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "geo-gemini-enterprise")
GCP_REGION = os.getenv("GCP_REGION", "global")
DEFAULT_GEMINI_MODEL = get_tenant_config().llm.model_name
TEMPLATE_PRESENTATION_ID = get_tenant_config().template.default_matrix_id

# =====================================================================
# DESIGN SYSTEM CONVENIENCES (DINÂMICOS VIA TENANT CONFIG)
# =====================================================================
_cfg = get_tenant_config()

COLOR_PRIMARY_BRAND = hex_to_rgb(_cfg.design_system.primary_color)
COLOR_PRIMARY_ACCENT = hex_to_rgb(_cfg.design_system.secondary_color)
COLOR_PRIMARY_BLUE = COLOR_PRIMARY_BRAND
COLOR_PRIMARY_ORANGE = COLOR_PRIMARY_ACCENT

COLOR_BG_CARD = hex_to_rgb(_cfg.design_system.card_bg)
COLOR_SLIDE_BG = hex_to_rgb(_cfg.design_system.slide_bg)
COLOR_BORDER_CARD = hex_to_rgb(_cfg.design_system.card_border)
COLOR_TEXT_DARK = hex_to_rgb(_cfg.design_system.text_primary)
COLOR_TEXT_MUTED = hex_to_rgb(_cfg.design_system.text_secondary)

FONT_TITLE = _cfg.design_system.font_title
FONT_BODY = _cfg.design_system.font_body

EMU_PER_PT = 12700

# Dimensões Padrão de Slides 16:9 (em Pontos - PT)
SLIDE_LAYOUT = {
    "WIDTH": 720,
    "HEIGHT": 405,
    "MARGIN_X": 40,
    "TOP_Y": 95,
    "CARD_HEIGHT": 260,
    "GAP": 16
}
