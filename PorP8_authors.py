import os
import subprocess
import csv
import pandas as pd  # Para a agregação final
from pathlib import Path
import time
import random
import argparse
import logging
import shutil
import sys
from porp8 import search as porp8_search
from porp8 import downloader as porp8_downloader

# Caminho do script
script_path = Path(__file__).resolve()

# Pasta do script
script_dir = script_path.parent

# Defaults
DEFAULT_POP8 = script_dir / "./pop8query"
DEFAULT_RESULTS_DIR = script_dir / "results_pop"
DEFAULT_DOWNLOADS = script_dir / "downloads"
DEFAULT_MASTER = DEFAULT_RESULTS_DIR / "resultados_unificados.csv"

# Intervalo de espera entre requisições (em segundos)
result_limit = 1000


def setup_logging(log_file: Path):
    fmt = "%(asctime)s %(levelname)s: %(message)s"
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file, encoding='utf-8')
    ])


def parse_args():
    p = argparse.ArgumentParser(description="PorP8 authors — busca e download automatizado de artigos")
    p.add_argument("--pop8", default=str(DEFAULT_POP8), help="Caminho para o executável pop8query")
    p.add_argument("--results-dir", default=str(DEFAULT_RESULTS_DIR), help="Diretório com CSVs de resultados (results_pop)")
    p.add_argument("--downloads-dir", default=str(DEFAULT_DOWNLOADS), help="Diretório para salvar PDFs")
    p.add_argument("--master-output", default=str(DEFAULT_MASTER), help="Arquivo mestre de agregação CSV")
    p.add_argument("--chrome-binary", default=str(script_dir / "chrome" / "chrome"), help="Caminho para o binário do Chrome")
    p.add_argument("--chromedriver", default=str(script_dir / "chrome-linux64" / "chromedriver"), help="Caminho para chromedriver")
    p.add_argument("--no-selenium", action='store_true', help="Desabilitar etapas que usam Selenium")
    p.add_argument("--no-scihub", action='store_true', help="Desabilitar tentativas via Sci-Hub")
    p.add_argument("--no-search", action='store_true', help="Pula a etapa que executa pop8query (usa apenas agregação/download) ")
    p.add_argument("--dry-run", action='store_true', help="Mostra as ações sem efetuar execuções de rede/IO")
    p.add_argument("--insecure", action='store_true', help="Desabilita verificação SSL (apenas debug)")
    return p.parse_args()

def execute_search(datasource, search_type, query, period, output_file, pop8query_path, dry_run=False):
    """
    Executa uma busca usando o pop8query.

    :param datasource: Fonte de dados (ex: --gscholar, --pubmed)
    :param search_type: Tipo de busca (ex: --title, --author, --all)
    :param query: Termo de busca (string)
    :param period: Período (ex: 2015-2024)
    :param output_file: Nome do arquivo de saída
    """
    wait_time = random.uniform(60.0, 300.0)
    logging.info(f"Próximo intervalo de espera: {wait_time:.2f}s")
    try:
        #query = search["query"]
        #print(query)
        command = [
            str(pop8query_path),
            datasource,
            search_type, query,
            "--years", period,
            "--max", str(result_limit),
            "--wait", str(wait_time),
            output_file,
        ]
        #print("Commands:::", command)
        #print(query)
        if dry_run:
            logging.info("[dry-run] comando: %s", " ".join(command))
            return

        # Executa o comando
        result = subprocess.run(command, check=True, text=True, capture_output=True)
        logging.info(f"Busca concluída. Resultados salvos em {output_file}")
        logging.debug(result.stdout)

    except subprocess.CalledProcessError as e:
        logging.error(f"Erro na busca: {e.stderr}")


def aggregate_results(searches, master_output_file: Path):
    """
    Junta todos os CSVs individuais em um único arquivo mestre.
    """
    dfs = []
    for search in searches:
        file_path = search["output_file"]
        if os.path.exists(file_path):
            try:
                df = pd.read_csv(file_path)
                # Adiciona o termo de busca como metadado
                df["SearchTerm"] = search["query"]
                df["SearchType"] = search["search_type"]
                df["DataSource"] = search["datasource"]
                dfs.append(df)
            except Exception as e:
                logging.warning(f"Não foi possível ler {file_path}: {e}")

    if dfs:
        master_df = pd.concat(dfs, ignore_index=True)
        master_df.to_csv(master_output_file, index=False)
        logging.info(f"Resultados agregados em: {master_output_file}")
    else:
        logging.warning("Nenhum arquivo de resultado encontrado para agregação.")


def read_search_parameters(csv_file_path):
    return porp8_search.read_search_parameters(csv_file_path)


def run_searches(searches, pop8path, dry_run=False, no_search=False):
    return porp8_search.run_searches(searches, pop8path, dry_run=dry_run, no_search=no_search)

#############################    baixar os resultados
# 

import os
import re
import csv
import time
import requests
import urllib3
from bs4 import BeautifulSoup
from urllib.parse import urlparse

from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
import tempfile
import urllib.parse

from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Suprimir warnings de certificados SSL (opcional)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Diretórios padrão já definidos anteriormente
results_folder = Path(DEFAULT_RESULTS_DIR)
output_folder = Path(DEFAULT_DOWNLOADS)
log_file = script_dir / "porp8.log"

# E-mail para Unpaywall (padrão configurado para o usuário e pode ser sobrescrito por env)
contact_email = os.environ.get("UNPAYWALL_EMAIL", "genivaldobio@gmail.com")


def ensure_contact_email():
    """Garante que contact_email esteja definido; se em modo interativo pergunta ao usuário."""
    global contact_email
    if contact_email:
        return contact_email
    # se está num terminal interativo, pede ao usuário
    try:
        if sys.stdin.isatty():
            val = input("Informe email para Unpaywall (ou Enter para pular): ").strip()
            if val:
                contact_email = val
                return contact_email
    except Exception:
        pass
    return contact_email

# Domínios Sci-Hub (lista existente)
scihub_domains = [
    "https://sci-hub.se",
    "https://sci-hub.lu",
    "https://sci-hub.vg",
    "https://sci-hub.al",
    "https://sci-hub.ru",
    "https://sci-hub.st",
    "https://sci-hub.tf",
    "https://sci-hub.wf",
    "https://sci-hub.red",
    "https://sci-hub.box",
    "https://sci-hub.hkvisa.net",
    "https://www.wellesu.com"
]


# 2. Funções utilitárias


def sanitize_filename(name, max_length=100):
    name = re.sub(r'[\\/*?:"<>|]', '', name)
    return name[:max_length].strip() + ".pdf"


def download_pdf(url, filename, verify_ssl=True, dry_run=False):
    try:
        if dry_run:
            logging.info(f"[dry-run] baixar {url} → {filename}")
            return False

        r = requests.get(url, stream=True, timeout=30, verify=verify_ssl)
        if r.headers.get("Content-Type", "").startswith("application/pdf"):
            with open(filename, 'wb') as f:
                f.write(r.content)
            return True
        else:
            logging.debug(f"Conteúdo não é PDF: {url} tipo={r.headers.get('Content-Type')}")
    except Exception as e:
        logging.warning("Falha ao baixar PDF direto: %s", e)
    return False


# 3. Sci-Hub (via requests)


def try_scihub(doi_or_url, verify_ssl=True):
    for domain in scihub_domains:
        try:
            res = requests.get(f"{domain}/{doi_or_url}", verify=verify_ssl, timeout=30)
            soup = BeautifulSoup(res.content, 'html.parser')
            iframe = soup.find("iframe")
            if iframe and 'src' in iframe.attrs:
                src = iframe['src']
                if src.startswith("//"):
                    src = "https:" + src
                elif src.startswith("/"):
                    src = domain + src
                return src, "scihub"
        except Exception:
            continue
    return None, None


# 4. Unpaywall


def try_unpaywall(doi):
    try:
        url = f"https://api.unpaywall.org/v2/{doi}?email={contact_email}"
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            data = r.json()
            pdf_url = data.get("best_oa_location", {}).get("url_for_pdf")
            if pdf_url:
                return pdf_url, "unpaywall"
    except Exception:
        pass
    return None, None


# 5. Crossref


def try_crossref(doi):
    try:
        r = requests.get(f"https://api.crossref.org/works/{doi}", timeout=10)
        if r.status_code == 200:
            data = r.json()
            links = data['message'].get('link', [])
            for link in links:
                if link.get("content-type") == "application/pdf":
                    return link["URL"], "crossref"
    except Exception:
        pass
    return None, None


# Selenium: implementação consolidada


def iniciar_driver(chrome_binary, chromedriver_path, mode='fast', use_proxy=False, user_agent=None):
    chrome_options = Options()
    chrome_options.binary_location = str(chrome_binary)

    if user_agent:
        chrome_options.add_argument(f"--user-agent={user_agent}")

    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")

    # Diretório de usuário temporário (evita conflito de sessão)
    user_data_dir = tempfile.mkdtemp()
    chrome_options.add_argument(f"--user-data-dir={user_data_dir}")

    service = Service(str(chromedriver_path))
    return webdriver.Chrome(service=service, options=chrome_options)


def handle_cookies(driver):
    cookie_texts = [
        'accept', 'i am happy with this', 'i accept', 'accept all', 'accept all cookies', 'agree', 'got it', 'ok', 'continue',
        'aceitar', 'aceitar todos', 'concordo', 'entendi',
        'aceptar', 'aceptar todo', 'estoy de acuerdo'
    ]
    try:
        for text in cookie_texts:
            elements = driver.find_elements(By.XPATH,
                f"//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÜÇÑ', 'abcdefghijklmnopqrstuvwxyzáéíóúüçñ'), '{text}')]")
            for el in elements:
                try:
                    el.click()
                    logging.info(f"Cookie banner fechado com texto: '{text}'")
                    time.sleep(1)
                    raise StopIteration
                except Exception:
                    continue
    except StopIteration:
        pass


def try_selenium_scihub(doi, chrome_binary, chromedriver_path):
    try:
        driver = iniciar_driver(chrome_binary, chromedriver_path)
        src = None

        for domain in scihub_domains:
            try:
                driver.get(f"{domain}/{doi}")
                time.sleep(6)
                handle_cookies(driver)

                candidates = driver.find_elements(By.TAG_NAME, "a") + driver.find_elements(By.TAG_NAME, "iframe") + driver.find_elements(By.TAG_NAME, "embed")
                for el in candidates:
                    href = el.get_attribute("href") or el.get_attribute("src") or ""
                    text = (el.text or "").lower()
                    title = (el.get_attribute("title") or "").lower()
                    if any(sub in href for sub in [".pdf", "/pdf/", "/doi/pdf"]) or "download pdf" in text or "download pdf" in title:
                        if href.startswith("/"):
                            href = domain + href
                        src = href
                        break

                if src:
                    break
            except Exception:
                continue

        driver.quit()
        if src:
            return src, "selenium-scihub"
    except Exception as e:
        logging.warning("Selenium falhou: %s", e)
    return None, None


def try_direct_url_selenium(article_url, chrome_binary, chromedriver_path):
    try:
        if not article_url:
            return None, None

        # basic validation: need a http(s) URL for driver.get
        if not str(article_url).lower().startswith(('http://', 'https://')):
            logging.debug(f"URL inválida para Selenium direto: {article_url}")
            return None, None

        driver = iniciar_driver(chrome_binary, chromedriver_path)
        driver.get(article_url)
        time.sleep(5)

        handle_cookies(driver)

        candidates = (
            driver.find_elements(By.TAG_NAME, "a") +
            driver.find_elements(By.TAG_NAME, "iframe") +
            driver.find_elements(By.TAG_NAME, "embed")
        )

        for el in candidates:
            href = el.get_attribute("href") or el.get_attribute("src") or ""
            text = (el.text or "").lower()
            title = (el.get_attribute("title") or "").lower()
            if any(sub in href for sub in [".pdf", "/pdf/", "/doi/pdf"]) or "download pdf" in text or "download pdf" in title:
                if href.startswith("/"):
                    base = f"{urlparse(article_url).scheme}://{urlparse(article_url).netloc}"
                    href = base + href
                driver.quit()
                return href, "selenium-direct"

        driver.quit()
    except Exception as e:
        logging.warning("Selenium direto falhou: %s", e)
    return None, None


def get_doi_from_title(title):
    url = "https://api.crossref.org/works"
    params = {"query.title": title, "rows": 1}
    try:
        resp = requests.get(url, params=params, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            items = data.get("message", {}).get("items", [])
            if items:
                return items[0].get("DOI")
    except Exception:
        logging.debug("Falha ao consultar Crossref para título: %s", title)
    return None


falhas = []  # lista global para armazenar os que falharam


def processar_csv(csv_path, chrome_binary, chromedriver_path, verify_ssl=True, dry_run=False, allow_scihub=True, allow_selenium=True):
    with open(csv_path, newline='', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        for i, row in enumerate(reader):
            title = row.get("Title") or f"paper_{i+1}"
            title = title.strip() or f"paper_{i+1}"
            doi = row.get("DOI")
            if not doi:
                doi_resolved = get_doi_from_title(title)
                if doi_resolved:
                    doi = doi_resolved
                    logging.info(f"DOI resolvido: {doi}")
                else:
                    logging.info("Não consegui resolver DOI pelo título.")

            logging.info(f"Processando: {title}")
            filename = os.path.join(output_folder, sanitize_filename(title))

            if os.path.exists(filename):
                logging.info(f"Já existe: {filename}")
                log_result(title, doi, "ignorado", "Arquivo já existe", filename)
                continue

            methods = []
            if allow_scihub:
                methods.append(lambda x: try_scihub(x, verify_ssl=verify_ssl))
            methods.extend([try_unpaywall, try_crossref])
            if allow_selenium:
                methods.extend([lambda x: try_selenium_scihub(x, chrome_binary, chromedriver_path), lambda x, row=row: try_direct_url_selenium(row.get('ArticleURL') or row.get('FullTextURL') or x, chrome_binary, chromedriver_path)])
            methods.extend([lambda x: (None, None), ])

            for method in methods:
                try:
                    pdf_url, metodo = method(doi)
                except Exception:
                    pdf_url, metodo = (None, None)
                if pdf_url:
                    success = download_pdf(pdf_url, filename, verify_ssl=verify_ssl, dry_run=dry_run)
                    if success:
                        logging.info(f"Sucesso via {metodo}")
                        log_result(title, doi, metodo, "Sucesso", filename)
                        break
            else:
                logging.warning("Todas as abordagens falharam para: %s", title)
                falhas.append((title, doi, filename))  # guarda para segunda rodada
                log_result(title, doi, "-", "Falha", "")


def log_result(title, doi, metodo, status, filename):
    csv_log = script_dir / "log_resultados.csv"
    write_header = not csv_log.exists()
    with open(csv_log, 'a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(["Title", "DOI", "Método", "Status", "Arquivo"])
        writer.writerow([title, doi, metodo, status, filename])


def initial_checks_and_create_dirs(pop8path, results_dir, downloads_dir, chrome_binary, chromedriver, no_selenium=False):
    # Verifica executáveis
    missing = []
    if not Path(pop8path).exists():
        missing.append(f"pop8query not found at {pop8path}")
    if not no_selenium:
        if not Path(chrome_binary).exists():
            missing.append(f"Chrome binary not found at {chrome_binary}")
        if not Path(chromedriver).exists():
            missing.append(f"Chromedriver not found at {chromedriver}")

    # Cria diretórios se inexistirem
    Path(results_dir).mkdir(parents=True, exist_ok=True)
    Path(downloads_dir).mkdir(parents=True, exist_ok=True)

    return missing


def run_processing_loop(results_dir, chrome_binary, chromedriver, verify_ssl=True, dry_run=False, allow_scihub=True, allow_selenium=True):
    # Processa CSVs em results_dir
    for csv_file in os.listdir(results_dir):
        if csv_file.endswith(".csv"):
            logging.info(f"Processando arquivo CSV: {csv_file}")
            processar_csv(os.path.join(results_dir, csv_file), chrome_binary, chromedriver, verify_ssl=verify_ssl, dry_run=dry_run, allow_scihub=allow_scihub, allow_selenium=allow_selenium)


def second_round_robust(chrome_binary, chromedriver, verify_ssl=True, dry_run=False):
    logging.info("Rodando segunda rodada robusta para falhas: %d itens", len(falhas))
    for title, doi, filename in falhas:
        logging.info(f"Tentando robusto: {title}")
        if not doi:
            doi_resolved = get_doi_from_title(title)
            if doi_resolved:
                doi = doi_resolved
                logging.info(f"DOI resolvido 2: {doi}")
            else:
                logging.info("Não consegui resolver DOI pelo título.")
        # attempt selenium using Sci-Hub first, then direct article URL if available
        for method in [lambda x: try_selenium_scihub(x, chrome_binary, chromedriver), lambda x: try_direct_url_selenium(x, chrome_binary, chromedriver)]:
            # prefer DOI but allow title fallback
            target = doi or title
            pdf_url, metodo = method(target)
            if pdf_url:
                success = download_pdf(pdf_url, filename, verify_ssl=verify_ssl, dry_run=dry_run)
                if success:
                    logging.info(f"Sucesso via {metodo} (robusto)")
                    log_result(title, doi, metodo, "Sucesso", filename)
                    break
        else:
            logging.warning("Falhou até no modo robusto para: %s", title)

def main():
    args = parse_args()
    setup_logging(script_dir / "porp8.log")

    # Ajusta email se necessário
    ensure_contact_email()

    # Checagens iniciais
    missing = initial_checks_and_create_dirs(args.pop8, args.results_dir, args.downloads_dir, args.chrome_binary, args.chromedriver, no_selenium=args.no_selenium)
    if missing:
        for m in missing:
            logging.warning(m)

    # Etapa 1: buscas (pop8query)
    searches = read_search_parameters(script_dir / "search_parameters.csv")
    run_searches(searches, args.pop8, dry_run=args.dry_run, no_search=args.no_search)

    # Agregação
    porp8_search.aggregate_results(searches, Path(args.master_output))

    # Etapa 2: download/processamento
    run_processing_loop(args.results_dir, args.chrome_binary, args.chromedriver, verify_ssl=not args.insecure, dry_run=args.dry_run, allow_scihub=not args.no_scihub, allow_selenium=not args.no_selenium)

    # Segunda rodada
    second_round_robust(args.chrome_binary, args.chromedriver, verify_ssl=not args.insecure, dry_run=args.dry_run)


if __name__ == "__main__":
    main()






