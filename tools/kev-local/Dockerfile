# Kev-9B on a 16 GB GPU (RTX 4080 Super): merged in bf16 on CPU once, then served with 8-bit weights (bitsandbytes).
FROM nvidia/cuda:12.8.1-cudnn-runtime-ubuntu24.04
ENV DEBIAN_FRONTEND=noninteractive PIP_BREAK_SYSTEM_PACKAGES=1 HF_HOME=/hf PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip python3-dev git build-essential && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
# kev pinned to the commit read on 2026-12-06
RUN git clone https://github.com/jaredpalmer/kev /opt/kev && cd /opt/kev && git checkout 0588f85f17efe63b02b759afce26e2a40e5fad52 \
 && pip install --no-cache-dir -e ".[serve]" "bitsandbytes>=0.45"
COPY serve_int8.py /opt/
ENV USE_HUB_KERNELS=0
WORKDIR /opt/kev
EXPOSE 8009
CMD ["python3", "/opt/serve_int8.py", "--port", "8009"]
