"""
Darwin Project v2 — Web Search Tool

Busca na web sem necessidade de API key.

Motor principal: biblioteca `ddgs` (sucessora oficial do antigo
`duckduckgo_search`), que sabe lidar com as mudanças de HTML/anti-bot do
DuckDuckGo e expõe múltiplos backends (html, lite, bing, etc). Isso evita
o problema do parser manual antigo, que quebrava silenciosamente sempre
que o DuckDuckGo mudava o markup da página (retornava `success=True` com
0 resultados, sem lançar exceção).

Fallback: se o pacote `ddgs` não estiver instalado (ou falhar), cai para
um scraping manual do endpoint HTML "lite" do DuckDuckGo via `requests`,
já corrigido para desembrulhar os links de redirecionamento
(`//duckduckgo.com/l/?uddg=...`) que o parser antigo não tratava.

Para buscas mais avançadas (Google, Bing com key própria), adicione a key
no .env e ative o provider correspondente na seção 'search_provider' do
agents.yaml.

Uso:
    searcher = WebSearcher()
    result = searcher.search("agentes de IA 2026")
    result = searcher.search("python pandas tutorial", max_results=5)
    result = searcher.fetch_page("https://example.com")
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

logger = logging.getLogger("darwin.tools.web_search")

SEARCH_LOG_DIR = Path("logs/searches")
DEFAULT_MAX_RESULTS = 5
REQUEST_TIMEOUT = 15
MAX_RETRIES = 2

# Tenta importar o motor principal. Se não estiver instalado, cai no fallback.
try:
    from ddgs import DDGS  # type: ignore
    _HAS_DDGS = True
except ImportError:
    _HAS_DDGS = False
    logger.warning(
        "[web_search] Pacote 'ddgs' não encontrado. Usando fallback de scraping "
        "manual (menos confiável). Instale com: pip install ddgs"
    )


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    position: int


@dataclass
class SearchResponse:
    success: bool
    query: str
    results: list[SearchResult] = field(default_factory=list)
    error: str | None = None
    source: str = "duckduckgo"
    fetched_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_context(self, max_snippets: int = 5) -> str:
        """Formata os resultados como contexto para o agente."""
        if not self.success:
            return f"[Busca falhou: {self.error}]"
        if not self.results:
            return f"[Nenhum resultado encontrado para: {self.query}]"

        lines = [f"Resultados da busca por: '{self.query}'\n"]
        for r in self.results[:max_snippets]:
            lines.append(f"[{r.position}] {r.title}")
            lines.append(f"    URL: {r.url}")
            lines.append(f"    {r.snippet}")
            lines.append("")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "query": self.query,
            "source": self.source,
            "fetched_at": self.fetched_at,
            "results": [
                {"title": r.title, "url": r.url, "snippet": r.snippet, "position": r.position}
                for r in self.results
            ],
            "error": self.error,
        }


@dataclass
class PageContent:
    success: bool
    url: str
    title: str = ""
    text: str = ""
    error: str | None = None

    def to_context(self, max_chars: int = 3000) -> str:
        if not self.success:
            return f"[Falha ao buscar página: {self.error}]"
        header = f"Conteúdo de: {self.title}\nURL: {self.url}\n\n"
        return header + self.text[:max_chars]


class WebSearcher:
    def __init__(self, log_searches: bool = True):
        self.log_searches = log_searches
        if log_searches:
            SEARCH_LOG_DIR.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ #
    # Busca
    # ------------------------------------------------------------------ #

    def search(self, query: str, max_results: int = DEFAULT_MAX_RESULTS) -> SearchResponse:
        """Busca na web e retorna resultados estruturados.

        Usa `ddgs` quando disponível; caso contrário, faz fallback para
        scraping manual do DuckDuckGo.
        """
        logger.info(f"[web_search] Buscando: '{query}'")

        response: SearchResponse | None = None

        if _HAS_DDGS:
            response = self._search_ddgs(query, max_results)

        # Se o motor principal falhou (não instalado, exceção, ou 0
        # resultados de fato) tenta o fallback manual antes de desistir.
        if response is None or (not response.success):
            fallback = self._search_fallback(query, max_results)
            # Só substitui se o fallback trouxe algo melhor.
            if response is None or (fallback.success and fallback.results):
                response = fallback

        if self.log_searches:
            self._log_search(response)

        return response

    def _search_ddgs(self, query: str, max_results: int) -> SearchResponse:
        """Motor principal: usa o pacote `ddgs`."""
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                with DDGS(timeout=REQUEST_TIMEOUT) as ddgs:
                    raw_results = ddgs.text(query, max_results=max_results)

                results = [
                    SearchResult(
                        title=(item.get("title") or "").strip(),
                        url=(item.get("href") or item.get("url") or "").strip(),
                        snippet=(item.get("body") or "").strip(),
                        position=i + 1,
                    )
                    for i, item in enumerate(raw_results)
                    if item.get("href") or item.get("url")
                ]

                logger.info(f"[web_search][ddgs] {len(results)} resultados para '{query}'")
                return SearchResponse(
                    success=True, query=query, results=results, source="duckduckgo (ddgs)"
                )

            except Exception as e:
                logger.warning(
                    f"[web_search][ddgs] Tentativa {attempt}/{MAX_RETRIES} falhou: {e}"
                )
                if attempt < MAX_RETRIES:
                    time.sleep(1.5 * attempt)
                    continue
                return SearchResponse(
                    success=False, query=query, error=f"ddgs: {e}", source="duckduckgo (ddgs)"
                )

        # Não deveria chegar aqui, mas por segurança:
        return SearchResponse(success=False, query=query, error="ddgs: falha desconhecida")

    def _search_fallback(self, query: str, max_results: int) -> SearchResponse:
        """Fallback: scraping manual do endpoint HTML 'lite' do DuckDuckGo."""
        import requests

        try:
            url = "https://lite.duckduckgo.com/lite/"
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
                "Content-Type": "application/x-www-form-urlencoded",
            }
            # O endpoint "lite" aceita POST com 'q' no form-data. Requisições
            # GET simples no endpoint "html" antigo passaram a ser
            # bloqueadas/ignoradas pelo DuckDuckGo, o que causava o bug de
            # "sucesso" com 0 resultados.
            resp = requests.post(url, data={"q": query}, headers=headers, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()

            results = self._parse_ddg_lite_html(resp.text, max_results)

            if not results:
                # Última tentativa: endpoint /html/ clássico
                results = self._parse_ddg_html_endpoint(query, max_results, headers)

            logger.info(f"[web_search][fallback] {len(results)} resultados para '{query}'")
            return SearchResponse(
                success=True, query=query, results=results, source="duckduckgo (fallback)"
            )

        except Exception as e:
            logger.error(f"[web_search][fallback] Erro: {e}")
            return SearchResponse(
                success=False, query=query, error=str(e), source="duckduckgo (fallback)"
            )

    def _parse_ddg_lite_html(self, html: str, max_results: int) -> list[SearchResult]:
        """Extrai resultados do HTML do endpoint 'lite' do DuckDuckGo."""
        results: list[SearchResult] = []
        # No layout "lite", cada resultado é um <a class="result-link"> seguido
        # de um <td class="result-snippet"> com o snippet.
        link_pattern = re.compile(
            r'<a[^>]+class="result-link"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL
        )
        snippet_pattern = re.compile(
            r'<td[^>]+class="result-snippet"[^>]*>(.*?)</td>', re.DOTALL
        )

        links = link_pattern.findall(html)
        snippets_list = snippet_pattern.findall(html)

        for i, (raw_url, title) in enumerate(links[:max_results]):
            clean_title = re.sub(r"<[^>]+>", "", title).strip()
            clean_url = self._unwrap_ddg_redirect(raw_url.strip())

            snippet = ""
            if i < len(snippets_list):
                snippet = re.sub(r"<[^>]+>", "", snippets_list[i]).strip()

            if clean_url and clean_title:
                results.append(
                    SearchResult(title=clean_title, url=clean_url, snippet=snippet, position=i + 1)
                )

        return results

    def _parse_ddg_html_endpoint(
        self, query: str, max_results: int, headers: dict
    ) -> list[SearchResult]:
        """Última tentativa: endpoint /html/ clássico, via POST."""
        import requests

        try:
            resp = requests.post(
                "https://html.duckduckgo.com/html/",
                data={"q": query},
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            html = resp.text
        except Exception as e:
            logger.error(f"[web_search][fallback] Endpoint /html/ falhou: {e}")
            return []

        results: list[SearchResult] = []
        link_pattern = re.compile(
            r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL
        )
        snippet_pattern = re.compile(
            r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>', re.DOTALL
        )

        links = link_pattern.findall(html)
        snippets_list = snippet_pattern.findall(html)

        for i, (raw_url, title) in enumerate(links[:max_results]):
            clean_title = re.sub(r"<[^>]+>", "", title).strip()
            clean_url = self._unwrap_ddg_redirect(raw_url.strip())

            snippet = ""
            if i < len(snippets_list):
                snippet = re.sub(r"<[^>]+>", "", snippets_list[i]).strip()

            if clean_url and clean_title:
                results.append(
                    SearchResult(title=clean_title, url=clean_url, snippet=snippet, position=i + 1)
                )

        return results

    @staticmethod
    def _unwrap_ddg_redirect(url: str) -> str:
        """Desembrulha links de redirecionamento do DuckDuckGo.

        O DuckDuckGo costuma retornar hrefs no formato
        '//duckduckgo.com/l/?uddg=<url-encoded>&rut=...' em vez da URL real.
        O parser antigo não tratava isso, então os links "funcionavam" mas
        apontavam para o redirecionador, não para o destino real.
        """
        if url.startswith("//"):
            url = "https:" + url
        parsed = urlparse(url)
        if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
            qs = parse_qs(parsed.query)
            real_url = qs.get("uddg", [None])[0]
            if real_url:
                return unquote(real_url)
        return url

    # ------------------------------------------------------------------ #
    # Fetch de página
    # ------------------------------------------------------------------ #

    def fetch_page(self, url: str, max_chars: int = 5000) -> PageContent:
        """Busca e extrai o texto de uma página web."""
        # Usa o extrator do ddgs quando disponível: ele já lida com
        # conversão para markdown/texto limpo de forma mais robusta.
        if _HAS_DDGS:
            try:
                with DDGS(timeout=REQUEST_TIMEOUT) as ddgs:
                    extracted = ddgs.extract(url, fmt="text_plain")
                text = (extracted.get("content") or "").strip()
                if text:
                    title = text.splitlines()[0][:200] if text else url
                    logger.info(f"[web_search] Página buscada via ddgs: {len(text)} chars")
                    return PageContent(success=True, url=url, title=title, text=text[:max_chars])
            except Exception as e:
                logger.warning(f"[web_search] ddgs.extract falhou para '{url}': {e}, usando fallback")

        return self._fetch_page_fallback(url, max_chars)

    def _fetch_page_fallback(self, url: str, max_chars: int) -> PageContent:
        import requests

        logger.info(f"[web_search] Buscando página (fallback): {url}")
        try:
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                )
            }
            resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()

            html = resp.text
            title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
            title = re.sub(r"<[^>]+>", "", title_match.group(1)).strip() if title_match else url

            text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.DOTALL | re.IGNORECASE)
            text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
            text = re.sub(r"<[^>]+>", " ", text)
            text = re.sub(r"\s+", " ", text).strip()

            logger.info(f"[web_search] Página buscada: {len(text)} chars")
            return PageContent(success=True, url=url, title=title, text=text[:max_chars])

        except Exception as e:
            logger.error(f"[web_search] Erro ao buscar página '{url}': {e}")
            return PageContent(success=False, url=url, error=str(e))

    # ------------------------------------------------------------------ #
    # Log
    # ------------------------------------------------------------------ #

    def _log_search(self, response: SearchResponse) -> None:
        log_path = SEARCH_LOG_DIR / "searches.jsonl"
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(response.to_dict(), ensure_ascii=False) + "\n")


# Instância global
_searcher: WebSearcher | None = None


def get_web_searcher() -> WebSearcher:
    global _searcher
    if _searcher is None:
        _searcher = WebSearcher()
    return _searcher
