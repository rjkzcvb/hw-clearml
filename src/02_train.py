"""Шаг 2. Трекинг экспериментов в ClearML.

Берём нужную версию датасета, учим TF-IDF + классификатор,
логируем параметры, метрики, таблицы, confusion matrix и саму модель.
Параметры можно менять из UI (Clone -> Edit -> Enqueue) - это и есть смысл task.connect.
"""
import argparse
from pathlib import Path

import joblib
import pandas as pd
from clearml import Dataset, OutputModel, Task
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import BernoulliNB
from sklearn.pipeline import Pipeline

cli = argparse.ArgumentParser()
cli.add_argument("--dataset-version", default="1.3")
cli.add_argument("--model", default="logreg", choices=["logreg", "bernoulli_nb"])
cli.add_argument("--max-features", type=int, default=5000)
a = cli.parse_args()

task = Task.init(
    project_name="Amazon reviews demo",
    task_name=f"TF-IDF {a.model} ds{a.dataset_version} mf{a.max_features}",
    output_uri=True,  # модель уйдёт на fileserver ClearML
)
args = {
    "dataset_name": "Amazon reviews demo dataset",
    "dataset_project": "Amazon reviews demo",
    "dataset_version": a.dataset_version,
    "model": a.model,
    "max_features": a.max_features,
    "test_size": 0.2,
    "random_state": 42,
}
args = task.connect(args)  # гиперпараметры видны и редактируются в UI

ds = Dataset.get(dataset_name=args["dataset_name"],
                 dataset_project=args["dataset_project"],
                 dataset_version=args["dataset_version"])
ds_path = Path(ds.get_local_copy())  # все файлы версии вместе с родителями
df = pd.concat([pd.read_csv(f) for f in sorted(ds_path.glob("*.csv"))])
df["text"] = df["Title"].fillna("") + " " + df["Review"].fillna("")
print(f"Dataset {args['dataset_version']}: {len(df)} rows")

x_tr, x_te, y_tr, y_te = train_test_split(
    df["text"], df["Polarity"], test_size=float(args["test_size"]),
    random_state=int(args["random_state"]), stratify=df["Polarity"])

clf = LogisticRegression(max_iter=1000) if args["model"] == "logreg" else BernoulliNB()
pipe = Pipeline([
    ("tfidf", TfidfVectorizer(max_features=int(args["max_features"]),
                              stop_words="english")),
    ("clf", clf),
])
pipe.fit(x_tr, y_tr)
pred = pipe.predict(x_te)

logger = task.get_logger()
acc, f1 = accuracy_score(y_te, pred), f1_score(y_te, pred, average="macro")
logger.report_single_value("accuracy", acc)
logger.report_single_value("f1_macro", f1)
logger.report_scalar("metrics", "accuracy", acc, iteration=0)
logger.report_scalar("metrics", "f1_macro", f1, iteration=0)
logger.report_table("Classification report", "metrics",
                    table_plot=pd.DataFrame(classification_report(
                        y_te, pred, output_dict=True)).T)
logger.report_confusion_matrix("Confusion matrix", "test",
                               confusion_matrix(y_te, pred, labels=[1, 2]),
                               xlabels=["neg", "pos"], ylabels=["neg", "pos"])
# семплы: несколько ошибок модели
errors = pd.DataFrame({"text": x_te.str[:200], "true": y_te, "pred": pred})
logger.report_table("Samples", "errors",
                    table_plot=errors[errors.true != errors.pred].head(10))

joblib.dump(pipe, "model.pkl", compress=True)
OutputModel(task=task, framework="scikit-learn", name=f"tfidf-{args['model']}") \
    .update_weights(weights_filename="model.pkl")
print(f"accuracy={acc:.4f} f1_macro={f1:.4f}")
task.close()
