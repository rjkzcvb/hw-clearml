# Один образ на все свои сервисы: tools, агенты, serving, streamlit.
# Версии совпадают везде, поэтому модель (pickle), обученная на агенте,
# гарантированно открывается в serving.
FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_ROOT_USER_ACTION=ignore PYTHONPATH=/app/lab
COPY requirements.txt requirements-agent.txt /tmp/
RUN pip install -q -r /tmp/requirements.txt \
 && pip install -q --no-deps clearml-serving==1.3.0
# У агента свои (старые) зависимости, поэтому он живёт в отдельном venv
RUN python -m venv /opt/agent \
 && /opt/agent/bin/pip install -q -r /tmp/requirements-agent.txt \
 && /opt/agent/bin/pip install -q --no-deps clearml-agent==1.9.2
COPY . /app/lab
WORKDIR /app
ENTRYPOINT ["python", "/app/lab/entry.py"]
