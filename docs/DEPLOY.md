# Deploying the KodamaTaima demo

The demo is Python standard library only: no build step, no dependency
install, one process.

## Local

```sh
PYTHONPATH=src python3 -m kodamataima   # http://localhost:8080
python3 -m unittest discover -s tests -v
```

## Container / Fly.io Sprite-style deployment

```sh
docker build -t kodama-taima .
docker run -p 8080:8080 kodama-taima
# or, with Fly.io:
fly launch --no-deploy   # review fly.toml, rename app if taken
fly deploy
```

## Connectors

Pinecone (cited search), Box (sources/evidence) and Deepgram (voice) are
reached through connector endpoints configured by environment:

- `KODAMATAIMA_PINECONE_CONNECTOR_URL`
- `KODAMATAIMA_BOX_CONNECTOR_URL`
- `KODAMATAIMA_DEEPGRAM_CONNECTOR_URL`

Credentials stay on the connector side and never enter the image, the
repository or the logs. Without endpoints configured, the demo runs on the
declared synthetic corpus with the same fallbacks exercised in tests:
abstention, local evidence cache with pending upload, and full text UI.
