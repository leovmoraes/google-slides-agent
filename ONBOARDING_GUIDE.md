# 🚀 Guia de Implantação e Pré-requisitos em Novos Clientes (Onboarding Guide)

Este documento estabelece o **passo a passo padronizado, os pré-requisitos técnicos e a matriz de segurança** para a implantação do **Enterprise Slide Generator** em um novo cliente corporativo Google Cloud e Google Workspace.

---

## 🧭 Visão Geral da Arquitetura e Modelo de Segurança

A solução adota a arquitetura **Zero-Trust / User-in-the-Loop**:
1. **Ambiente 100% In-Tenant:** O código, containers e modelos rodam exclusivamente dentro do projeto GCP do próprio cliente. Nenhum dado corporativo trafega para ambientes externos.
2. **Zero-Service-Account para Arquivos:** A Service Account do container **NÃO** acessa arquivos do Google Drive e não requer Domain-Wide Delegation.
3. **Delegação OAuth do Usuário Final:** As apresentações são clonadas e geradas diretamente no **"Meu Drive" do próprio usuário** autenticado que fez o pedido no Gemini Enterprise, respeitando as políticas de governança e cotas do Workspace do cliente.

```mermaid
flowchart TD
    subgraph ClientWorkspace["🏢 Google Workspace do Cliente"]
        User["👤 Usuário Corporativo"]
        GE["🤖 Gemini Enterprise Agent Space"]
        Drive["📁 Meu Drive do Usuário<br/>(Arquivo Final Gerado)"]
        Matrix["📑 Apresentação Matriz Homologada<br/>(Drive Compartilhado / Leitor)"]
    end

    subgraph ClientGCP["☁️ Projeto GCP do Cliente"]
        RE["⚡ Vertex AI Agent Runtime<br/>(Reasoning Engine Container)"]
        Bucket["🪣 Staging Cloud Storage Bucket"]
        OAuth["🔐 OAuth 2.0 Web Client"]
    end

    User -->|Interage| GE
    GE -->|Requisição com Token OAuth do Usuário| RE
    RE -->|Clona e Edita com Credencial do Usuário| Matrix
    Matrix -->|Grava Cópia Editável| Drive
    RE -->|Lê Artefatos| Bucket
```

---

## 📋 Checklist Rápido de Pré-requisitos

| Item | Responsável Técnico | Tempo Estimado | Status |
| :--- | :--- | :---: | :---: |
| **1. Projeto GCP & Faturamento** | Administrador de Cloud | 5 min | [ ] |
| **2. Ativação de APIs Google Cloud** | Engenheiro de Cloud / DevOps | 5 min | [ ] |
| **3. Bucket de Staging** | Engenheiro de Cloud / DevOps | 2 min | [ ] |
| **4. Service Account de Runtime** | Engenheiro de Cloud / DevOps | 5 min | [ ] |
| **5. Configuração OAuth 2.0 (Workspace)** | Administrador de Workspace / GCP | 10 min | [ ] |
| **6. Apresentação Matriz no Google Slides** | Time de Marketing / Design do Cliente | 10 min | [ ] |
| **7. Preenchimento do `tenant_config.yaml`** | Especialista de Implantação | 5 min | [ ] |
| **8. Deploy e Homologação** | Especialista de Implantação | 10 min | [ ] |

---

## 🛠️ Passo a Passo Detalhado de Implantação

### Fase 1: Projeto GCP e Habilitação de APIs

1. Criar ou selecionar o projeto no Google Cloud Console com Billing ativo.
2. Executar o comando abaixo no Cloud Shell ou terminal autenticado com `gcloud`:

```bash
export PROJECT_ID="ID_DO_PROJETO_DO_CLIENTE"
export REGION="us-central1"

gcloud config set project $PROJECT_ID

# Ativação das APIs mandatárias
gcloud services enable \
  aiplatform.googleapis.com \
  discoveryengine.googleapis.com \
  slides.googleapis.com \
  drive.googleapis.com \
  cloudbuild.googleapis.com \
  storage.googleapis.com \
  run.googleapis.com \
  logging.googleapis.com
```

3. Criar o bucket de staging para artefatos do Reasoning Engine na mesma região do deploy:

```bash
gsutil mb -p $PROJECT_ID -l $REGION gs://${PROJECT_ID}-slides-agent-artifacts
```

---

### Fase 2: Contas de Serviço & Permissões (IAM)

Criar a Service Account dedicada que executará o container no Vertex AI Agent Runtime:

```bash
# 1. Criação da Service Account
gcloud iam service-accounts create slides-agent-runner \
  --display-name="Slide Master Agent Runtime Runner" \
  --description="Executa o container do Reasoning Engine no Vertex AI"

# 2. Concessão dos papéis mínimos recomendados
export SA_EMAIL="slides-agent-runner@${PROJECT_ID}.iam.gserviceaccount.com"

# Permissão para chamar Vertex AI e invocar modelos Gemini
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/aiplatform.user"

# Permissão para ler artefatos do bucket de staging
gsutil iam ch serviceAccount:${SA_EMAIL}:objectViewer gs://${PROJECT_ID}-slides-agent-artifacts

# Permissão para emitir logs corporativos
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/logging.logWriter"
```

---

### Fase 3: Configuração do OAuth 2.0 (Google Workspace)

Para que o agente tenha autorização para clonar a apresentação para o "Meu Drive" do colaborador:

1. Acesse o console do Google Cloud: **APIs e Serviços** $\rightarrow$ **Tela de permissão OAuth**.
2. Selecione o tipo de usuário: **Interno** *(Internal)*.
3. Preencha as informações básicas:
   * **Nome do Aplicativo:** `Gerador de Apresentações Corporativas` (ou nome preferido do cliente).
   * **E-mail de suporte:** E-mail de TI ou suporte da organização.
4. **Escopos Obrigatórios:**
   * `https://www.googleapis.com/auth/presentations` *(Criar e editar apresentações)*
   * `https://www.googleapis.com/auth/drive` *(Clonar arquivos e configurar compartilhamento)*
   * `https://www.googleapis.com/auth/cloud-platform` *(Integração com Gemini Enterprise)*
5. Salve e continue.
6. Vá em **Credenciais** $\rightarrow$ **Criar Credenciais** $\rightarrow$ **ID do cliente OAuth**:
   * **Tipo de Aplicativo:** *Aplicativo da Web (Web Application)*.
   * **Nome:** `slides-agent-auth`.
   * **Origens e Redirecionamentos:** Preencha conforme as URLs fornecidas pelo Gemini Enterprise na criação da Extensão.
   * Anote o **Client ID** e o **Client Secret**.

---

### Fase 4: Preparação da Apresentação Matriz (Google Slides)

A apresentação matriz é o template institucional homologado pela marca do cliente.

#### 1. Organização dos Slides
* **Slide 0 (Capa Oficial):** Deve conter os placeholders textuais:
  * `Nome do Lead` (substituído pelo cliente destinatário da proposta)
  * `[Data de Envio]` (substituído pela data da proposta)
* **Slides Intermediários Fixos (Slides 1 a 4):**
  * Slides de Visão Geral, Quem Somos, Clientes, Metodologia ou Certificações que a organização queira sempre manter.
* **Slide de Conteúdo Dinâmico (Slide 5 em diante):**
  * O motor inserirá os slides de conteúdo gerados a partir do índice configurado (`dynamic_content_start_index`).
* **Último Slide (Contato e Fechamento):**
  * Deve conter o placeholder do nome do consultor: `Nome Sobrenome`
  * Deve conter o placeholder do e-mail: `email@empresa.com`

#### 2. Permissão de Acesso ao Arquivo Matriz
* O arquivo deve residir em um **Drive Compartilhado** da organização ou ter a permissão de compartilhamento ajustada para:
  * **Qualquer pessoa no domínio com o link:** `Leitor`.
* Anote o **ID da Apresentação** (presente na URL do Google Slides):
  ```
  https://docs.google.com/presentation/d/[TEMPLATE_PRESENTATION_ID]/edit
  ```

#### 3. Logotipo da Marca
* Uma imagem quadrada (PNG com fundo transparente ou sólido, idealmente **300x300 pixels**), salva como `logo.png` na raiz do projeto.

---

### Fase 5: Configuração do Tenant (`tenant_config.yaml`)

Na raiz do projeto, crie o arquivo `tenant_config.yaml` com as diretrizes do cliente:

```yaml
tenant:
  company_name: "Acme Corporation"
  company_slug: "acme"
  company_domain: "acme.com"
  tagline: "Inovação & Eficiência Corporativa"

agent:
  display_name: "Gerador de Apresentações Corporativas"
  description: "Criação automatizada de propostas e apresentações corporativas no Google Slides via IA."
  icon_path: "logo.png"
  default_presenter_name: "Equipe Especialista"
  default_contact_email: "contato@acme.com"

design_system:
  primary_color: "#003366"       # Cor primária institucional (títulos principais)
  secondary_color: "#FF9900"     # Cor secundária / destaque (tags de cartões, numeração)
  accent_color: "#28A745"        # Cor de ênfase
  text_primary: "#202124"        # Cor do texto principal
  text_secondary: "#5F6368"      # Cor do texto secundário
  card_bg: "#FFFFFF"             # Fundo dos blocos de conteúdo
  slide_bg: "#F5F7FA"            # Fundo dos slides
  card_border: "#E8EAED"         # Borda suave dos cartões
  font_title: "Poppins"          # Tipografia de títulos
  font_body: "Inter"             # Tipografia do corpo

template:
  default_matrix_id: "COLOQUE_AQUI_O_ID_DA_MATRIZ_DO_CLIENTE"
  dynamic_content_start_index: 5

llm:
  model_name: "gemini-3.7-flash"
  temperature: 0.2
```

---

### Fase 6: Execução do Deploy

#### Opção A: Deploy Direto via Script Python
```bash
export GCP_PROJECT_ID="ID_DO_PROJETO_DO_CLIENTE"
export STAGING_BUCKET="gs://${GCP_PROJECT_ID}-slides-agent-artifacts"
export DEPLOY_LOCATION="us-central1"

python deploy_agent.py
```

#### Opção B: Deploy via Google Agents CLI
```bash
agents-cli deploy \
  --service-name "Gerador de Apresentações Corporativas" \
  --project $GCP_PROJECT_ID \
  --region us-central1 \
  --no-confirm-project
```

---

### Fase 7: Publicação e Registro no Gemini Enterprise

1. Acesse o **Google Cloud Console** $\rightarrow$ **Agent Space / Discovery Engine** do cliente.
2. Em **Extensões / Ações de Agentes**, adicione a extensão apontando para o Reasoning Engine deployado.
3. Configure a autorização OAuth vinculando o **Client ID** e **Client Secret** criados na Fase 3 sob a chave de autenticação `slides-agent-auth`.
4. Carregue o ícone `logo.png` para identificação visual limpa no chat do Gemini Enterprise.
5. Realize o teste de homologação solicitando uma apresentação de teste (ex: *"Crie uma proposta de modernização em nuvem para o lead FinTech Solutions, apresentada por Carlos Silva"*).

---

## ❓ Diagnóstico de Problemas Comuns (Troubleshooting)

### 1. Erro `403 Forbidden` ou `File not found` na clonagem do template
* **Causa:** O usuário autenticado ou a credencial não tem permissão de leitura no arquivo matriz.
* **Solução:** Verifique se o template está compartilhado com o domínio da organização como `Leitor`.

### 2. Mensagem de aviso pedindo autorização no Gemini Enterprise
* **Causa:** O usuário ainda não autorizou a extensão OAuth no Gemini Enterprise.
* **Solução:** Na primeira utilização, o usuário deve clicar no botão de autorização na interface do Gemini Enterprise para consentir o acesso aos escopos do Google Slides e Google Drive.

### 3. Falha de modelo `404 Not Found` no Gemini
* **Causa:** A região da chamada Vertex AI está divergente da disponibilidade do modelo (Gemini 3.7 Flash utiliza `location="global"` ou regiões homologadas).
* **Solução:** Mantenha `GCP_REGION="global"` no `.env` e confirme se o projeto tem acesso à Vertex AI.

---

## 📞 Suporte e Manutenção
Para novos templates ou ajustes de layout, basta atualizar os parâmetros no `tenant_config.yaml` sem necessidade de alterar o código-fonte da aplicação.
