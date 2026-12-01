# No PyPI/network access during the Python dependency installation.
# Run ./deploy.sh to download checksummed wheels via HOST curl -4 first.
FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt ./
COPY wheels/ /tmp/wheels/
RUN python -m pip install --no-index --no-cache-dir --find-links=/tmp/wheels -r requirements.txt \
    && python -m pip check \
    && rm -rf /tmp/wheels
COPY main.py ./
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
