"""Сценарий лабы. Каждый шаг сначала смотрит на сервер и пропускается, если уже сделан."""
import re
import subprocess
import sys
import time
from pathlib import Path

from clearml import Dataset, Model, Task
from clearml.backend_api.session.client import APIClient

PROJECT = "Amazon reviews demo"
RAW, PREPARED, VERSION = "Amazon reviews demo dataset", "Amazon reviews prepared", "1.3"
ENDPOINT = "sentiment"
EXPERIMENTS = {
    "agent: BernoulliNB mf1000": ["--model", "bernoulli_nb", "--max-features", "1000"],
    "agent: LogReg mf5000": ["--model", "logreg", "--max-features", "5000"],
    "agent: LogReg mf20000 bigrams": ["--model", "logreg", "--max-features", "20000",
                                      "--ngram-max", "2"],
}
LAB = Path(__file__).parent
STATE = Path("/state")


def has_dataset(name):
    try:
        ds = Dataset.get(dataset_project=PROJECT, dataset_name=name, dataset_version=VERSION,
                         only_completed=True)
        return ds is not None
    except ValueError:
        return False


def wait(task, title, timeout=1800):
    start, last = time.time(), None
    while time.time() - start < timeout:
        task.reload()
        if task.status != last:
            last = task.status
            print(f"    {title}: {last}", flush=True)
        if last in ("completed", "published"):
            return
        if last in ("failed", "stopped"):
            print("\n".join(task.get_reported_console_output(5)))
            sys.exit(f"{title}: {last}. Подробности во вкладке Console в UI")
        time.sleep(4)
    sys.exit(f"{title}: не дождался за {timeout} с. Проверь docker compose logs agent-worker")


def find(name, statuses, **extra):
    tasks = Task.get_tasks(project_name=PROJECT, task_name=f"^{re.escape(name)}$",
                           task_filter={"status": statuses, "order_by": ["-last_update"], **extra})
    return tasks[0] if tasks else None


DONE, ACTIVE = ["completed", "published"], ["queued", "in_progress"]

print("[1/5] Сырой датасет", flush=True)
if has_dataset(RAW):
    print("    уже загружен")
else:
    subprocess.run([sys.executable, "/app/src/01_upload_datasets.py"], check=True)

print("[2/5] Пайплайн DataPrepare на агенте", flush=True)
if has_dataset(PREPARED):
    print("    подготовленный датасет уже есть")
else:
    out = subprocess.run([sys.executable, str(LAB / "pipeline.py")],
                         capture_output=True, text=True)
    match = re.search(r"task id=([0-9a-f]{32})", out.stdout + out.stderr)
    if not match:
        sys.exit(out.stdout + out.stderr)
    wait(Task.get_task(match.group(1)), "DataPrepare")

print("[3/5] Эксперименты на агенте", flush=True)
for name, args in EXPERIMENTS.items():
    if not find(name, DONE) and not find(name, ACTIVE):
        subprocess.run([sys.executable, str(LAB / "train.py"), "--name", name, *args],
                       check=True, stdout=subprocess.DEVNULL)
results = []
for name in EXPERIMENTS:
    task = find(name, DONE) or find(name, ACTIVE)
    wait(task, name)
    values = task.get_reported_single_values()
    results.append((values["f1_macro"], values["accuracy"], values["train_accuracy"], name, task))
results.sort(key=lambda r: r[0], reverse=True)
for f1, acc, train_acc, name, _ in results:
    print(f"    {name:32s} accuracy={acc:.4f} f1={f1:.4f} (train {train_acc:.4f})")

print("[4/5] Публикую лучшую модель и отчёт", flush=True)
best = results[0][4]
model = Model(best.models["output"][-1].id)
if not model.published:
    model.publish()
print(f"    {results[0][3]}: model id={model.id}")

rows = "\n".join(f"| {n} | {acc:.4f} | {f1:.4f} | {tr:.4f} |" for f1, acc, tr, n, _ in results)
text = (f"# Сравнение моделей\n\nДатасет: {PREPARED} {VERSION}, test одинаковый для всех.\n\n"
        "| Эксперимент | accuracy, test | f1_macro, test | accuracy, train |\n"
        "|---|---|---|---|\n" + rows + f"\n\nВ serving развёрнута {results[0][3]}.\n")
client = APIClient()


def api(action, **data):
    r = client.session.send_request("reports", action, json=data)
    if not r.ok:
        sys.exit(f"reports.{action}: {r.text}")
    return r.json()["data"]


found = client.tasks.get_all(name="^Model comparison$", type=["report"],
                             search_hidden=True, only_fields=["id"])
report_id = found[0].id if found else api("create", name="Model comparison",
                                          project=best.project)["id"]
api("update", task=report_id, report=text)
print("    отчёт Model comparison обновлён")

print("[5/5] ClearML Serving", flush=True)


def serving(*args):
    r = subprocess.run(["clearml-serving", "--yes", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout + r.stderr)
    return r.stdout


state = STATE / "serving_id"
service = state.read_text().strip() if state.exists() else ""
try:
    service = service and Task.get_task(service).id
except Exception:  # сервер пересоздали, а файл остался
    service = ""
if not service:
    service = re.search(r"id=([0-9a-f]{32})",
                        serving("create", "--name", "Amazon Reviews")).group(1)
    state.write_text(service)
serving("--id", service, "model", "add", "--engine", "sklearn", "--endpoint", ENDPOINT,
        "--model-id", model.id, "--preprocess", str(LAB / "preprocess.py"),
        "--name", results[0][3], "--project", PROJECT)
print(f"    serving id={service}, endpoint=/serve/{ENDPOINT}")
