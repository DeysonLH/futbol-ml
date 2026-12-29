FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt pyproject.toml config.yaml ./
# PyTorch para CPU: la imagen pesa mucho menos que con soporte de GPU
RUN pip install --no-cache-dir torch==$(grep '^torch==' requirements.txt | cut -d= -f3) --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY artefactos ./artefactos
RUN pip install --no-cache-dir --no-deps -e . && useradd app
USER app
EXPOSE 8000
CMD ["futbol-ml", "api", "--host", "0.0.0.0"]
