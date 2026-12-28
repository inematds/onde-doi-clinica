FROM python:3.12-slim
RUN useradd -m clinica && mkdir /dados && chown clinica /dados
WORKDIR /app
COPY --chown=clinica . .
USER clinica
ENV CLINICA_DADOS=/dados PYTHONUNBUFFERED=1
EXPOSE 8090
HEALTHCHECK CMD python3 -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8090/api/saude',timeout=3)"
CMD ["python3","clinica","abrir","--host","0.0.0.0"]
