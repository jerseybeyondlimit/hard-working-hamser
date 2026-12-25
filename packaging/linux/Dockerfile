# The build context only needs the exported, hashed pip requirements.
ARG BASE=python:3.12-slim-trixie
FROM ${BASE}
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1 LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
    binutils ca-certificates fonts-noto-cjk libgtk-3-0t64 adwaita-icon-theme libgssapi-krb5-2 libbrotli1 libegl1 libgl1 libdbus-1-3 libfontconfig1 libglib2.0-0t64 \
    libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
    libxcb-render-util0 libxcb-shape0 libxcb-randr0 libxcb-shm0 libxcb-sync1 libxcb-xfixes0 \
    libxrender1 libx11-xcb1 libxi6 libsm6 libxext6 libxrandr2 libwayland-client0 libwayland-cursor0 \
    libwayland-egl1 libxkbcommon0 xvfb xauth openbox weston dbus-x11 \
    && apt-get clean
COPY build.txt /opt/desk-rat/requirements.txt
RUN python -m pip install --require-hashes --only-binary :all: -r /opt/desk-rat/requirements.txt
WORKDIR /work
CMD ["python", "tools/build.py"]
