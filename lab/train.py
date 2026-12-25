"""Эксперимент: обучение на подготовленном датасете. Выполняется агентом ClearML."""
import argparse
from pathlib import Path

import joblib
import pandas as pd
from clearml import Dataset, OutputModel, Task
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.naive_bayes import BernoulliNB
from sklearn.pipeline import Pipeline

cli = argparse.ArgumentParser()
cli.add_argument("--name", default="agent: experiment")
cli.add_argument("--model", default="logreg", choices=["logreg", "bernoulli_nb"])
cli.add_argument("--max-features", type=int, default=5000)
cli.add_argument("--ngram-max", type=int, default=1)
cli.add_argument("--dataset-version", default="1.3")
a = cli.parse_args()

Task.force_store_standalone_script()
task = Task.init(project_name="Amazon reviews demo", task_name=a.name, output_uri=True)
# Здесь локальный процесс завершается, а задача уходит в очередь.
# Агент запускает этот же файл заново, и строка ниже уже ничего не делает.
task.execute_remotely(queue_name="default")

ds = Dataset.get(dataset_project="Amazon reviews demo", dataset_name="Amazon reviews prepared",
                 dataset_version=a.dataset_version, alias="prepared")
root = Path(ds.get_local_copy())
train, test = pd.read_parquet(root / "train.parquet"), pd.read_parquet(root / "test.parquet")

clf = LogisticRegression(max_iter=1000) if a.model == "logreg" else BernoulliNB()
pipe = Pipeline([
    ("tfidf", TfidfVectorizer(max_features=a.max_features, ngram_range=(1, a.ngram_max))),
    ("clf", clf),
])
pipe.fit(train["corpus"], train["Polarity"])
pred = pipe.predict(test["corpus"])

logger = task.get_logger()
metrics = {
    "accuracy": accuracy_score(test["Polarity"], pred),
    "f1_macro": f1_score(test["Polarity"], pred, average="macro"),
    "train_accuracy": pipe.score(train["corpus"], train["Polarity"]),
}
for name, value in metrics.items():
    logger.report_single_value(name, value)
    logger.report_scalar("metrics", name, value, iteration=0)
logger.report_table("Classification report", "test", table_plot=pd.DataFrame(
    classification_report(test["Polarity"], pred, output_dict=True)).T)
logger.report_confusion_matrix(
    "Confusion matrix", "test", confusion_matrix(test["Polarity"], pred, labels=[1, 2]),
    xaxis="predicted", yaxis="true", xlabels=["neg", "pos"], ylabels=["neg", "pos"])
samples = pd.DataFrame({"text": test["text"].str[:200], "true": test["Polarity"], "pred": pred})
logger.report_table("Samples", "predictions", table_plot=samples.head(10))
logger.report_table("Samples", "errors",
                    table_plot=samples[samples.true != samples.pred].head(10))

joblib.dump(pipe, "model.pkl", compress=True)
OutputModel(task=task, framework="scikit-learn", name=a.name).update_weights("model.pkl")
print(metrics)
