"""
Modelos Pydantic para Estruturação Estrita das Apresentações Corporativas (White-Label)
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class CardSpec(BaseModel):
    """Especificação de um Cartão Individual dentro do Slide"""
    tag: str = Field(
        default="01",
        description="Identificador visual ou número do pilar (ex: '01', 'PILAR', 'BENEFÍCIO')"
    )
    title: str = Field(
        ...,
        description="Título principal do cartão de conteúdo"
    )
    points: List[str] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="Lista de 2 a 4 tópicos explicativos claros e concisos"
    )
    bullets: Optional[List[str]] = Field(
        default=None,
        description="Alias opcional para tópicos explicativos"
    )


class SlideSpec(BaseModel):
    """Especificação de um Slide Estruturado em Cartões"""
    section_title: str = Field(
        default="VISÃO GERAL",
        description="Categoria ou nome da seção em caixa alta no cabeçalho"
    )
    section_category: Optional[str] = Field(
        default=None,
        description="Alias opcional para categoria de seção"
    )
    title: str = Field(
        ...,
        description="Título principal do slide"
    )
    cards: List[CardSpec] = Field(
        ...,
        min_length=1,
        max_length=4,
        description="Lista de 1 a 4 cartões de conteúdo para o slide"
    )


class WelcomeSlideSpec(BaseModel):
    """Slide de boas-vindas / contexto inicial"""
    objective: str = Field(
        default="Apresentar soluções estratégicas corporativas",
        description="Objetivo principal da apresentação"
    )
    agenda_items: List[str] = Field(
        default_factory=list,
        description="Tópicos da agenda"
    )


class PresentationSpec(BaseModel):
    """Especificação Completa da Apresentação Corporativa Homologada"""
    title: str = Field(
        ...,
        description="Título principal da apresentação na Capa oficial"
    )
    subtitle: str = Field(
        default="Soluções Corporativas Estratégicas",
        description="Subtítulo ou objetivo da apresentação"
    )
    client: Optional[str] = Field(
        default=None,
        description="Nome do cliente ou parceiro de negócios"
    )
    client_name: Optional[str] = Field(
        default=None,
        description="Alias opcional para nome do cliente"
    )
    author: str = Field(
        default="Equipe Especialista",
        description="Nome do autor ou departamento responsável"
    )
    date: Optional[str] = Field(
        default=None,
        description="Data da apresentação no formato DD/MM/AAAA"
    )
    lead_name: Optional[str] = Field(
        default=None,
        description="Nome do Lead / Cliente corporativo para a Capa oficial"
    )
    send_date: Optional[str] = Field(
        default=None,
        description="Data de Envio da proposta no formato DD/MM/AAAA ou mês/ano"
    )
    presenter_name: Optional[str] = Field(
        default=None,
        description="Nome do consultor / apresentador corporativo"
    )
    presenter_email: Optional[str] = Field(
        default=None,
        description="E-mail corporativo do consultor / apresentador"
    )
    welcome_slide: Optional[SlideSpec] = Field(
        default=None,
        description="Slide opcional de Boas-vindas / Contexto e Agenda"
    )
    slides: List[SlideSpec] = Field(
        ...,
        min_length=1,
        description="Lista de slides intermediários estruturados em cartões"
    )

    @property
    def resolved_lead_name(self) -> str:
        return self.lead_name or self.client_name or self.client or "Cliente Corporativo"

    @property
    def resolved_send_date(self) -> str:
        from datetime import datetime
        return self.send_date or self.date or datetime.now().strftime("%d/%m/%Y")

    @property
    def resolved_presenter_name(self) -> str:
        from src.config import get_tenant_config
        cfg = get_tenant_config()
        generic_terms = {
            "equipe comercial",
            "equipe especialista",
            "especialista corporativo",
            "consultor corporativo",
            "equipe",
            f"equipe {cfg.company_name.lower()}",
            f"equipe comercial {cfg.company_name.lower()}",
            f"equipe especialista {cfg.company_name.lower()}",
            f"especialista {cfg.company_name.lower()}",
            f"{cfg.company_name.lower()} cloud solutions",
            f"{cfg.company_name.lower()} solutions",
        }
        if self.presenter_name and self.presenter_name.strip().lower() not in generic_terms:
            return self.presenter_name.strip()
        return cfg.default_presenter_name

    @property
    def resolved_presenter_email(self) -> str:
        from src.config import get_tenant_config
        cfg = get_tenant_config()
        generic_emails = {
            cfg.default_contact_email.lower(),
            f"contato@{cfg.company_domain.lower()}",
            f"email@{cfg.company_domain.lower()}",
            "contato@empresa.com",
            "email@empresa.com"
        }
        if self.presenter_email and self.presenter_email.strip().lower() not in generic_emails:
            return self.presenter_email.strip().lower()
        if self.presenter_name and self.resolved_presenter_name != cfg.default_presenter_name:
            from src.services.drive_service import format_corporate_email
            return format_corporate_email(self.resolved_presenter_name, domain=cfg.company_domain)
        return cfg.default_contact_email
