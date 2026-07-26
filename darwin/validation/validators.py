"""
Darwin Project v2 — Artifact Validators

Três validadores especializados:
  - CodeValidator:  verifica sintaxe, completude e segurança do código
  - TextValidator:  verifica coerência, completude e aderência à tarefa
  - DataValidator:  verifica estrutura, tipos e consistência de dados JSON/CSV
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger("darwin.validator")

MAX_RETRIES = 2


@dataclass
class ValidationResult:
    passed: bool
    score: float
    issues: list[str] = field(default_factory=list)
    feedback: str = ""

    def display(self, artifact_type: str) -> str:
        icon = "✓" if self.passed else "✗"
        status = "aprovado" if self.passed else "rejeitado"
        lines = [f"  [{icon}] Validador de {artifact_type}: {status} (score={self.score:.2f})"]
        for issue in self.issues:
            lines.append(f"      ↳ {issue}")
        return "\n".join(lines)


CODE_VALIDATOR_PROMPT = """Você é um revisor de código sênior. Avalie o código abaixo.

Tarefa original: {task}
Código produzido:
{artifact}

Avalie em JSON:
{{"passed": true|false, "score": 0.0-1.0, "issues": ["problemas"], "feedback": "instrução de correção"}}

Critérios: resolve a tarefa? sintaxe correta? completo? sem problemas de segurança óbvios?
Score >= 0.7 = aprovado. Responda APENAS em JSON."""

TEXT_VALIDATOR_PROMPT = """Você é um editor especializado. Avalie o texto abaixo.

Tarefa original: {task}

Contexto-fonte disponível (dados reais das subtarefas anteriores, quando existirem):
{source_context}

Texto produzido:
{artifact}

Avalie em JSON:
{{"passed": true|false, "score": 0.0-1.0, "issues": ["problemas"], "feedback": "instrução de correção"}}

Critérios: responde à tarefa? coerente? sem contradições?

MUITO IMPORTANTE sobre "completude": NÃO reprove apenas porque o texto tem
menos itens/detalhes do que a tarefa pedia, SE o contexto-fonte acima
simplesmente não tiver dados suficientes para todos eles — isso é a
realidade dos dados disponíveis, não uma falha do texto. Um resultado
parcial e honesto é sempre melhor que um "completo" com conteúdo inventado.

Em vez disso, REPROVE (passed=false) quando o texto contiver nomes,
números, URLs ou rótulos genéricos por enumeração (ex.: "Modelo A/B/C",
"Produto X1/Y2/Z3") que NÃO aparecem no contexto-fonte — isso é fabricação
para preencher espaço, e é sempre pior do que informar menos itens reais.
Score >= 0.6 = aprovado. Responda APENAS em JSON."""

DATA_VALIDATOR_PROMPT = """Você é um engenheiro de dados. Avalie os dados abaixo.

Tarefa original: {task}

Contexto-fonte disponível (dados reais das subtarefas anteriores, quando existirem):
{source_context}

Dados produzidos:
{artifact}

Avalie em JSON:
{{"passed": true|false, "score": 0.0-1.0, "issues": ["problemas"], "feedback": "instrução de correção"}}

Critérios: formato válido? campos presentes? sem nulos inesperados? responde à tarefa?

NÃO reprove só por faltar registros/campos que o contexto-fonte acima
simplesmente não continha — isso não é falha do dado, é a realidade do que
foi coletado. REPROVE, porém, se aparecerem nomes/rótulos genéricos por
enumeração (ex.: "Modelo A/B/C", "Loja X1/Y2/Z3") que não estão no
contexto-fonte: isso é fabricação para preencher a estrutura esperada.
Score >= 0.65 = aprovado. Responda APENAS em JSON."""

# Validador dedicado a subtarefas que dependem de busca real na web
# (needs_web_search=True). Antes dessas subtarefas caíam no TextValidator
# genérico, que julga "completude/coerência/sem contradições" como se o
# conteúdo fosse um texto de conhecimento livre — isso descartava boas
# pesquisas só porque a web real não tinha TODOS os detalhes que a tarefa
# original pedia (ex: preço de um item específico, uma data exata), o que
# não é uma falha da pesquisa, é a realidade dos dados disponíveis.
#
# Critério aqui é RELEVÂNCIA/UTILIDADE em relação ao contexto original, não
# completude absoluta. Resultado parcial e honesto > resultado "completo"
# fabricado. O prompt recebe também o contexto-fonte (resultados de busca
# reais / dados de dependências) para o validador poder checar se o texto
# está de fato ancorado no que foi encontrado, em vez de julgar no vácuo.
SEARCH_VALIDATOR_PROMPT = """Você é um avaliador de pesquisas na web. Seu único objetivo é decidir se o \
resultado abaixo é ÚTIL para o contexto/tarefa original — não se ele é perfeito ou completo.

Tarefa original (contexto que a pesquisa deve servir): {task}

Contexto-fonte disponível (resultados de busca reais e/ou dados de subtarefas anteriores, \
quando existirem):
{source_context}

Resultado produzido pelo agente:
{artifact}

Avalie em JSON:
{{"passed": true|false, "score": 0.0-1.0, "issues": ["problemas"], "feedback": "instrução de correção"}}

REGRAS DE AVALIAÇÃO (siga à risca):
1. APROVE (passed=true) sempre que o resultado contiver informação real, relevante ao tema da \
tarefa, mesmo que seja parcial, incompleta, ou não cubra todos os ângulos possíveis. A web nem \
sempre tem tudo — isso NÃO é motivo de reprovação.
2. NÃO reprove por: falta de detalhe secundário, ausência de um dado específico que pode \
simplesmente não existir publicamente, tom, brevidade, ou não responder 100% de uma pergunta \
composta quando ao menos parte dela foi respondida com dados reais.
3. REPROVE (passed=false) apenas quando pelo menos um destes ocorrer de fato:
   a) o resultado está vazio ou é apenas uma recusa/desculpa, sem nenhuma informação real aproveitável;
   b) o conteúdo é claramente irrelevante ao tema pedido (fugiu do assunto);
   c) há sinais de invenção/alucinação — números, citações, nomes ou URLs que não aparecem no \
contexto-fonte acima e não podem ter vindo de uma busca real;
   d) o texto contradiz diretamente o contexto-fonte disponível.
4. Na dúvida entre aprovar um resultado modesto-porém-real e reprovar por "não estar completo o \
suficiente", APROVE. O custo de descartar uma pesquisa boa é maior que o de aceitar uma resposta \
parcial e honesta.
Score >= 0.5 = aprovado. Responda APENAS em JSON."""


class BaseValidator:
    artifact_type: str = "base"
    prompt_template: str = ""
    pass_threshold: float = 0.6
    # Nome de um agente para forçar nesta validação (ex: um modelo de janela
    # de contexto maior, quando o validador precisa avaliar contra um
    # contexto-fonte grande). None = usa o roteamento normal por capability.
    force_agent: str | None = None
    # Tokens de saída pedidos ao agente forçado. Modelos de RACIOCÍNIO (ex:
    # Nemotron Ultra, arquitetura híbrida com "pensamento" antes da resposta
    # final) gastam parte do orçamento de tokens raciocinando antes de
    # escrever o JSON — com um limite baixo (512, adequado para modelos
    # diretos como mistral-small) o JSON nunca chega a ser gerado, a
    # resposta sai cortada no meio, o parser falha, e o validador acaba
    # "aprovando por omissão" (ver validate()). Damos bem mais espaço aqui.
    force_agent_max_tokens: int = 1536
    # Quantos caracteres do artefato entram no prompt do validador.
    artifact_char_limit: int = 3000
    # Quantos caracteres do contexto-fonte (source_context) entram no
    # prompt. 0 = este validador não usa/recebe contexto-fonte.
    source_context_char_limit: int = 0

    def __init__(self, caller):
        self.caller = caller

    def validate(self, artifact: str, task: str, source_context: str = "") -> ValidationResult:
        logger.info(f"[validator:{self.artifact_type}] Validando ({len(artifact)} chars)...")
        prompt = self._format_prompt(artifact, task, source_context)

        # 1ª tentativa: agente forçado (se houver) com orçamento de tokens
        # maior, para dar espaço a modelos de raciocínio.
        raw, used_force_agent = self._try_call(prompt, use_force_agent=True)
        result = self._parse_result(raw) if raw is not None else None

        # Se a 1ª tentativa não deu nem resposta nem JSON parseável, e ela
        # de fato usou o agente forçado, tenta de novo SEM ele (roteamento
        # normal 'qa', tipicamente um modelo direto/não-raciocínio, mais
        # confiável para devolver JSON limpo). Isso evita que uma resposta
        # cortada/ilegível seja silenciosamente tratada como aprovada.
        if (raw is None or self._is_unparsed(result)) and used_force_agent:
            logger.warning(
                f"[validator:{self.artifact_type}] Resposta do agente forçado "
                f"'{self.force_agent}' não pôde ser interpretada como JSON, "
                "tentando novamente sem ele..."
            )
            raw, _ = self._try_call(prompt, use_force_agent=False)
            if raw is not None:
                result = self._parse_result(raw)

        if result is not None:
            return result

        # Só chega aqui se AMBAS as tentativas falharam ao nível de chamada
        # (não de parsing) — ex: nenhum agente disponível. Mantém o
        # comportamento fail-open original (não travar o pipeline).
        return ValidationResult(passed=True, score=0.5, issues=["Validador indisponível (erro de chamada)"])

    @staticmethod
    def _is_unparsed(result: ValidationResult | None) -> bool:
        if result is None:
            return True
        return any(
            issue.startswith("Não foi possível parsear resposta") or issue.startswith("Parse error")
            for issue in result.issues
        )

    def _format_prompt(self, artifact: str, task: str, source_context: str) -> str:
        fields = {"task": task, "artifact": artifact[:self.artifact_char_limit]}
        if "{source_context}" in self.prompt_template:
            ctx = source_context[:self.source_context_char_limit] if source_context else \
                "(nenhum contexto-fonte adicional disponível para esta subtarefa)"
            fields["source_context"] = ctx
        prompt = self.prompt_template.format(**fields)
        # Reforço explícito contra preâmbulo de raciocínio — modelos de
        # "thinking" às vezes ignoram "Responda APENAS em JSON" no meio do
        # prompt e escrevem o raciocínio antes mesmo assim.
        return (
            prompt
            + "\n\nMuito importante: sua resposta deve conter SOMENTE o objeto JSON pedido, "
            "começando em '{' e terminando em '}', sem nenhum texto de raciocínio, explicação "
            "ou marcação antes ou depois."
        )

    def _try_call(self, prompt: str, use_force_agent: bool) -> tuple[str | None, bool]:
        """Faz a chamada ao validador. Retorna (conteúdo_ou_None, usou_agente_forçado)."""
        if use_force_agent and self.force_agent:
            try:
                result = self.caller.call(
                    capability="qa",
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=self.force_agent_max_tokens,
                    task_label=f"validator_{self.artifact_type}",
                    force_agent=self.force_agent,
                )
                return result["content"], True
            except Exception as e:
                logger.warning(
                    f"[validator:{self.artifact_type}] Agente forçado '{self.force_agent}' "
                    f"falhou ({e}), usando roteamento normal de 'qa'."
                )
                # cai para o roteamento normal abaixo nesta mesma chamada

        try:
            result = self.caller.call(
                capability="qa",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=512,
                task_label=f"validator_{self.artifact_type}",
            )
            return result["content"], False
        except Exception as e:
            logger.error(f"[validator:{self.artifact_type}] Erro: {e}")
            return None, False

    def _parse_result(self, raw: str) -> ValidationResult:
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if not match:
            return ValidationResult(passed=True, score=0.5, issues=["Não foi possível parsear resposta"])
        try:
            data = json.loads(match.group())
            score = float(data.get("score", 0.5))
            return ValidationResult(
                passed=data.get("passed", score >= self.pass_threshold),
                score=score,
                issues=data.get("issues", []),
                feedback=data.get("feedback", ""),
            )
        except Exception as e:
            return ValidationResult(passed=True, score=0.5, issues=[f"Parse error: {e}"])


class CodeValidator(BaseValidator):
    artifact_type = "code"
    prompt_template = CODE_VALIDATOR_PROMPT
    pass_threshold = 0.7


class TextValidator(BaseValidator):
    artifact_type = "text"
    prompt_template = TEXT_VALIDATOR_PROMPT
    pass_threshold = 0.6
    # Antes era 0 (herdado de BaseValidator) — mesmo com source_context
    # sendo passado pela orquestração, o texto nunca chegava ao prompt,
    # então este validador julgava "completude" no vácuo, sem nenhum dado
    # real para checar fabricação.
    source_context_char_limit = 3000


class DataValidator(BaseValidator):
    artifact_type = "data"
    prompt_template = DATA_VALIDATOR_PROMPT
    pass_threshold = 0.65
    source_context_char_limit = 3000


class SearchValidator(BaseValidator):
    """Valida subtarefas que dependeram de busca real na web
    (subtask.needs_web_search=True), com critério de relevância/utilidade
    em vez de completude — ver comentário acima de SEARCH_VALIDATOR_PROMPT.

    Recebe o contexto-fonte (resultados de busca reais + dependências) e
    usa um agente de janela de contexto maior quando disponível no
    agents.yaml, para conseguir avaliar o artefato contra o contexto-fonte
    inteiro em vez de um recorte pequeno.
    """
    artifact_type = "search"
    prompt_template = SEARCH_VALIDATOR_PROMPT
    pass_threshold = 0.5
    artifact_char_limit = 4000
    source_context_char_limit = 6000
    # Ativado em agents.yaml especificamente para lidar com o contexto-fonte
    # grande desta validação (pesquisa web + dependências). Se o agente não
    # existir ou falhar, BaseValidator._try_call cai de volta para o
    # roteamento normal por capability 'qa'. É um modelo de raciocínio, por
    # isso o orçamento de tokens é maior que o padrão (ver
    # force_agent_max_tokens em BaseValidator).
    force_agent = "openrouter-nemotron-ultra"
    force_agent_max_tokens = 2048


class ValidatorRegistry:
    def __init__(self, caller):
        self._validators = {
            "code": CodeValidator(caller),
            "text": TextValidator(caller),
            "data": DataValidator(caller),
            "search": SearchValidator(caller),
        }

    def get(self, artifact_type: str) -> BaseValidator:
        return self._validators.get(artifact_type, self._validators["text"])

    def validate(
        self,
        artifact: str,
        task: str,
        artifact_type: str,
        needs_web_search: bool = False,
        source_context: str = "",
    ) -> ValidationResult:
        """Escolhe o validador certo.

        `needs_web_search=True` tem prioridade sobre `artifact_type`: uma
        subtarefa de pesquisa marcada como artifact_type='text' (comum, já
        que o planejador classifica por tipo de artefato, não por origem)
        deve mesmo assim passar pelo SearchValidator, não pelo
        TextValidator genérico — é isso que evita descartar boas pesquisas
        por critérios de completude irrelevantes para conteúdo vindo da web.
        """
        effective_type = "search" if needs_web_search else artifact_type
        validator = self.get(effective_type)
        result = validator.validate(artifact, task, source_context=source_context)
        logger.info(
            f"[validator:{effective_type}] score={result.score:.2f} passed={result.passed}"
        )
        return result
