"""
Serviço de Operações no Google Slides (Batch Updates Determinísticos White-Label)
"""

import logging
from typing import List, Dict, Any, Optional
from src.models.presentation_spec import PresentationSpec, SlideSpec, CardSpec
from src.services.auth_service import get_slides_service
from src.config import (
    COLOR_PRIMARY_BRAND,
    COLOR_PRIMARY_ACCENT,
    COLOR_BG_CARD,
    COLOR_BORDER_CARD,
    COLOR_TEXT_DARK,
    COLOR_TEXT_MUTED,
    FONT_TITLE,
    FONT_BODY,
    EMU_PER_PT,
    get_tenant_config
)

logger = logging.getLogger(__name__)


class SlidesService:
    def __init__(self, slides_client=None, user_token: Optional[str] = None):
        self.client = slides_client or get_slides_service(user_token=user_token)

    def apply_presentation_spec(self, presentation_id: str, spec: PresentationSpec) -> str:
        """
        Executa as alterações estruturadas na apresentação clonada via batchUpdate.
        Suporta tanto templates existentes quanto apresentações criadas do zero.
        """
        cfg = get_tenant_config()
        logger.info(f"Aplicando especificação de slides na apresentação {presentation_id} para tenant '{cfg.company_name}'...")

        try:
            presentation = self.client.presentations().get(
                presentationId=presentation_id
            ).execute()
        except Exception as e:
            err_str = str(e).lower()
            if "refresherror" in str(type(e).__name__).lower() or "refresh" in err_str or "token" in err_str or "unauthorized" in err_str:
                logger.info("Detectada falha no token em SlidesService. Alternando para Service Account da plataforma (ADC)...")
                self.client = get_slides_service(force_service_account=True)
                presentation = self.client.presentations().get(
                    presentationId=presentation_id
                ).execute()
            else:
                raise

        slides = presentation.get("slides", [])
        num_slides = len(slides)
        logger.info(f"Apresentação possui {num_slides} slides iniciais.")

        requests = []

        if num_slides > 1:
            # Caso 1: Template Matriz clonado com sucesso
            cover_slide_id = slides[0]["objectId"]
            requests.extend(self._build_cover_requests(cover_slide_id, spec))

            if spec.welcome_slide:
                welcome_slide_id = slides[1]["objectId"]
                requests.extend(self._build_welcome_requests(welcome_slide_id, spec))

            # Inserir conteúdo dinâmico a partir do índice configurado
            target_start = cfg.template.dynamic_content_start_index
            start_index = target_start if num_slides > target_start else min(2, num_slides)

            for idx, slide_spec in enumerate(spec.slides):
                insert_index = start_index + idx
                slide_id = f"content_slide_{idx+1}"
                requests.extend(self._build_content_slide_requests(slide_id, insert_index, slide_spec))

            # Atualizar último slide da matriz (Encerramento / Contato institucional)
            closing_slide_id = slides[-1]["objectId"]
            requests.extend(self._build_closing_requests(closing_slide_id, spec))
        else:
            # Caso 2: Apresentação criada do zero (Construção completa de Capa, Boas-vindas e Conteúdo)
            cover_id = "slide_cover_custom"
            requests.extend(self._build_fresh_cover_requests(cover_id, 0, spec))

            welcome_id = "slide_welcome_custom"
            requests.extend(self._build_fresh_welcome_requests(welcome_id, 1, spec))

            for idx, slide_spec in enumerate(spec.slides):
                insert_index = 2 + idx
                slide_id = f"content_slide_{idx+1}"
                requests.extend(self._build_content_slide_requests(slide_id, insert_index, slide_spec))

            # Remove o slide em branco default inicial se houver
            if num_slides == 1:
                initial_blank_id = slides[0]["objectId"]
                requests.append({"deleteObject": {"objectId": initial_blank_id}})

        # Executa tudo em lote atômico
        logger.info(f"Executando batchUpdate com {len(requests)} operações...")
        body = {"requests": requests}
        try:
            self.client.presentations().batchUpdate(
                presentationId=presentation_id,
                body=body
            ).execute()
        except Exception as e:
            err_str = str(e).lower()
            if "refresherror" in str(type(e).__name__).lower() or "refresh" in err_str or "token" in err_str or "unauthorized" in err_str:
                logger.info("Detectada falha no token no batchUpdate. Alternando para Service Account da plataforma (ADC)...")
                self.client = get_slides_service(force_service_account=True)
                self.client.presentations().batchUpdate(
                    presentationId=presentation_id,
                    body=body
                ).execute()
            else:
                raise

        url = f"https://docs.google.com/presentation/d/{presentation_id}/edit"
        logger.info(f"Apresentação concluída com sucesso! URL: {url}")
        return url

    def _build_cover_requests(self, slide_id: str, spec: PresentationSpec) -> List[Dict[str, Any]]:
        from datetime import datetime
        cfg = get_tenant_config()
        lead_name = getattr(spec, "lead_name", None) or getattr(spec, "client_name", None) or getattr(spec, "client", "") or "Cliente Corporativo"
        send_date = getattr(spec, "send_date", None) or getattr(spec, "date", None) or datetime.now().strftime("%d/%m/%Y")
        
        requests = []
        for lead_ph in cfg.template.lead_placeholders:
            requests.append({
                "replaceAllText": {
                    "containsText": {"text": lead_ph, "matchCase": False},
                    "replaceText": lead_name,
                    "pageObjectIds": [slide_id]
                }
            })

        for date_ph in cfg.template.date_placeholders:
            requests.append({
                "replaceAllText": {
                    "containsText": {"text": date_ph, "matchCase": False},
                    "replaceText": send_date,
                    "pageObjectIds": [slide_id]
                }
            })

        for ph, val in [("{{TITULO}}", spec.title), ("{{SUBTITULO}}", spec.subtitle)]:
            requests.append({
                "replaceAllText": {
                    "containsText": {"text": ph, "matchCase": False},
                    "replaceText": val,
                    "pageObjectIds": [slide_id]
                }
            })

        return requests

    def _build_closing_requests(self, slide_id: str, spec: PresentationSpec) -> List[Dict[str, Any]]:
        """Substitui o Nome e E-mail do consultor no último slide da matriz."""
        cfg = get_tenant_config()
        presenter_name = getattr(spec, "resolved_presenter_name", None) or getattr(spec, "presenter_name", None) or cfg.default_presenter_name
        presenter_email = getattr(spec, "resolved_presenter_email", None) or getattr(spec, "presenter_email", None) or cfg.default_contact_email

        requests = []
        for name_ph in cfg.template.name_placeholders:
            requests.append({
                "replaceAllText": {
                    "containsText": {"text": name_ph, "matchCase": False},
                    "replaceText": presenter_name,
                    "pageObjectIds": [slide_id]
                }
            })

        for email_ph in cfg.template.email_placeholders:
            requests.append({
                "replaceAllText": {
                    "containsText": {"text": email_ph, "matchCase": False},
                    "replaceText": presenter_email,
                    "pageObjectIds": [slide_id]
                }
            })

        return requests

    def _build_welcome_requests(self, slide_id: str, spec: PresentationSpec) -> List[Dict[str, Any]]:
        welcome = spec.welcome_slide
        obj_text = getattr(welcome, "objective", None) or getattr(welcome, "title", "Objetivo Estratégico")
        return [
            {
                "replaceAllText": {
                    "containsText": {"text": "{{OBJETIVO}}", "matchCase": False},
                    "replaceText": obj_text,
                    "pageObjectIds": [slide_id]
                }
            }
        ]

    def _build_fresh_cover_requests(self, slide_id: str, insert_idx: int, spec: PresentationSpec) -> List[Dict[str, Any]]:
        """Constrói uma Capa oficial elegante no padrão visual corporativo."""
        cfg = get_tenant_config()
        client_name = getattr(spec, "client_name", None) or getattr(spec, "client", "") or "Cliente Corporativo"
        tag_text = f"{cfg.company_name.upper()} | PROPOSTA EXECUTIVA"

        requests = [
            {"createSlide": {"objectId": slide_id, "insertionIndex": insert_idx, "slideLayoutReference": {"predefinedLayout": "BLANK"}}},
            # Barra Decorativa
            {
                "createShape": {
                    "objectId": f"{slide_id}_bar",
                    "shapeType": "RECTANGLE",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {"width": {"magnitude": 12 * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": 405 * EMU_PER_PT, "unit": "EMU"}},
                        "transform": {"scaleX": 1, "scaleY": 1, "translateX": 0, "translateY": 0, "unit": "EMU"}
                    }
                }
            },
            {
                "updateShapeProperties": {
                    "objectId": f"{slide_id}_bar",
                    "shapeProperties": {
                        "shapeBackgroundFill": {"solidFill": {"color": {"rgbColor": COLOR_PRIMARY_ACCENT}}},
                        "outline": {"propertyState": "NOT_RENDERED"}
                    },
                    "fields": "shapeBackgroundFill.solidFill.color,outline.propertyState"
                }
            },
            # Tag Institucional
            {
                "createShape": {
                    "objectId": f"{slide_id}_tag",
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {"width": {"magnitude": 600 * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": 30 * EMU_PER_PT, "unit": "EMU"}},
                        "transform": {"scaleX": 1, "scaleY": 1, "translateX": 50 * EMU_PER_PT, "translateY": 50 * EMU_PER_PT, "unit": "EMU"}
                    }
                }
            },
            {"insertText": {"objectId": f"{slide_id}_tag", "text": tag_text, "insertionIndex": 0}},
            {"updateTextStyle": {"objectId": f"{slide_id}_tag", "style": {"fontFamily": FONT_TITLE, "fontSize": {"magnitude": 12, "unit": "PT"}, "bold": True, "foregroundColor": {"opaqueColor": {"rgbColor": COLOR_PRIMARY_ACCENT}}}, "fields": "fontFamily,fontSize,bold,foregroundColor"}},
            # Título Principal
            {
                "createShape": {
                    "objectId": f"{slide_id}_title",
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {"width": {"magnitude": 620 * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": 100 * EMU_PER_PT, "unit": "EMU"}},
                        "transform": {"scaleX": 1, "scaleY": 1, "translateX": 50 * EMU_PER_PT, "translateY": 90 * EMU_PER_PT, "unit": "EMU"}
                    }
                }
            },
            {"insertText": {"objectId": f"{slide_id}_title", "text": spec.title, "insertionIndex": 0}},
            {"updateTextStyle": {"objectId": f"{slide_id}_title", "style": {"fontFamily": FONT_TITLE, "fontSize": {"magnitude": 28, "unit": "PT"}, "bold": True, "foregroundColor": {"opaqueColor": {"rgbColor": COLOR_PRIMARY_BRAND}}}, "fields": "fontFamily,fontSize,bold,foregroundColor"}},
            # Subtítulo e Cliente
            {
                "createShape": {
                    "objectId": f"{slide_id}_sub",
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {"width": {"magnitude": 620 * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": 80 * EMU_PER_PT, "unit": "EMU"}},
                        "transform": {"scaleX": 1, "scaleY": 1, "translateX": 50 * EMU_PER_PT, "translateY": 210 * EMU_PER_PT, "unit": "EMU"}
                    }
                }
            },
            {"insertText": {"objectId": f"{slide_id}_sub", "text": f"{spec.subtitle}\nPreparado para: {client_name}\nData: {spec.date or '2026'}", "insertionIndex": 0}},
            {"updateTextStyle": {"objectId": f"{slide_id}_sub", "style": {"fontFamily": FONT_BODY, "fontSize": {"magnitude": 14, "unit": "PT"}, "foregroundColor": {"opaqueColor": {"rgbColor": COLOR_TEXT_DARK}}}, "fields": "fontFamily,fontSize,foregroundColor"}}
        ]
        return requests

    def _build_fresh_welcome_requests(self, slide_id: str, insert_idx: int, spec: PresentationSpec) -> List[Dict[str, Any]]:
        """Constrói o Slide de Boas-vindas e Objetivos Estratégicos."""
        cfg = get_tenant_config()
        welcome = spec.welcome_slide
        obj_text = getattr(welcome, "objective", None) or getattr(welcome, "title", None) or "Modernização, eficiência e transformação digital corporativa."
        requests = [
            {"createSlide": {"objectId": slide_id, "insertionIndex": insert_idx, "slideLayoutReference": {"predefinedLayout": "BLANK"}}},
            # Cabeçalho
            {
                "createShape": {
                    "objectId": f"{slide_id}_head",
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {"width": {"magnitude": 650 * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": 60 * EMU_PER_PT, "unit": "EMU"}},
                        "transform": {"scaleX": 1, "scaleY": 1, "translateX": 30 * EMU_PER_PT, "translateY": 30 * EMU_PER_PT, "unit": "EMU"}
                    }
                }
            },
            {"insertText": {"objectId": f"{slide_id}_head", "text": "OBJETIVO ESTRATÉGICO\nVisão Geral e Contexto da Solução", "insertionIndex": 0}},
            {"updateTextStyle": {"objectId": f"{slide_id}_head", "style": {"fontFamily": FONT_TITLE, "fontSize": {"magnitude": 20, "unit": "PT"}, "bold": True, "foregroundColor": {"opaqueColor": {"rgbColor": COLOR_PRIMARY_BRAND}}}, "fields": "fontFamily,fontSize,bold,foregroundColor"}},
            # Caixa de Destaque
            {
                "createShape": {
                    "objectId": f"{slide_id}_box",
                    "shapeType": "ROUND_RECTANGLE",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {"width": {"magnitude": 660 * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": 250 * EMU_PER_PT, "unit": "EMU"}},
                        "transform": {"scaleX": 1, "scaleY": 1, "translateX": 30 * EMU_PER_PT, "translateY": 110 * EMU_PER_PT, "unit": "EMU"}
                    }
                }
            },
            {
                "updateShapeProperties": {
                    "objectId": f"{slide_id}_box",
                    "shapeProperties": {
                        "shapeBackgroundFill": {"solidFill": {"color": {"rgbColor": COLOR_BG_CARD}}},
                        "outline": {"outlineFill": {"solidFill": {"color": {"rgbColor": COLOR_BORDER_CARD}}}, "weight": {"magnitude": 1, "unit": "PT"}}
                    },
                    "fields": "shapeBackgroundFill.solidFill.color,outline.outlineFill.solidFill.color,outline.weight"
                }
            },
            {
                "createShape": {
                    "objectId": f"{slide_id}_box_text",
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {"width": {"magnitude": 620 * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": 210 * EMU_PER_PT, "unit": "EMU"}},
                        "transform": {"scaleX": 1, "scaleY": 1, "translateX": 50 * EMU_PER_PT, "translateY": 130 * EMU_PER_PT, "unit": "EMU"}
                    }
                }
            },
            {"insertText": {"objectId": f"{slide_id}_box_text", "text": f"🎯 Propósito da Proposta:\n\n{obj_text}\n\n• Parceria estratégica com governança e suporte especializado {cfg.company_name}.\n• Implementação acelerada utilizando as melhores práticas do setor corporativo.", "insertionIndex": 0}},
            {"updateTextStyle": {"objectId": f"{slide_id}_box_text", "style": {"fontFamily": FONT_BODY, "fontSize": {"magnitude": 12, "unit": "PT"}, "foregroundColor": {"opaqueColor": {"rgbColor": COLOR_TEXT_DARK}}}, "fields": "fontFamily,fontSize,foregroundColor"}}
        ]
        return requests

    def _build_content_slide_requests(self, slide_id: str, insertion_index: int, slide_spec: SlideSpec) -> List[Dict[str, Any]]:
        requests = []
        section_cat = getattr(slide_spec, "section_title", None) or getattr(slide_spec, "section_category", "VISÃO GERAL")

        requests.append({
            "createSlide": {
                "objectId": slide_id,
                "insertionIndex": insertion_index,
                "slideLayoutReference": {"predefinedLayout": "BLANK"}
            }
        })

        category_box_id = f"{slide_id}_cat"
        requests.extend([
            {
                "createShape": {
                    "objectId": category_box_id,
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {"width": {"magnitude": 650 * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": 25 * EMU_PER_PT, "unit": "EMU"}},
                        "transform": {"scaleX": 1, "scaleY": 1, "translateX": 30 * EMU_PER_PT, "translateY": 30 * EMU_PER_PT, "unit": "EMU"}
                    }
                }
            },
            {"insertText": {"objectId": category_box_id, "text": section_cat.upper(), "insertionIndex": 0}},
            {"updateTextStyle": {"objectId": category_box_id, "style": {"fontFamily": FONT_TITLE, "fontSize": {"magnitude": 12, "unit": "PT"}, "bold": True, "foregroundColor": {"opaqueColor": {"rgbColor": COLOR_PRIMARY_ACCENT}}}, "fields": "fontFamily,fontSize,bold,foregroundColor"}}
        ])

        title_box_id = f"{slide_id}_title"
        requests.extend([
            {
                "createShape": {
                    "objectId": title_box_id,
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {"width": {"magnitude": 650 * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": 40 * EMU_PER_PT, "unit": "EMU"}},
                        "transform": {"scaleX": 1, "scaleY": 1, "translateX": 30 * EMU_PER_PT, "translateY": 55 * EMU_PER_PT, "unit": "EMU"}
                    }
                }
            },
            {"insertText": {"objectId": title_box_id, "text": slide_spec.title, "insertionIndex": 0}},
            {"updateTextStyle": {"objectId": title_box_id, "style": {"fontFamily": FONT_TITLE, "fontSize": {"magnitude": 20, "unit": "PT"}, "bold": True, "foregroundColor": {"opaqueColor": {"rgbColor": COLOR_PRIMARY_BRAND}}}, "fields": "fontFamily,fontSize,bold,foregroundColor"}}
        ])

        cards = slide_spec.cards
        num_cards = min(len(cards), 4)
        if num_cards == 0:
            return requests

        slide_width_pt = 720
        margin_left_pt = 30
        gap_pt = 15
        available_width = slide_width_pt - (2 * margin_left_pt) - ((num_cards - 1) * gap_pt)
        card_width_pt = available_width / num_cards
        card_height_pt = 260
        card_top_pt = 105

        for card_idx, card in enumerate(cards[:num_cards]):
            card_x_pt = margin_left_pt + (card_idx * (card_width_pt + gap_pt))
            card_shape_id = f"{slide_id}_card_{card_idx}"

            requests.extend([
                {
                    "createShape": {
                        "objectId": card_shape_id,
                        "shapeType": "ROUND_RECTANGLE",
                        "elementProperties": {
                            "pageObjectId": slide_id,
                            "size": {"width": {"magnitude": card_width_pt * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": card_height_pt * EMU_PER_PT, "unit": "EMU"}},
                            "transform": {"scaleX": 1, "scaleY": 1, "translateX": card_x_pt * EMU_PER_PT, "translateY": card_top_pt * EMU_PER_PT, "unit": "EMU"}
                        }
                    }
                },
                {
                    "updateShapeProperties": {
                        "objectId": card_shape_id,
                        "shapeProperties": {
                            "shapeBackgroundFill": {"solidFill": {"color": {"rgbColor": COLOR_BG_CARD}}},
                            "outline": {"outlineFill": {"solidFill": {"color": {"rgbColor": COLOR_BORDER_CARD}}}, "weight": {"magnitude": 1, "unit": "PT"}}
                        },
                        "fields": "shapeBackgroundFill.solidFill.color,outline.outlineFill.solidFill.color,outline.weight"
                    }
                }
            ])

            card_text_id = f"{slide_id}_cardtext_{card_idx}"
            bullet_list = getattr(card, "points", None) or getattr(card, "bullets", [])
            full_card_text = f"[{card.tag}]\n{card.title}\n\n" + "\n".join([f"• {b}" for b in bullet_list])

            requests.extend([
                {
                    "createShape": {
                        "objectId": card_text_id,
                        "shapeType": "TEXT_BOX",
                        "elementProperties": {
                            "pageObjectId": slide_id,
                            "size": {"width": {"magnitude": (card_width_pt - 20) * EMU_PER_PT, "unit": "EMU"}, "height": {"magnitude": (card_height_pt - 20) * EMU_PER_PT, "unit": "EMU"}},
                            "transform": {"scaleX": 1, "scaleY": 1, "translateX": (card_x_pt + 10) * EMU_PER_PT, "translateY": (card_top_pt + 10) * EMU_PER_PT, "unit": "EMU"}
                        }
                    }
                },
                {"insertText": {"objectId": card_text_id, "text": full_card_text, "insertionIndex": 0}},
                {"updateTextStyle": {"objectId": card_text_id, "style": {"fontFamily": FONT_BODY, "fontSize": {"magnitude": 10.5, "unit": "PT"}, "foregroundColor": {"opaqueColor": {"rgbColor": COLOR_TEXT_DARK}}}, "fields": "fontFamily,fontSize,foregroundColor"}}
            ])

        return requests
