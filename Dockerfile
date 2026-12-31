FROM python:3.13-slim
WORKDIR /app
COPY app/ /app/
RUN mkdir /data && chown 65532:65532 /data
USER 65532:65532
EXPOSE 8092
CMD ["python", "-u", "server.py"]
