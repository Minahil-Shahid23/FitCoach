FROM python:3.11-slim
WORKDIR /srv
# Set INSTALL_EXTRAS=ml to build an image that can run ANALYZER=real.
ARG INSTALL_EXTRAS=""
COPY pyproject.toml ./
COPY app ./app
ENV PIP_DEFAULT_TIMEOUT=300 PIP_RETRIES=10
RUN pip install --upgrade pip
RUN --mount=type=cache,target=/root/.cache/pip pip install ".${INSTALL_EXTRAS:+[$INSTALL_EXTRAS]}"
COPY . .
EXPOSE 8000
CMD ["sh", "scripts/start.sh"]
