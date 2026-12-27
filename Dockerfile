FROM python:3.11-slim
WORKDIR /srv
# Set INSTALL_EXTRAS=ml to build an image that can run ANALYZER=real.
ARG INSTALL_EXTRAS=""
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir ".${INSTALL_EXTRAS:+[$INSTALL_EXTRAS]}"
COPY . .
EXPOSE 8000
CMD ["sh", "scripts/start.sh"]
