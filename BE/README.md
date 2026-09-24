# GapZer0 Flask API bootstrap

This service registers the HTTP operations in
`docs/gapzero-openapi-v1.yaml` and serves the same source document to Swagger
UI. Domain persistence and workflow behavior are intentionally not included in
this bootstrap, so every documented business operation returns a structured
`501 Not Implemented` response until its implementation is delivered.

When deployed, use:

- `/api/docs/` for Swagger UI;
- `/api/openapi.yaml` for the OpenAPI source; and
- `/api/v1/...` for the documented API operations.

Run the focused route-contract test locally with:

```bash
PYTHONPATH=BE python3 -m unittest discover -s BE/tests -v
```
