FROM python:3.12-slim
WORKDIR /app
COPY server.py /app/server.py
# Skill (budget_query.py) und DB werden zur Laufzeit read-only eingebunden
USER nobody
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"
CMD ["python", "-u", "/app/server.py"]
