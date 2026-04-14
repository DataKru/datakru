# Full image: includes gcc, g++, make — no apt-get whack-a-mole
FROM python:3.10

WORKDIR /app

# Only package slim doesn't have: MySQL client dev headers
RUN apt-get update && \
    apt-get install -y --no-install-recommends default-libmysqlclient-dev && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# phik (ydata-profiling dep) needs cmake+ninja to build its C++ extension.
# --no-build-isolation lets the build use the system g++ and make.
RUN pip install --no-cache-dir scikit-build-core pybind11 cmake ninja && \
    pip install --no-cache-dir --no-build-isolation "phik>=0.12.5,<0.13"

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Decap CMS static admin (required for /admin in production image)
RUN test -d admin && test -f admin/index.html && test -f admin/config.yml

RUN mkdir -p uploads static/reports config

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:8000/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

