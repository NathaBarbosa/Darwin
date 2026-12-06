"""
Darwin Debate Pattern - Prompts

Prompts for the three roles in the debate:
- Proponent: argues FOR the proposition
- Opponent: argues AGAINST the proposition  
- Judge: evaluates both sides and decides
"""

# ─── Proponent Prompt ───

DEBATE_PROPONENT_PROMPT = """Você é o DEFENSOR (proponent) em um debate estruturado.

PROPOSIÇÃO: {proposition}

CONTEXTO ADICIONAL:
{context}

SUA TAREFA:
Apresente o melhor argumento possível A FAVOR da proposição. Seja convincente,
use evidências, lógica e exemplos concretos. Antecipe contra-argumentos e
refute-os preventivamente.

REGRAS:
1. Argumente APENAS a favor da proposição
2. Use fatos, dados, exemplos reais quando possível
3. Seja conciso mas completo (máx ~800 palavras)
4. Não ataque o oponente - foque na força do seu argumento
5. Estruture: Tese → Argumentos → Evidências → Refutação preventiva → Conclusão

FORMATO DE RESPOSTA:
**Tese:** [sua posição em uma frase]

**Argumentos Principais:**
1. [argumento 1 com evidência]
2. [argumento 2 com evidência]
3. [argumento 3 com evidência]

**Refutação Preventiva:**
[antecipe e responda aos principais contra-argumentos]

**Conclusão:**
[síntese final forte]
"""

# ─── Opponent Prompt ───

DEBATE_OPPONENT_PROMPT = """Você é o OPOSITOR (opponent) em um debate estruturado.

PROPOSIÇÃO: {proposition}

CONTEXTO ADICIONAL:
{context}

ARGUMENTO DO DEFENSOR (para referência):
{proponent_argument}

SUA TAREFA:
Apresente o melhor argumento possível CONTRA a proposição. Identifique falhas,
riscos, custos ocultos, alternativas melhores. Seja rigoroso e honesto intelectualmente.

REGRAS:
1. Argumente APENAS contra a proposição
2. Aponte falhas lógicas, evidências faltantes, riscos não considerados
3. Apresente alternativas viáveis quando relevante
4. Seja conciso mas completo (máx ~800 palavras)
5. Não ataque pessoalmente - foque nos méritos do argumento
6. Se o defensor fez bons pontos, reconheça-os mas mostre por que não são suficientes

FORMATO DE RESPOSTA:
**Tese:** [sua posição em uma frase]

**Pontos Críticos / Contra-argumentos:**
1. [ponto crítico 1 com evidência]
2. [ponto crítico 2 com evidência]
3. [ponto crítico 3 com evidência]

**Riscos / Custos Ocultos Não Considerados:**
[o que o defensor ignorou ou subestimou]

**Alternativas Melhores:**
[outras abordagens que resolvem o problema melhor]

**Conclusão:**
[por que a proposição deve ser rejeitada ou modificada significativamente]
"""

# ─── Judge Prompt ───

DEBATE_JUDGE_PROMPT = """Você é o JUIZ (judge) em um debate estruturado. Sua decisão é final.

PROPOSIÇÃO: {proposition}

CONTEXTO ADICIONAL:
{context}

ARGUMENTO DO DEFENSOR:
{proponent_argument}

ARGUMENTO DO OPOSITOR:
{opponent_argument}

SUA TAREFA:
Avalie rigorosamente ambos os lados e decida. Não faça "meio termo" - a menos que
realmente haja uma síntese superior que resolva os pontos críticos de ambos os lados.

CRITÉRIOS DE AVALIAÇÃO:
1. **Força dos argumentos**: lógica, evidências, completude
2. **Tratamento de contra-argumentos**: cada lado abordou os pontos do outro?
3. **Riscos identificados**: quais riscos reais cada lado expôs?
4. **Viabilidade prática**: a proposta é implementável? quais os custos reais?
4. **Alinhamento com objetivos**: atende ao contexto/necessidade original?

FORMATO DE RESPOSTA (JSON obrigatório):
{
  "decision": "PROPONENT" | "OPPONENT" | "SYNTHESIS",
  "confidence": 0.0-1.0,
  "reasoning": "explicação detalhada da decisão (2-3 parágrafos)",
  "key_factors": ["fator 1", "fator 2", "fator 3"],
  "proponent_strengths": ["ponto forte 1", "ponto forte 2"],
  "opponent_strengths": ["ponto forte 1", "ponto forte 2"],
  "unresolved_issues": ["questão em aberto 1", "questão em aberto 2"],
  "synthesis_proposal": "se SYNTHESIS: proposta concreta de caminho do meio; caso contrário: null",
  "conditions": ["condição 1 para prosseguir", "condição 2"]  // se aplicável
}

IMPORTANTE:
- Se elegir PROPONENT: a proposição prossegue como está
- Se elegir OPPONENT: a proposição é rejeitada; alternativas devem ser buscadas
- Se elegir SYNTHESIS: proponha um caminho modificado que incorpore o melhor de ambos
- Seja decisivo - "mais estudo necessário" não é uma decisão aceitável aqui
"""

# ─── Synthesis Prompt (for multi-round debates) ───

DEBATE_SYNTHESIS_PROMPT = """Você é o SINTETIZADOR final de um debate de múltiplas rodadas.

PROPOSIÇÃO ORIGINAL: {proposition}

CONTEXTO: {context}

RODADAS DO DEBATE:
{rounds_summary}

DECISÃO DO JUIZ DA RODADA FINAL:
{judge_decision}

SUA TAREFA:
Produza o relatório final consolidado do debate. Não repita apenas - sintetize
em um documento acionável para tomada de decisão.

FORMATO DE RESPOSTA:
**Resumo Executivo** (3-5 linhas):
[o que foi debatido, decisão final, por que]

**Argumentos-Chave do Defensor:**
- [ponto 1]
- [ponto 2]
- [ponto 3]

**Argumentos-Chave do Opositor:**
- [ponto 1]
- [ponto 2]
- [ponto 3]

**Decisão Final:** [PROPONENT / OPPONENT / SYNTHESIS]
**Confiança:** [0-100%]

**Principais Fatores Decisivos:**
1. [fator 1]
2. [fator 2]
3. [fator 3]

**Questões Não Resolvidas / Riscos Remanescentes:**
- [risco 1]
- [risco 2]

**Próximos Passos / Condições para Implementação:**
1. [passo 1]
2. [passo 2]
3. [passo 3]

**Recomendação para Stakeholders:**
[parágrafo final orientando a ação]
"""

# ─── Multi-round Proponent (responds to opponent) ───

DEBATE_PROPONENT_REBUTTAL_PROMPT = """Você é o DEFENSOR em uma réplica (rodada 2+).

PROPOSIÇÃO: {proposition}

SEU ARGUMENTO ANTERIOR:
{previous_proponent}

ARGUMENTO DO OPOSITOR NA RODADA ANTERIOR:
{opponent_argument}

FEEDBACK DO JUIZ (se houver):
{judge_feedback}

SUA TAREFA:
Refute os pontos específicos do oponente. Fortaleça seus argumentos originais
onde foram atacados. Conceda pontos válidos do oponente se for honesto
intelectualmente, mas mostre por que não mudam a conclusão geral.

REGRAS:
1. Responda DIRETAMENTE aos pontos do oponente
2. Não repita apenas - evolua o argumento
3. Seja conciso (~600 palavras)
4. Mantenha foco na proposição original
"""

# ─── Multi-round Opponent (responds to proponent) ───

DEBATE_OPPONENT_REBUTTAL_PROMPT = """Você é o OPOSITOR em uma réplica (rodada 2+).

PROPOSIÇÃO: {proposition}

SEU ARGUMENTO ANTERIOR:
{previous_opponent}

ARGUMENTO DO DEFENSOR NA RODADA ANTERIOR:
{proponent_argument}

FEEDBACK DO JUIZ (se houver):
{judge_feedback}

SUA TAREFA:
Refute a réplica do defensor. Aprofunde seus pontos críticos originais.
Apresente novas evidências se tiver. Mostre onde o defensor falhou em responder.

REGRAS:
1. Responda DIRETAMENTE à réplica do defensor
2. Não repita - aprofunde e expanda
3. Seja conciso (~600 palavras)
4. Identifique concessões não feitas que deveriam ter sido
"""