FROM python:3.12-slim
WORKDIR /app
# Libraries OpenCV needs (ultralytics installs the non-headless build)
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
# CPU-only PyTorch: the default wheels pull several GB of CUDA libraries
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONUNBUFFERED=1 MLFLOW_TRACKING_URI=sqlite:////tmp/mlflow.db
# token.json is gitignored, so it is recreated from GMAIL_TOKEN_JSON at start
CMD ["sh", "-c", "if [ -n \"$GMAIL_TOKEN_JSON\" ]; then printf '%s' \"$GMAIL_TOKEN_JSON\" > token.json; fi; exec uvicorn api.server:app --host 0.0.0.0 --port ${PORT:-8001}"]
