PorP8_authors.py

Descrição

Este projeto automatiza buscas bibliográficas usando um executável externo `pop8query`, agrega os resultados em CSVs e tenta baixar PDFs dos artigos usando várias fontes (Unpaywall, Crossref, Sci-Hub, CORE, Semantic Scholar) e estratégias com Selenium.

Requisitos

- Python 3.9+
- Google Chrome ou Chromium
```markdown
# PorP8 — busca, agregação e download de PDFs (porp8)

Descrição

Este repositório fornece um orchestrator (`PorP8_authors.py`) que:
- executa buscas usando o binário externo `pop8query` (configurado via `--pop8`);
- agrega os CSVs resultantes em `results_pop/resultados_unificados.csv`;
- tenta localizar e baixar PDFs usando várias estratégias: Unpaywall, Crossref, Sci‑Hub e abordagens com Selenium (Chrome/Chromedriver).

Principais requisitos

- Python 3.10+ (funciona com 3.12 também)
- Google Chrome/Chromium compatível com o Chromedriver instalado
- O executável `pop8query` (fornecido no repositório como `./pop8query` em alguns setups)

Instalação

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Variáveis de ambiente úteis

- `UNPAYWALL_EMAIL` — email usado nas chamadas da API Unpaywall (ex: `export UNPAYWALL_EMAIL=you@domain.org`).

Uso (exemplos)

- Dry-run (seguro, não realiza downloads nem chamadas que salvam arquivos):

```bash
python PorP8_authors.py --no-selenium --no-scihub --dry-run
```

- Rodar apenas as buscas (gera CSVs em `results_pop/`):

```bash
python PorP8_authors.py --no-selenium --no-scihub
```

- Rodar pipeline completo (busca → agregação → downloads):

```bash
python PorP8_authors.py --pop8 ./pop8query
```

Observações de execução

- Logs principais: `porp8.log` (mensagens de info/debug).  
- Resultado agregado: `results_pop/resultados_unificados.csv`.  
- Log de resultados por item: `log_resultados.csv` (Status por título/DOI).  
- PDFs baixados: diretório `downloads/`.

Testes

```bash
. .venv/bin/activate
pytest -q
```

Atenção legal e ética

O script pode tentar localizar artigos por rotas não oficiais (p.ex. Sci‑Hub). A responsabilidade pelo uso é do operador. Prefira sempre fontes legais (Unpaywall, repositórios institucionais) e verifique as políticas locais.

Contribuição

- Branch de desenvolvimento principal usada aqui: `refactor/porp8`.  
- Antes de enviar PR/merge, execute os testes e verifique `porp8.log` para problemas com Selenium/Chromedriver.

```
