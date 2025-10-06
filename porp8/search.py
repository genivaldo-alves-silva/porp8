import logging
import random
import subprocess
import time
import os
import pandas as pd


def execute_search(datasource, search_type, query, period, output_file, pop8query_path, result_limit=1000, dry_run=False):
    wait_time = random.uniform(60.0, 300.0)
    logging.info(f"Próximo intervalo de espera: {wait_time:.2f}s")
    command = [
        str(pop8query_path),
        datasource,
        search_type, query,
        "--years", period,
        "--max", str(result_limit),
        "--wait", str(wait_time),
        output_file,
    ]
    if dry_run:
        logging.info("[dry-run] comando: %s", " ".join(command))
        return

    try:
        result = subprocess.run(command, check=True, text=True, capture_output=True)
        logging.info(f"Busca concluída. Resultados salvos em {output_file}")
        logging.debug(result.stdout)
    except subprocess.CalledProcessError as e:
        logging.error(f"Erro na busca: {e.stderr}")


def aggregate_results(searches, master_output_file):
    dfs = []
    for search in searches:
        file_path = search.get("output_file")
        if file_path and os.path.exists(file_path):
            try:
                df = pd.read_csv(file_path)
                df["SearchTerm"] = search.get("query")
                df["SearchType"] = search.get("search_type")
                df["DataSource"] = search.get("datasource")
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
    if not os.path.exists(csv_file_path):
        logging.warning(f"Arquivo de parâmetros não encontrado: {csv_file_path}")
        return []
    import csv
    with open(csv_file_path, mode="r", encoding='utf-8') as file:
        csv_reader = csv.DictReader(file)
        return [row for row in csv_reader]


def run_searches(searches, pop8path, dry_run=False, no_search=False, result_limit=1000):
    if no_search:
        logging.info("Pulado: etapa de execução do pop8query (--no-search)")
        return

    for search in searches:
        logging.info(f"Executando busca: {search.get('query')} ({search.get('search_type')})")
        execute_search(
            search.get("datasource"),
            search.get("search_type"),
            search.get("query"),
            search.get("period"),
            search.get("output_file"),
            pop8path,
            result_limit=result_limit,
            dry_run=dry_run,
        )
        if search != searches[-1]:
            random_pause = random.uniform(30.0, 90.0)
            logging.info(f"Aguardando {random_pause:.2f}s antes da próxima busca...")
            if not dry_run:
                time.sleep(random_pause)

    logging.info("Todas as buscas concluídas.")
