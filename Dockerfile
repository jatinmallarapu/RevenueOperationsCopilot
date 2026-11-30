FROM python:3.12-slim
WORKDIR /app
ENV PARCEL_PROJECT_ROOT=/app
COPY requirements.lock pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir -c requirements.lock . && useradd --create-home parcel
COPY data ./data
COPY evals ./evals
RUN mkdir runtime && chown -R parcel:parcel /app
USER parcel
EXPOSE 8090
CMD ["sh", "-c", "parcel seed && parcel warehouse && uvicorn gtm_copilot.api:app --host 0.0.0.0 --port 8090"]
