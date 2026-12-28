FROM python:3.12-slim
WORKDIR /srv/agentnetwork
COPY pyproject.toml ./
COPY agentnetwork ./agentnetwork
COPY alembic ./alembic
COPY alembic.ini ./
RUN pip install --no-cache-dir . alembic
RUN mkdir -p /srv/agentnetwork/storage && useradd -r -u 10001 appuser && chown -R appuser /srv/agentnetwork
USER appuser
EXPOSE 8000
CMD ["uvicorn", "agentnetwork.main:app", "--host", "0.0.0.0", "--port", "8000"]
