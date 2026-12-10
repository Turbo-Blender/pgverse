FROM nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    TZ=Europe/Warsaw \
    MPLBACKEND=Agg

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      tzdata \
      build-essential \
      poppler-utils \
      tesseract-ocr tesseract-ocr-pol \
      libgl1 libglib2.0-0 libsm6 libxrender1 libxext6 \
      python3.10 python3-pip python3.10-dev python3-tk \
      git cmake ninja-build \
    && ln -fs /usr/share/zoneinfo/$TZ /etc/localtime \
    && dpkg-reconfigure --frontend noninteractive tzdata \
    && ln -s /usr/bin/python3.10 /usr/bin/python \
    && pip install --upgrade pip \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
      torch torchvision torchaudio \
      --index-url https://download.pytorch.org/whl/cu121

WORKDIR /opt/pgverse

COPY research/ocr/scalanie_ocr/requirements.txt /tmp/ocr-requirements.txt
RUN sed -i '/^onnxruntime/d' /tmp/ocr-requirements.txt && \
    pip install --no-cache-dir -r /tmp/ocr-requirements.txt && \
    pip install --no-cache-dir onnxruntime-gpu einops timm paddleocr paddlepaddle-gpu tokenizers==0.21.0

RUN git clone --depth 1 https://github.com/facebookresearch/detectron2.git /detectron2 && \
    python -m pip install --no-cache-dir /detectron2 && \
    rm -rf /detectron2 && \
    pip install --no-cache-dir layoutparser[detectron2]

COPY . .

WORKDIR /opt/pgverse/research/ocr/scalanie_ocr

CMD ["python", "-u", "mozg_ocr_updated.py", "--help"]
