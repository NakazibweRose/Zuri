# Destination photos

Each destination shows `/images/<slug>.jpg` if it exists (otherwise its icon).
Fill this folder with real, freely-licensed photos and their credits:

    python scripts/fetch_images.py

Check every photo, then commit the `.jpg` files and `credits.json`.
To use your own photo instead, save it as `<slug>.jpg` here and add an entry to
`credits.json`: `{"<slug>": {"author": "...", "license": "...", "source": "..."}}`.
