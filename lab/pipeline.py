"""Пайплайн подготовки данных: split -> clean train + clean test -> новый датасет.

Контроллер выполняется агентом из очереди services, шаги - агентом из очереди default.
"""
from clearml import PipelineController, Task

from preprocess import clean_text

Task.force_store_standalone_script()  # агенту не нужен git-репозиторий


def split_dataset(dataset_project, dataset_name, dataset_version, test_size, random_state):
    from pathlib import Path
    import pandas as pd
    from clearml import Dataset, Logger
    from sklearn.model_selection import train_test_split

    ds = Dataset.get(dataset_project=dataset_project, dataset_name=dataset_name,
                     dataset_version=str(dataset_version), alias="raw")
    files = sorted(Path(ds.get_local_copy()).glob("*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df["text"] = df["Title"].fillna("") + " " + df["Review"].fillna("")
    df = df[["Polarity", "text"]]
    train, test = train_test_split(df, test_size=float(test_size),
                                   random_state=int(random_state), stratify=df["Polarity"])
    for name, part in (("train", train), ("test", test)):
        counts = part["Polarity"].value_counts().sort_index()
        Logger.current_logger().report_histogram(
            "Class distribution", name, values=counts.tolist(),
            xlabels=[str(i) for i in counts.index], yaxis="reviews")
    print(f"files={len(files)} train={len(train)} test={len(test)}")
    return train.reset_index(drop=True), test.reset_index(drop=True)


def clean_part(df):
    df = df.copy()
    df["corpus"] = df["text"].map(clean_text)
    before = len(df)
    df = df[df["corpus"].str.len() > 0].reset_index(drop=True)
    print(f"cleaned {len(df)} rows, dropped empty: {before - len(df)}")
    return df


def save_dataset(train, test, dataset_project, prepared_name, dataset_version):
    from pathlib import Path
    from clearml import Dataset

    out = Path("prepared")
    out.mkdir(exist_ok=True)
    train.to_parquet(out / "train.parquet")
    test.to_parquet(out / "test.parquet")
    ds = Dataset.create(dataset_project=dataset_project, dataset_name=prepared_name,
                        dataset_version=str(dataset_version),
                        description=f"train/test, prepared from raw version {dataset_version}")
    ds.add_files(str(out))
    ds.get_logger().report_table("Preview", "train", table_plot=train.head(5))
    ds.upload()
    ds.finalize()
    return ds.id


pipe = PipelineController(name="DataPrepare", project="Amazon reviews demo", version="1.0.0")
pipe.add_parameter("dataset_project", "Amazon reviews demo")
pipe.add_parameter("dataset_name", "Amazon reviews demo dataset")
pipe.add_parameter("dataset_version", "1.3")
pipe.add_parameter("prepared_name", "Amazon reviews prepared")
pipe.add_parameter("test_size", 0.2, param_type="float")
pipe.add_parameter("random_state", 42, param_type="int")

pipe.add_function_step(
    "split", split_dataset, execution_queue="default",
    function_kwargs={k: "${pipeline.%s}" % k for k in (
        "dataset_project", "dataset_name", "dataset_version", "test_size", "random_state")},
    function_return=["train", "test"])
for part in ("train", "test"):
    pipe.add_function_step(
        f"clean_{part}", clean_part, execution_queue="default", parents=["split"],
        function_kwargs={"df": "${split.%s}" % part},
        function_return=["clean"], helper_functions=[clean_text])
pipe.add_function_step(
    "save_dataset", save_dataset, execution_queue="default",
    parents=["clean_train", "clean_test"],
    function_kwargs=dict(
        train="${clean_train.clean}", test="${clean_test.clean}",
        dataset_project="${pipeline.dataset_project}",
        prepared_name="${pipeline.prepared_name}",
        dataset_version="${pipeline.dataset_version}"),
    function_return=["prepared_dataset_id"])

pipe.start(queue="services")
