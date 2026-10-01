# Enterprise Slide Generator (White-Label ADK Multi-Agent Solution)

Solução corporativa turnkey baseada em **Workflow Multi-Agente com Google Agent Development Kit (ADK / Python)** e **Vertex AI Agent Runtime (Reasoning Engine)**, utilizando a família de modelos **Gemini** (padrão `gemini-3.7-flash`). 

Projetada para ser implantada em qualquer organização Google Cloud & Google Workspace, automatizando a criação de apresentações corporativas, propostas comerciais e decks executivos no **Google Slides** diretamente a partir do **Gemini Enterprise**.

> [!TIP]
> **Implantação em Novos Clientes:** Para o guia passo a passo completo de implantação, pré-requisitos técnicos, configuração de APIs e permissões de Workspace, consulte o [**Guia de Implantação e Pré-requisitos (ONBOARDING_GUIDE.md)**](ONBOARDING_GUIDE.md).

---

## 🏗️ Arquitetura da Solução

```mermaid
flowchart TD
    subgraph ClientOrg["🏢 Google Workspace & Cloud da Organização"]
        User["👤 Usuário Corporativo<br/>(Gemini Enterprise)"]
        GE["🤖 Gemini Enterprise Agent Space<br/>(Extensão com Logo e Nome do Tenant)"]
        Drive["📁 Google Drive do Usuário<br/>(Arquivo criado no Meu Drive)"]
        Template["📑 Apresentação Matriz Homologada<br/>(Google Slides da Empresa)"]
    end

    subgraph ProductCore["⚙️ Enterprise Slide Generator (Core Engine)"]
        Config["📜 tenant_config.yaml / .env<br/>(Cores, Fontes, Domínio, Persona)"]
        Planner["🧠 Agente 1: Content & Design Planner<br/>(Gemini 3.7 Flash + Schema Pydantic)"]
        Builder["🔨 Agente 2: Slide Master Builder<br/>(Google Slides API + Batch Updates)"]
    end

    subgraph GCPInfra["☁️ Projeto Google Cloud (Single-Tenant)"]
        RE["⚡ Vertex AI Agent Runtime<br/>(Reasoning Engine Container)"]
        OAuth["🔐 OAuth 2.0 Client<br/>(Delegação do Usuário Final)"]
    end

    User -->|Interage| GE
    GE -->|Chamada com OAuth do Usuário| RE
    RE -->|Lê Marca & Regras| Config
    RE --> Planner
    Planner -->|JSON Spec Validado| Builder
    Builder -->|Clona Matriz via OAuth| Template
    Builder -->|Gera Slides e Compartilha| Drive
    Builder -->|Retorna URL| User
```

---

## 🚀 Principais Características White-Label

1. **100% Desacoplado e Parametrizável:**
   - Nome da organização, slogan, domínio de e-mail e personas definidos via `tenant_config.yaml` ou variáveis de ambiente.
   - Nenhuma dependência rígida de identidades pré-fixadas no código.

2. **Design System Dinâmico:**
   - Paleta de cores corporativa (`primary_color`, `secondary_color`, `accent_color`) configurável em formato Hexadecimal (`#RRGGBB`).
   - Tipografia homologada (`font_title`, `font_body`) e layouts proporcionais para formato 16:9 widescreen.

3. **Compatibilidade Ampla de Matriz (Google Slides):**
   - Placeholders configuráveis para Lead/Cliente, Data de Envio, Apresentador e E-mail de Contato.
   - Preserva slides institucionais (missão, clientes, certificações) na sequência original da matriz.
   - Inserção dinâmica dos blocos de conteúdo a partir do índice configurado (`dynamic_content_start_index`).

4. **Zero-Service-Account (Arquitetura de Delegação):**
   - Os arquivos são criados e clonados diretamente dentro do **"Meu Drive" do próprio usuário** autenticado, sem consumo de cotas de service accounts ou necessidade de compartilhamento manual de pastas.

---

## ⚙️ Configuração do Tenant (`tenant_config.yaml`)

Para configurar o produto para uma nova organização ou cliente, basta criar o arquivo `tenant_config.yaml` na raiz do projeto (utilize o modelo [`tenant_config.yaml.example`](tenant_config.yaml.example) como base):

```yaml
tenant:
  company_name: "Acme Corporation"
  company_slug: "acme"
  company_domain: "acme.com"
  tagline: "Inovação & Excelência Corporativa"

agent:
  display_name: "Gerador de Apresentações Corporativas"
  description: "Criação automatizada de propostas e apresentações corporativas no Google Slides via IA."
  icon_path: "logo.png"
  default_presenter_name: "Equipe Especialista"
  default_contact_email: "contato@acme.com"

design_system:
  primary_color: "#003366"       # Cor primária (títulos, cabeçalhos)
  secondary_color: "#FF9900"     # Cor secundária (tags, destaques)
  accent_color: "#28A745"        # Cor de ênfase
  text_primary: "#202124"        # Texto principal
  text_secondary: "#5F6368"      # Texto secundário
  card_bg: "#FFFFFF"             # Fundo dos cards
  slide_bg: "#F5F7FA"            # Fundo suave
  card_border: "#E8EAED"         # Borda dos cards
  font_title: "Poppins"
  font_body: "Inter"

template:
  default_matrix_id: "SEU_TEMPLATE_ID_GOOGLE_SLIDES"
  dynamic_content_start_index: 5

llm:
  model_name: "gemini-3.7-flash"
  temperature: 0.2
```

### Sobrescrita via Variáveis de Ambiente

Todas as opções também podem ser injetadas diretamente via variáveis de ambiente no container ou `.env`:

| Variável | Descrição | Exemplo |
| :--- | :--- | :--- |
| `COMPANY_NAME` | Nome da organização | `Acme Corp` |
| `COMPANY_DOMAIN` | Domínio do Google Workspace | `acme.com` |
| `PRIMARY_COLOR` | Cor primária corporativa em Hex | `#003366` |
| `SECONDARY_COLOR` | Cor secundária / destaque em Hex | `#FF9900` |
| `TEMPLATE_PRESENTATION_ID` | ID do Google Slides matriz | `19F33...piI` |
| `DYNAMIC_CONTENT_START_INDEX` | Índice de início do conteúdo gerado | `5` |
| `GEMINI_MODEL` | Versão do modelo Gemini | `gemini-3.7-flash` |

---

## 🛠️ Instalação e Desenvolvimento Local

### 1. Pré-requisitos
- Python 3.11 a 3.13 instalado.
- Gerenciador de dependências [`uv`](https://docs.astral.sh/uv/) instalado.
- Projeto no Google Cloud com as seguintes APIs habilitadas:
  - `aiplatform.googleapis.com` (Vertex AI)
  - `slides.googleapis.com` (Google Slides API)
  - `drive.googleapis.com` (Google Drive API)
  - `discoveryengine.googleapis.com` (Gemini Enterprise / Agent Platform)

### 2. Configurar o Ambiente Local

```bash
# Sincronizar dependências e criar o ambiente virtual
uv sync

# Ativar ambiente virtual
source .venv/bin/activate

# Executar a suíte de testes unitários e integração
pytest tests/unit tests/test_schema.py tests/test_workflow.py
```

### 3. Autenticação Local para Testes
Crie um cliente OAuth 2.0 Web ou Desktop no Google Cloud Console e salve as credenciais em `credentials.json`.
Na primeira execução local, o fluxo OAuth gerará o `token.json` automaticamente.

---

## 🚀 Implantação no Vertex AI Agent Runtime

O produto suporta deploy simplificado via script Python nativo ou via Google Agents CLI (`agents-cli`).

### Opção 1: Deploy Direto via Script
```bash
python deploy_agent.py
```

### Opção 2: Deploy via `agents-cli`
```bash
agents-cli deploy \
  --service-name "Gerador de Apresentações Corporativas" \
  --project SEU_PROJECT_ID \
  --region us-central1 \
  --no-confirm-project
```

### Atualização de Variáveis de Ambiente no Cloud Run / Vertex AI
Para atualizar parâmetros sem necessidade de rebuild completo da imagem:

```bash
# Exemplo: Atualizar cor primária e nome do cliente
gcloud run services update NOME_DO_SERVICO \
  --region us-central1 \
  --update-env-vars COMPANY_NAME="Novo Cliente",PRIMARY_COLOR="#123456"
```

---

## 🔄 Como Atualizar ou Substituir o Modelo Gemini

O motor de IA foi completamente desacoplado da lógica de geração de slides. Você pode alternar para qualquer modelo homologado da família Gemini:

```bash
# Atualizar a variável de ambiente para um novo modelo (ex: Gemini 4)
gcloud run services update NOME_DO_SERVICO \
  --region us-central1 \
  --update-env-vars GEMINI_MODEL="gemini-4.0-flash"
```

---

## 💰 Estimativa de Investimento por Slide (Gemini 3.7 Flash)

Baseado na precificação oficial do **Gemini 3.7 Flash Standard**:

| Item | Taxa Oficial por Milhão de Tokens |
| :--- | :--- |
| **Input Tokens (Prompt + Briefing + Schema)** | **$0.75** / 1 milhão de tokens |
| **Output Tokens (JSON Estruturado de Slides)** | **$3.75** / 1 milhão de tokens |

> *Taxas promocionais vigentes até 31 de dezembro de 2026. Preços dobram a partir de 1º de janeiro de 2027.*

### Consumo Médio por Apresentação (3 a 5 Slides Dinâmicos)
- **Input médio:** ~1.200 tokens $\approx$ **$0.0009**
- **Output médio:** ~1.500 tokens $\approx$ **$0.0056**
- **Custo total por apresentação:** $\approx$ **$0.0065** (~$0,0017 por slide dinâmico)
- **Custo estimado para 1.000 slides gerados:** $\approx$ **$1.70** (um dólar e setenta centavos)

---

## 🔒 Segurança, Privacidade e Governança Corporativa

- **Dados 100% In-Tenant:** Nenhum dado corporativo trafega fora do projeto Google Cloud e Google Workspace do próprio cliente.
- **Isolamento de Credenciais:** As chaves de API e tokens OAuth utilizam os escopos mínimos necessários (`drive`, `presentations`, `cloud-platform`).
- **Conformidade com LGPD/GDPR:** Todo o processamento analítico é efetuado de forma efêmera e sem armazenamento persistente de briefings nas camadas intermediárias.