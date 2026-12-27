FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home genie && mkdir /data && chown genie /data
COPY storage.py serve.py app.py commerce.py genie.py planner.py ./
COPY web web
COPY twiggy_genie_v1 twiggy_genie_v1
USER genie
ENV DB=/data/twiggy.db
EXPOSE 8000
CMD ["python","serve.py"]
