FROM kalilinux/kali-rolling

ENV DEBIAN_FRONTEND=noninteractive

RUN apt update && apt install -y \
    kali-linux-headless \
    curl \
    wget \
    git \
    python3 \
    python3-pip \
    netcat-traditional \
    iputils-ping

WORKDIR /work

RUN mkdir files

COPY script.sh .
COPY entrypoint.sh .

RUN chmod +x /work/entrypoint.sh

ENTRYPOINT ["/bin/bash", "/work/entrypoint.sh"]