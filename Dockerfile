FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends \
    openjdk-21-jdk-headless maven python3 ca-certificates
WORKDIR /artifact
COPY . .
RUN sh scripts/build.sh
ENTRYPOINT ["python3", "-B", "scripts/solve_extensions.py"]
CMD ["--help"]
