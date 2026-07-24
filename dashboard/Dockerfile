FROM python:3.11-slim
WORKDIR /app
COPY dashboard/app.py ./app.py
RUN pip install --no-cache-dir streamlit pandas requests
EXPOSE 8502
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8502"]
