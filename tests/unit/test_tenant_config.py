import os
import tempfile
from src.config import (
    load_tenant_config, 
    hex_to_rgb, 
    TenantConfig, 
    reload_tenant_config, 
    get_tenant_config
)
from src.services.drive_service import format_corporate_email


def test_hex_to_rgb_conversion():
    # Azul Google
    blue_rgb = hex_to_rgb("#1A73E8")
    assert round(blue_rgb["red"], 2) == 0.10
    assert round(blue_rgb["green"], 2) == 0.45
    assert round(blue_rgb["blue"], 2) == 0.91

    # Branco
    white_rgb = hex_to_rgb("#FFFFFF")
    assert white_rgb["red"] == 1.0
    assert white_rgb["green"] == 1.0
    assert white_rgb["blue"] == 1.0

    # 3 dígitos (#FFF)
    white_short = hex_to_rgb("#FFF")
    assert white_short["red"] == 1.0

    # Inválido (fallback)
    invalid_rgb = hex_to_rgb("invalid")
    assert invalid_rgb["red"] == 0.5


def test_default_white_label_config():
    config = TenantConfig()
    assert config.company_name == "Enterprise"
    assert config.company_domain == "empresa.com"
    assert config.default_presenter_name == "Equipe Especialista"
    assert config.default_contact_email == "contato@empresa.com"
    assert config.design_system.primary_color == "#1A73E8"
    assert config.design_system.font_title == "Poppins"
    assert config.template.dynamic_content_start_index == 5


def test_load_tenant_config_from_yaml():
    yaml_content = """
tenant:
  company_name: "FinTech Global"
  company_slug: "fintech"
  company_domain: "fintech.io"
  tagline: "Banking the Future"

agent:
  display_name: "FinTech Pitch Creator"
  description: "Gerador de decks para bancos"
  default_presenter_name: "Consultor de Investimentos"
  default_contact_email: "invest@fintech.io"

design_system:
  primary_color: "#0B2545"
  secondary_color: "#8DA9C4"
  font_title: "Montserrat"
  font_body: "Roboto"

template:
  default_matrix_id: "matrix_123_abc"
  dynamic_content_start_index: 4
"""
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
        f.write(yaml_content)
        temp_path = f.name

    try:
        loaded = load_tenant_config(temp_path)
        assert loaded.company_name == "FinTech Global"
        assert loaded.company_domain == "fintech.io"
        assert loaded.default_presenter_name == "Consultor de Investimentos"
        assert loaded.default_contact_email == "invest@fintech.io"
        assert loaded.design_system.primary_color == "#0B2545"
        assert loaded.design_system.font_title == "Montserrat"
        assert loaded.template.default_matrix_id == "matrix_123_abc"
        assert loaded.template.dynamic_content_start_index == 4
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def test_env_var_overrides():
    os.environ["COMPANY_NAME"] = "Retail Supreme"
    os.environ["COMPANY_DOMAIN"] = "retailsupreme.com"
    os.environ["PRIMARY_COLOR"] = "#FF0055"
    os.environ["DEFAULT_PRESENTER_NAME"] = "Diretor Comercial"

    try:
        cfg = reload_tenant_config()
        assert cfg.company_name == "Retail Supreme"
        assert cfg.company_domain == "retailsupreme.com"
        assert cfg.design_system.primary_color == "#FF0055"
        assert cfg.default_presenter_name == "Diretor Comercial"
        assert cfg.default_contact_email == "contato@retailsupreme.com"

        email = format_corporate_email("Rodrigo Peixoto")
        assert email == "rodrigo.peixoto@retailsupreme.com"
    finally:
        os.environ.pop("COMPANY_NAME", None)
        os.environ.pop("COMPANY_DOMAIN", None)
        os.environ.pop("PRIMARY_COLOR", None)
        os.environ.pop("DEFAULT_PRESENTER_NAME", None)
        reload_tenant_config()
