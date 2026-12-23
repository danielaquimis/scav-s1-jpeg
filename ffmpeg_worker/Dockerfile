# Stage 1: static FFmpeg build with libvmaf, SVT-AV1, x265, libvpx, OpenJPEG
FROM mwader/static-ffmpeg:7.1 AS ffmpeg

# Stage 2: small Python image that runs the worker
FROM python:3.12-alpine
COPY --from=ffmpeg /ffmpeg /ffprobe /usr/local/bin/
# Same uid as the API so both can write to the shared volume
RUN adduser -D -u 1000 app && mkdir /data && chown app /data
WORKDIR /worker
COPY server.py .
USER app
CMD ["python", "server.py"]
