# MLOps-стенд на ClearML: тональность отзывов Amazon

Домашнее задание курса «MLOps для DevOps». За основу взят
[ya.camp.2025-clearml](https://github.com/levkovalenko/ya.camp.2025-clearml).

## Запуск

Нужен Docker, свободно около 10 ГБ на диске.

```bash
bash run_lab.sh        # поднять стенд и прогнать все шаги
bash share.sh          # открыть доступ снаружи (только чтение)
bash share.sh stop     # закрыть доступ
```

Пароли создаются при первом запуске и лежат в `docker/.env`. Скрипт выводит их в конце.

| Что | Адрес |
|---|---|
| ClearML | http://localhost:8080 |
| Streamlit | http://localhost:8501 |
| API модели | `POST http://localhost:8082/serve/sentiment` |

```bash
curl -X POST http://localhost:8082/serve/sentiment \
  -H 'Content-Type: application/json' -d '{"text": "Broke after two days"}'
# {"polarity":1,"label":"Negative"}
```

## Что сделано

| Задание | Где смотреть в ClearML | Код |
|---|---|---|
| Сервер на docker compose | | `docker/docker-compose.yaml` |
| Версии датасета 1.0–1.3 | Datasets → Amazon reviews demo dataset | `src/01_upload_datasets.py` |
| Агенты и очереди | Workers & Queues | `docker/docker-compose.yaml` |
| Пайплайн подготовки данных | Pipelines → DataPrepare | `lab/pipeline.py` |
| Обучение на агенте, метрики, примеры, модели | Projects → Amazon reviews demo, задачи `agent: …` | `lab/train.py` |
| Отчёт со сравнением | Reports → Model comparison | `lab/run.py` |
| Деплой через ClearML Serving | Projects → DevOps | `lab/preprocess.py`, `lab/run.py` |
| Интерфейс | Streamlit | `lab/app.py` |

## Результаты

Датасет 1.3, 60 000 отзывов: 48 000 train и 12 000 test. Test одинаковый для всех моделей.

| Модель | accuracy, test | accuracy, train |
|---|---|---|
| TF-IDF 20 000, слова и пары слов + LogisticRegression | **0.896** | 0.929 |
| TF-IDF 5 000 слов + LogisticRegression | 0.880 | 0.904 |
| TF-IDF 1 000 слов + BernoulliNB | 0.828 | 0.830 |

В serving стоит первая модель.

## Решения, которые стоит пояснить

- **Два агента.** Контроллер пайплайна занимает агента, пока идут шаги. С одним агентом
  шаги ждали бы контроллер, а контроллер ждал бы шаги. Поэтому контроллер работает
  в очереди `services`, а шаги и обучение в `default`.
- **Один образ для обучения и serving.** Модель сохраняется через pickle, и с другой
  версией scikit-learn она может не открыться.
- **Одна функция очистки текста** (`clean_text`) в пайплайне и в serving.
- **Без Triton.** Модель из scikit-learn работает на CPU, Triton её напрямую не запускает.
- **Наружу только чтение.** Перед ClearML стоит nginx (`docker/gateway.conf`), который
  пропускает только методы чтения. Стандартные ключи ClearML заменены на случайные.

## Ограничения

- Модель плохо понимает отрицания: «Not bad at all» она считает негативным отзывом.
- Лучшая модель выбрана по test, поэтому её оценка немного завышена. Для строгой оценки
  нужна отдельная validation-выборка.
- Мониторинга и алертов нет.
