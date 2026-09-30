from unittest.mock import MagicMock
from src.models.presentation_spec import PresentationSpec, SlideSpec, CardSpec
from src.services.slides_service import SlidesService
from src.services.drive_service import DriveService, format_corporate_email
from src.config import get_tenant_config

def test_cover_requests_replacement():
    spec = PresentationSpec(
        title="Modernização Digital",
        lead_name="AgroTech Brasil",
        send_date="15/10/2026",
        presenter_name="Carlos Silva",
        presenter_email="carlos.silva@empresa.com",
        slides=[
            SlideSpec(
                title="Visão Geral",
                cards=[CardSpec(tag="01", title="Cloud", points=["Ponto 1"])]
            )
        ]
    )
    
    service = SlidesService(slides_client=MagicMock())
    requests = service._build_cover_requests("slide_0", spec)
    
    replaced_texts = {r["replaceAllText"]["containsText"]["text"]: r["replaceAllText"]["replaceText"] for r in requests if "replaceAllText" in r}
    
    assert replaced_texts["Nome do Lead"] == "AgroTech Brasil"
    assert replaced_texts["[Data de Envio]"] == "15/10/2026"
    assert replaced_texts["Data de Envio"] == "15/10/2026"

def test_closing_requests_replacement():
    cfg = get_tenant_config()
    spec = PresentationSpec(
        title="Proposta Corporativa",
        presenter_name="Carlos Silva",
        presenter_email=f"carlos.silva@{cfg.company_domain}",
        slides=[
            SlideSpec(
                title="Visão Geral",
                cards=[CardSpec(tag="01", title="Cloud", points=["Ponto 1"])]
            )
        ]
    )
    
    service = SlidesService(slides_client=MagicMock())
    requests = service._build_closing_requests("slide_last", spec)
    
    replaced_texts = {r["replaceAllText"]["containsText"]["text"]: r["replaceAllText"]["replaceText"] for r in requests if "replaceAllText" in r}
    
    assert replaced_texts["Nome Sobrenome"] == "Carlos Silva"
    # Placeholder configurado para o email
    assert any(val == f"carlos.silva@{cfg.company_domain}" for val in replaced_texts.values())

def test_drive_service_user_info_parsing():
    cfg = get_tenant_config()
    mock_client = MagicMock()
    mock_client.about().get().execute.return_value = {
        "user": {
            "displayName": "Carlos Eduardo da Silva",
            "emailAddress": f"carlos.silva@{cfg.company_domain}"
        }
    }
    
    drive_service = DriveService(drive_client=mock_client)
    info = drive_service.get_user_info()
    
    assert info["name"] == "Carlos Eduardo da Silva"
    assert info["email"] == f"carlos.silva@{cfg.company_domain}"

def test_format_corporate_email():
    # Teste com domínio padrão
    cfg = get_tenant_config()
    assert format_corporate_email("Carlos Silva") == f"carlos.silva@{cfg.company_domain}"
    assert format_corporate_email("Carlos Eduardo da Silva") == f"carlos.silva@{cfg.company_domain}"
    assert format_corporate_email("") == cfg.default_contact_email

    # Teste com domínio customizado
    assert format_corporate_email("Ana Souza", domain="acme.com") == "ana.souza@acme.com"
    assert format_corporate_email("Ana Beatriz de Souza", domain="acme.com") == "ana.souza@acme.com"
    assert format_corporate_email("ana.souza@acme.com", domain="acme.com") == "ana.souza@acme.com"

def test_presenter_resolution_and_fallback():
    cfg = get_tenant_config()
    # Caso 1: Nome informado sem e-mail -> deriva e-mail institucional
    spec1 = PresentationSpec(
        title="Proposta",
        presenter_name="Carlos Silva",
        slides=[SlideSpec(title="S", cards=[CardSpec(title="C", points=["P"])])]
    )
    assert spec1.resolved_presenter_name == "Carlos Silva"
    assert spec1.resolved_presenter_email == f"carlos.silva@{cfg.company_domain}"

    # Caso 2: Nome genérico do LLM -> limpa e assume default do tenant
    spec2 = PresentationSpec(
        title="Proposta",
        presenter_name=f"Equipe Especialista {cfg.company_name}",
        slides=[SlideSpec(title="S", cards=[CardSpec(title="C", points=["P"])])]
    )
    assert spec2.resolved_presenter_name == cfg.default_presenter_name
    assert spec2.resolved_presenter_email == cfg.default_contact_email

def test_builder_overrides_generic_llm_placeholder():
    from src.agents.builder_agent import BuilderAgent
    cfg = get_tenant_config()
    
    spec = PresentationSpec(
        title="Proposta",
        presenter_name="Equipe Comercial",
        presenter_email=cfg.default_contact_email,
        slides=[SlideSpec(title="S", cards=[CardSpec(title="C", points=["P"])])]
    )
    
    mock_drive = MagicMock()
    mock_drive.get_user_info.return_value = {
        "name": "Mariana Santos",
        "email": f"mariana.santos@{cfg.company_domain}"
    }
    mock_drive.clone_matrix_template.return_value = "fake_id"
    mock_slides = MagicMock()
    mock_slides.apply_presentation_spec.return_value = "https://docs.google.com/presentation/d/fake_id/edit"
    
    builder = BuilderAgent(drive_service=mock_drive, slides_service=mock_slides)
    builder.build_presentation(spec)
    
    assert spec.presenter_name == "Mariana Santos"
    assert spec.presenter_email == f"mariana.santos@{cfg.company_domain}"

def test_dynamic_content_starts_at_slide_6():
    """Valida que slides dinâmicos são inseridos a partir do índice 5 (Slide 6)."""
    mock_client = MagicMock()
    # Simula apresentação com 14 slides (como a matriz oficial)
    mock_client.presentations().get().execute.return_value = {
        "slides": [{"objectId": f"slide_{i}"} for i in range(14)]
    }
    
    spec = PresentationSpec(
        title="Proposta",
        slides=[
            SlideSpec(title="Slide Dinâmico 1", cards=[CardSpec(title="C1", points=["P1"])]),
            SlideSpec(title="Slide Dinâmico 2", cards=[CardSpec(title="C2", points=["P2"])]),
        ]
    )
    
    service = SlidesService(slides_client=mock_client)
    service.apply_presentation_spec("test_presentation_id", spec)
    
    # Verifica chamadas ao batchUpdate
    assert mock_client.presentations().batchUpdate.called
    call_args = mock_client.presentations().batchUpdate.call_args[1]
    requests = call_args["body"]["requests"]
    
    create_slide_requests = [r["createSlide"] for r in requests if "createSlide" in r]
    assert len(create_slide_requests) == 2
    # Slide 1 deve ser inserido no insertionIndex 5 (ou seja, Slide 6 na apresentação)
    assert create_slide_requests[0]["insertionIndex"] == 5
    # Slide 2 deve ser inserido no insertionIndex 6 (Slide 7 na apresentação)
    assert create_slide_requests[1]["insertionIndex"] == 6
