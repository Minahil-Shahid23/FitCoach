"""Write docs/postman_collection.json from the API's own OpenAPI description.

python -m scripts.export_postman
"""

import json
from pathlib import Path

from app.main import create_app

OUTPUT = Path("docs/postman_collection.json")


def collection(spec: dict) -> dict:
    """A Postman v2.1 collection with one folder per tag. Set {{token}} after logging in."""
    folders: dict[str, list] = {}
    for path, operations in spec["paths"].items():
        for method, operation in operations.items():
            url = "{{base_url}}" + path.replace("{", ":").replace("}", "")
            request = {"method": method.upper(), "url": url, "header": []}
            if (
                "requestBody" in operation
                and "application/json" in (operation["requestBody"]["content"])
            ):
                request["header"].append({"key": "Content-Type", "value": "application/json"})
                request["body"] = {"mode": "raw", "raw": "{}"}
            item = {"name": operation.get("summary", path), "request": request}
            folders.setdefault(operation.get("tags", ["other"])[0], []).append(item)
    return {
        "info": {
            "name": spec["info"]["title"],
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{token}}"}]},
        "variable": [
            {"key": "base_url", "value": "http://localhost:8000"},
            {"key": "token", "value": ""},
        ],
        "item": [{"name": tag, "item": items} for tag, items in folders.items()],
    }


def main() -> None:
    OUTPUT.write_text(json.dumps(collection(create_app().openapi()), indent=2) + "\n")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
