"""
Definição do Agente usando o Google Agent Development Kit (ADK) White-Label.
Compatível 100% nativo com Gemini Enterprise, Agent Platform e Agent Runtime.
"""

import logging
from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from src.config import get_tenant_config
from src.workflow.orchestrator import SlideMasterWorkflow

logger = logging.getLogger(__name__)

# Instância única do workflow
_workflow = None

def _get_workflow() -> SlideMasterWorkflow:
    global _workflow
    if _workflow is None:
        _workflow = SlideMasterWorkflow()
    return _workflow

def generate_slides_presentation(prompt: str) -> dict:
    """
    Gera uma apresentação completa e editável no Google Slides no padrão corporativo homologado.
    
    Args:
        prompt: O briefing detalhado da apresentação, tema, cliente, pilares e escopo.
        
    Returns:
        Um dicionário contendo o link do Google Slides, título, cliente e número de slides.
    """
    cfg = get_tenant_config()
    logger.info(f"Tool generate_slides_presentation acionada para tenant '{cfg.company_name}' com prompt: {prompt}")
    workflow = _get_workflow()
    result = workflow.run(prompt)
    return {
        "title": result.title,
        "client_name": result.client_name,
        "slide_count": result.slide_count,
        "presentation_url": result.presentation_url,
        "presentation_id": result.presentation_id,
        "execution_time_seconds": round(result.execution_time_seconds, 2)
    }

def create_root_agent() -> Agent:
    """Cria e retorna a instância oficial do Agente ADK."""
    cfg = get_tenant_config()
    return Agent(
        name="Gerador_Apresentacoes_Corporativas",
        model=cfg.llm.model_name,
        description=cfg.agent.description,
        instruction=f"""Você é o {cfg.agent.display_name} da {cfg.company_name}.
Sua missão é criar apresentações e propostas comerciais executivas no padrão visual oficial {cfg.company_name}.

[DIRETRIZES]:
1. Sempre que o usuário solicitar uma proposta, apresentação, deck ou conjunto de slides, você DEVE acionar a ferramenta `generate_slides_presentation` passando o briefing fornecido pelo usuário.
2. Após a ferramenta concluir a geração dos slides, responda de maneira executiva e elegante, destacando o Título, o Cliente e disponibilizando o link direto editável do Google Slides para o usuário clicar e abrir.""",
        tools=[FunctionTool(generate_slides_presentation)]
    )

root_agent = create_root_agent()
