"""Шаг 1. Версионирование датасета в ClearML.

Качаем Amazon Reviews Polarity (те же данные, что на Kaggle в курсе) с HuggingFace,
режем на батчи и грузим цепочку версий: 1.0 -> 1.1 -> 1.2 -> 1.3.
Каждая версия - child предыдущей (parent_datasets), хранит только дельту файлов.
"""
from pathlib import Path
import urllib.request

import pandas as pd
from clearml import Dataset

PROJECT = "Amazon reviews demo"
NAME = "Amazon reviews demo dataset"
URL = ("https://huggingface.co/datasets/fancyzhx/amazon_polarity/resolve/main/"
       "amazon_polarity/test-00000-of-00001.parquet")
BATCH = 20_000
N_BATCHES = 3

data_dir = Path("data/raw")
data_dir.mkdir(parents=True, exist_ok=True)
src = Path("data/amazon_polarity_test.parquet")
if not src.exists():
    print("Downloading dataset (~117 MB)...")
    urllib.request.urlretrieve(URL, src)

df = pd.read_parquet(src)
# Приводим к формату курса: Polarity (1 = negative, 2 = positive), Title, Review
df = df.rename(columns={"label": "Polarity", "title": "Title", "content": "Review"})
df["Polarity"] = df["Polarity"] + 1
df = df.sample(frac=1, random_state=42).reset_index(drop=True)

# 1.0 - пустая корневая версия (как в примере курса)
parent = Dataset.create(dataset_name=NAME, dataset_project=PROJECT,
                        dataset_version="1.0", description="Root version")
parent.finalize()

for i in range(N_BATCHES):
    batch = df.iloc[i * BATCH:(i + 1) * BATCH]
    path = data_dir / f"batch_{i}.csv"
    batch.to_csv(path, index=False)

    ds = Dataset.create(
        dataset_name=NAME,
        dataset_project=PROJECT,
        dataset_version=f"1.{i + 1}",
        parent_datasets=[parent],
        description=f"+ batch_{i} ({len(batch)} reviews)",
    )
    ds.add_files(path=str(path))
    logger = ds.get_logger()
    logger.report_table("Dataset Preview", "head", table_plot=batch.head(5))
    dist = batch["Polarity"].value_counts().sort_index()
    logger.report_histogram(
        title="Polarity distribution", series="Polarity",
        values=dist.values.tolist(), xlabels=[str(x) for x in dist.index],
        yaxis="Number of samples",
    )
    ds.upload()
    ds.finalize()
    print(f"Uploaded version 1.{i + 1}: id={ds.id}")
    parent = ds

print("Done. Open http://localhost:8080 -> Datasets")
