FROM python:3.12-slim
# Not root; same uid as the FFmpeg container (shared /data volume)
RUN useradd -m -u 1000 app && mkdir /data && chown app /data
WORKDIR /code
# Requirements first: this layer stays cached when only the code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app . .
RUN chown app /code
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
