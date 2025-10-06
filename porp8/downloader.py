import logging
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

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DEFAULT_SCIHUB_DOMAINS = [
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


def try_scihub(doi_or_url, scihub_domains=None, verify_ssl=True):
    scihub_domains = scihub_domains or DEFAULT_SCIHUB_DOMAINS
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


def try_unpaywall(doi, contact_email):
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


def iniciar_driver(chrome_binary, chromedriver_path, user_agent=None):
    chrome_options = Options()
    chrome_options.binary_location = str(chrome_binary)
    if user_agent:
        chrome_options.add_argument(f"--user-agent={user_agent}")
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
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
        for domain in DEFAULT_SCIHUB_DOMAINS:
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
        driver = iniciar_driver(chrome_binary, chromedriver_path)
        driver.get(article_url)
        time.sleep(5)
        handle_cookies(driver)
        candidates = driver.find_elements(By.TAG_NAME, "a") + driver.find_elements(By.TAG_NAME, "iframe") + driver.find_elements(By.TAG_NAME, "embed")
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


def log_result(title, doi, metodo, status, filename, log_path):
    csv_log = log_path
    write_header = not csv_log.exists()
    with open(csv_log, 'a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(["Title", "DOI", "Método", "Status", "Arquivo"])
        writer.writerow([title, doi, metodo, status, filename])
