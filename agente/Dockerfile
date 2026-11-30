FROM python:3.12-slim
WORKDIR /app
COPY agente/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agente/app app
COPY agente/skills skills
COPY agente/evals evals
COPY base-conhecimento /base-conhecimento
ENV BASE_CONHECIMENTO=/base-conhecimento \
    FASTEMBED_CACHE_PATH=/modelos
EXPOSE 8095
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8095"]
