FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir streamlit requests websockets pandas pydeck streamlit-geolocation
COPY .streamlit ./.streamlit
COPY streamlit_app.py ./
COPY app_pages ./app_pages
COPY ui ./ui
ENV PYTHONUNBUFFERED=1
CMD ["sh", "-c", "exec streamlit run streamlit_app.py --server.address 0.0.0.0 --server.port ${PORT:-8501} --server.headless true"]
