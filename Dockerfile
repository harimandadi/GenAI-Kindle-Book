FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt requirements-serve.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    -r requirements-serve.txt
COPY . .
ENV PYTHONPATH="/app/shared:/app/part1_foundations:/app/part2_agents"
ENV PYTHONPATH="$PYTHONPATH:/app/part3_langgraph:/app/part4_rag:/app/part5_observability"
ENV PYTHONPATH="$PYTHONPATH:/app/part6_production:/app/part7_guardrails_gateway:/app/part8_mcp_deep_agents:/app/part9_deployment"
RUN useradd --create-home app && chown -R app /app
USER app
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request as u; \
  u.urlopen('http://127.0.0.1:8000/healthz')"
CMD ["uvicorn", "ch17_05_run:app", "--factory", \
     "--host", "0.0.0.0", "--port", "8000"]
