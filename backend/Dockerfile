FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 appuser
COPY download_disease_model.py /tmp/download_disease_model.py
ARG INSTALL_DISEASE_MODEL=true
RUN if [ "$INSTALL_DISEASE_MODEL" = "true" ]; then python /tmp/download_disease_model.py; fi
COPY --chown=appuser:appuser krishiai_backend/ /app/
COPY --chown=appuser:appuser entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
USER appuser
EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]
