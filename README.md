PorP8_authors.py

Descrição

Este projeto automatiza buscas bibliográficas usando um executável externo `pop8query`, agrega os resultados em CSVs e tenta baixar PDFs dos artigos usando várias fontes (Unpaywall, Crossref, Sci-Hub, CORE, Semantic Scholar) e estratégias com Selenium.

Requisitos

- Python 3.9+
- Google Chrome ou Chromium
- chromedriver compatível

Instalação

```bash
python -m pip install -r requirements.txt
```

Uso (modo seguro, sem Selenium/SciHub):

```bash
python PorP8_authors.py --no-selenium --no-scihub --dry-run
```

Argumentos principais

--pop8: caminho para o executável pop8query
--results-dir: diretório onde estão os CSVs resultantes (default: ./results_pop)
--downloads-dir: onde salvar PDFs (default: ./downloads)
--chrome-binary: caminho para binário do chrome
--chromedriver: caminho para chromedriver
--no-selenium: desabilita uso do Selenium
--no-scihub: desabilita tentativas via Sci-Hub
--dry-run: não executa downloads/requisições, apenas imprime o que faria

Arquitetura e módulos

- `porp8/search.py` — contém funções para executar `pop8query`, ler `search_parameters.csv` e agregar CSVs em um mestre.
- `porp8/downloader.py` — contém funções que localizam e baixam PDFs (Unpaywall, Crossref, Sci-Hub, Selenium helpers), e funções auxiliares como `sanitize_filename`.

Execução recomendada (passos)

1. Configure `search_parameters.csv` com suas fontes e queries.
2. Ajuste caminhos se necessário (ex.: `--chrome-binary`, `--chromedriver`).
3. Execute em `--dry-run` primeiro para checar o fluxo:

```bash
python3 PorP8_authors.py --dry-run
```

4. Depois remova `--dry-run` para executar de verdade.

Testes

```bash
source .venv/bin/activate
pytest -q
```

Avisos legais

O script pode tentar obter PDFs via Sci-Hub, que envolve riscos legais dependendo do país. Use com responsabilidade e prefira fontes legais (Unpaywall, repositórios institucionais, solicitações via biblioteca).
