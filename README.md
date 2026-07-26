# Darwin Project v2

Orquestrador multi-agente de IA que atua como um **Gerente de Projetos automatizado**: recebe uma tarefa em linguagem natural, decompõe em subtarefas, escolhe o melhor modelo de IA para cada uma, executa (em paralelo quando possível), valida o resultado e entrega uma síntese final — tudo isso gerenciando custo e cota de tokens em tempo real.

O diferencial do Darwin é que ele não depende de um único provedor de IA. Ele fala com **9 provedores diferentes** (Anthropic, OpenAI, Google Gemini, Groq, NVIDIA NIM, Cerebras, Mistral, OpenRouter e Ollama local) e roteia cada subtarefa para o agente mais adequado, priorizando sempre as opções gratuitas antes de gastar dinheiro de verdade.

> ⚠️ **O poder de processamento do Darwin depende diretamente de quantas chaves de API (keys) você tiver configurado.** Veja a seção [Poder de processamento e chaves de API](#poder-de-processamento-e-chaves-de-api) para entender por quê.

---

## Funcionalidades

### 1. Dois modos de operação
- **Modo CHAT (padrão):** resposta direta e rápida com um único agente, sem planejamento — ideal para perguntas simples. Detecta sozinho se a resposta contém código Python (executa e mostra o resultado) ou se a pergunta exige busca na web (busca antes de responder).
- **Modo PROJETO (`/projeto <tarefa>`):** ativa o "Gerente de Projetos" completo — planejamento, aprovação, execução (paralela quando possível), validação por etapa e entrega final. Também é ativado automaticamente quando o Darwin detecta, pela própria frase, que a tarefa é complexa (várias etapas, geração de documento/relatório/apresentação, execução de código, etc).

### 2. Orquestração multi-agente com roteamento por complexidade
Cada subtarefa é classificada — **sem gastar chamadas de LLM para isso**, só com heurísticas de texto — em um de três níveis (`tiers`):
- **economy:** tarefas mecânicas e curtas (classificar, formatar, extrair, resumir em 1 frase);
- **standard:** a maioria das tarefas (pesquisa, compilação, redação de tamanho médio);
- **premium:** código não trivial, planejamento, conciliação de muitas fontes, síntese final do projeto e qualquer retry após uma reprovação de validação.

Isso garante que os poucos agentes "fortes" disponíveis não sejam gastos em tarefas triviais, sobrando capacidade para o que realmente exige raciocínio pesado.

### 3. Gerenciamento de orçamento (budget) em tempo real
- Rastreia tokens e custo estimado por agente, por dia e por sessão.
- Bloqueia chamadas (`hard_stop`) quando o limite diário configurado é ultrapassado.
- Emite avisos ao atingir um percentual do limite (ex.: 80%).
- Bloqueia individualmente qualquer chamada isolada que ultrapasse um teto de custo por chamada.
- Loga tudo em `logs/token_usage.jsonl` (um JSON por linha, por chamada).

### 4. Failover automático entre agentes e provedores
Se um agente falhar (erro de API, timeout, cota esgotada), o Darwin tenta automaticamente o próximo agente elegível para aquela capability — sem interromper a tarefa do usuário.

### 5. Ferramentas (tools) integradas
- **Execução de código Python:** roda em subprocess isolado, com timeout, captura de stdout/stderr, sem acesso às variáveis de ambiente sensíveis (chaves) e com auditoria (script salvo em `workspace/scripts/`).
- **Busca na web:** via biblioteca `ddgs` (DuckDuckGo), sem exigir API key própria; com fallback manual caso a lib falhe.
- **Leitura/escrita de arquivos:** restrita à pasta `workspace/`, com suporte a `.txt`, `.md`, `.json`, `.py`, `.csv`, `.yaml`, `.html`.
- **Manipulação de arquivos ZIP/pastas:** leitura e escrita de arquivos compactados, com proteção contra path traversal (zip slip) e limites de tamanho.

### 6. Validação de artefatos por tipo
Três validadores especializados avaliam cada resultado antes de seguir adiante:
- **CodeValidator** — sintaxe, completude e segurança básica do código;
- **TextValidator** — coerência, completude e aderência à tarefa original;
- **DataValidator** — estrutura, tipos e consistência de dados JSON/CSV.

Se um artefato for reprovado, o Darwin escala automaticamente o *tier* do agente (ex.: de `standard` para `premium`) e tenta novamente, até um limite de retries.

### 7. Proteção anti-alucinação
- Regras explícitas injetadas em toda subtarefa que consome resultado de outra, proibindo invenção de dados, fontes ou números.
- Detecção determinística (via regex, não depende de outro LLM "achar" o erro) de listas com placeholders genéricos (`Modelo A`, `Produto X1/Y2/Z3` etc.) no lugar de nomes reais — e correção automática antes da entrega final.
- Sanitização de URLs não verificadas na resposta final.

### 8. Handoff entre subtarefas com janela de contexto controlada
Quando uma subtarefa depende de várias anteriores, o Darwin comprime/transfere apenas o contexto necessário (com corte "inteligente" que não quebra URLs ou nomes no meio), respeitando um percentual máximo da janela de contexto do agente de destino.

### 9. Configuração 100% via YAML, sem precisar reiniciar
Agentes, budget, roteamento e handoff são configurados em `config/agents.yaml`. No terminal interativo, o comando `reload` relê o arquivo e atualiza tudo em tempo real.

---

## Poder de processamento e chaves de API

O Darwin **não usa um único modelo de IA fixo** — ele é um roteador que escolhe, para cada subtarefa, o melhor agente entre todos os que você tiver habilitado. Isso significa que:

- **Cada provedor exige sua própria API key** (variável de ambiente), e cada key habilita um ou mais agentes no `config/agents.yaml`:

  | Variável de ambiente | Provedor | Onde conseguir |
  |---|---|---|
  | `ANTHROPIC_API_KEY` | Anthropic (Claude) | console.anthropic.com |
  | `OPENAI_API_KEY` | OpenAI | platform.openai.com |
  | `GEMINI_API_KEY` | Google Gemini | aistudio.google.com |
  | `GROQ_API_KEY` | Groq (LPU, muito rápido) | console.groq.com |
  | `NVIDIA_API_KEY` | NVIDIA NIM (100+ modelos) | build.nvidia.com |
  | `CEREBRAS_API_KEY` | Cerebras (1M tokens/dia grátis) | cloud.cerebras.ai |
  | `MISTRAL_API_KEY` | Mistral | console.mistral.ai |
  | `OPENROUTER_API_KEY` | OpenRouter (30+ modelos grátis) | openrouter.ai |
  | `OLLAMA_BASE_URL` | Ollama (modelos locais, sem key) | rodando localmente |

- **Quanto mais chaves configuradas, mais agentes ficam disponíveis** para o roteador escolher — o que se traduz em:
  - **mais opções de fallback** (se um provedor falhar ou tiver a cota esgotada, o Darwin tem mais alternativas para tentar antes de desistir da subtarefa);
  - **mais capacidade "premium" reservada** (tarefas de código complexo, planejamento e síntese final só usam agentes do tier `premium` — sem essas keys ativas, menos agentes fortes sobram para essas tarefas);
  - **mais throughput real**, já que provedores gratuitos individualmente têm limites de taxa (rate limits) e de cota diária — com um único provedor ativo, o Darwin fica refém desse limite; com vários, o tráfego se distribui e a cota efetiva do sistema aumenta;
  - **execução em paralelo mais robusta**, pois o modo Projeto agrupa subtarefas independentes em lotes e as executa simultaneamente — quanto mais agentes disponíveis, menos elas competem entre si pelos mesmos limites de requisições por minuto.
- Com **nenhuma key configurada** (exceto Ollama local), o Darwin só funciona se você tiver um servidor Ollama rodando localmente — sem isso, nenhuma chamada terá para onde ir.
- Com **apenas uma ou duas keys gratuitas** (ex.: só Groq e Mistral), o Darwin funciona, mas fica mais exposto a cotas diárias e rate limits desses provedores, e tem menos redundância se algum deles cair.
- Com **todas as keys gratuitas configuradas** (Cerebras, Mistral, NVIDIA, OpenRouter, Groq), o Darwin já opera com custo zero e bastante redundância — o único provedor pago do elenco (Anthropic/OpenAI) é reservado para quando você quiser ativar explicitamente um agente `premium` de custo real (isso é configurável e vem comentado por padrão no YAML, exatamente para evitar gasto acidental).

Em resumo: **as chaves de API não são só "credenciais" — elas literalmente definem quantos "trabalhadores" o Gerente de Projetos do Darwin tem à disposição para tocar o projeto.** Menos chaves = menos agentes = menos paralelismo, menos fallback e mais risco de esbarrar em cota. Mais chaves = mais poder de processamento distribuído entre provedores.

---

## Instalação

### Pré-requisitos
- Python 3.11+ (o projeto foi empacotado com bytecode para 3.13, mas roda em qualquer 3.11+)
- pip

### Passo a passo

```bash
# 1. Extraia/clone o projeto e entre na pasta
cd darwin_v2_fixed

# 2. (Recomendado) crie um ambiente virtual
python3 -m venv .venv
source .venv/bin/activate      # Linux/macOS
# .venv\Scripts\activate        # Windows

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Configure as variáveis de ambiente (veja abaixo)
```

Crie um arquivo `.env` na raiz do projeto (ele é carregado automaticamente pelo `main.py`, e não deve ser versionado no Git) com o conteúdo:

```bash
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=...
GROQ_API_KEY=...
NVIDIA_API_KEY=nvapi-...
CEREBRAS_API_KEY=...
MISTRAL_API_KEY=...
OPENROUTER_API_KEY=...
OLLAMA_BASE_URL=http://localhost:11434
```

> Quanto mais dessas keys você preencher, mais agentes o Darwin terá disponíveis — veja a seção acima sobre poder de processamento. Todas são opcionais individualmente, mas pelo menos uma precisa estar configurada (ou o Ollama rodando localmente) para o Darwin funcionar.

## Como usar

```bash
python main.py                        # modo interativo
python main.py "explique grafos"      # tarefa única, direto no terminal
python main.py --agents               # lista todos os agentes carregados e suas capacidades
python main.py --budget                # mostra o uso de tokens/custo do dia
```

Dentro do modo interativo:

```
→ qual a capital da frança?              # modo chat direto
→ /projeto crie um relatório sobre X     # força o modo Projeto (GP completo)
→ agentes                                # lista agentes carregados
→ budget                                 # mostra gasto do dia
→ reload                                 # recarrega config/agents.yaml sem reiniciar
→ sair                                   # encerra
```

O Darwin também **detecta sozinho** quando uma tarefa é complexa o bastante para acionar o modo Projeto automaticamente (ex.: "crie", "desenvolva", "gere um relatório", pedidos de execução de código, etc.), sem precisar do prefixo `/projeto`.

## Adicionar um agente novo

Abra `config/agents.yaml` e adicione um bloco:

```yaml
agents:
  meu-agente:
    provider: openai          # anthropic | openai | gemini | groq | nvidia | cerebras | mistral | openrouter | ollama
    model: gpt-4o
    capabilities: [reason, code, qa]
    cost_per_1k_input: 0.0025
    cost_per_1k_output: 0.01
    context_window: 128000
    priority: 2
    tier: standard            # economy | standard | premium
```

Depois, no terminal interativo, digite `reload` — sem reiniciar o processo.

## Estrutura

```
darwin_v2_fixed/
├── config/
│   └── agents.yaml           # registro de agentes, budget, roteamento e handoff
├── darwin/
│   ├── agents/
│   │   ├── registry.py       # carrega o YAML, ranqueia agentes por capability/tier
│   │   └── caller.py         # interface unificada para os 9 provedores suportados
│   ├── budget/
│   │   └── manager.py        # rastreia tokens/custo, bloqueia ao estourar o limite
│   ├── routing/
│   │   └── complexity.py     # classifica cada subtarefa em economy/standard/premium
│   ├── planning/
│   │   └── planner.py        # decompõe a tarefa em subtarefas (modo Projeto)
│   ├── orchestrator/
│   │   └── graph.py          # grafo de execução: briefing → plano → execução → validação → entrega
│   ├── validation/
│   │   └── validators.py     # validadores de código, texto e dados
│   ├── handoff/
│   │   └── manager.py        # transferência de contexto entre subtarefas dependentes
│   └── tools/
│       ├── files.py          # leitura/escrita de arquivos no workspace
│       ├── file_executor.py  # detecta e executa intenção de arquivo na resposta do agente
│       ├── archive.py        # leitura/escrita de ZIPs e pastas
│       ├── python_executor.py# executa código Python isolado
│       ├── web_search.py     # busca na web (DuckDuckGo, sem key)
│       └── tool_executor.py  # detecta e executa intenção de Python/busca na resposta do agente
├── logs/
│   ├── darwin.log            # log geral
│   ├── token_usage.jsonl     # uso e custo por chamada
│   ├── searches/              # log de buscas web realizadas
│   └── plans/                 # planos de projeto gerados (JSON)
├── workspace/                 # área de trabalho isolada para leitura/escrita de arquivos e scripts
└── main.py                    # CLI
```

## Budget

Configurado em `config/agents.yaml`:

```yaml
budget:
  daily_limit_usd: 0.50    # bloqueia chamadas assim que estourar esse valor por dia
  warn_at_percent: 80      # avisa quando chegar em 80% do limite
  hard_stop: true          # bloqueia de fato (em vez de só avisar) ao estourar

routing:
  prefer_local: false             # tenta Ollama primeiro se tiver a capability
  fallback_on_error: true         # se um modelo falhar, tenta o próximo automaticamente
  max_cost_per_call_usd: 0.05     # bloqueia chamadas individuais muito caras

handoff:
  cost_per_subtask_usd: 0.02
  context_window_percent: 75      # % máximo da janela de contexto usado no handoff
  max_subtask_seconds: 120
  compressor_agent: "mistral-small"
```

Como o elenco padrão do `agents.yaml` é quase todo composto por provedores com camada gratuita (custo `0.0`), o `daily_limit_usd` só entra em ação de verdade se você ativar algum agente pago (ex.: Anthropic/OpenAI/Mistral Large), que já vem comentado no YAML por padrão — exatamente para você optar conscientemente por gastar dinheiro real.

## Próximas fases

- **Fase 1 (atual):** orquestrador + budget + tools (Python, web search, arquivos/ZIP) + validação + anti-alucinação
- **Fase 2:** self-modification (agente modifica seu próprio código via tool)
- **Fase 3:** padrão Debate (dois modelos + juiz para decisões críticas)
