from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import uuid
import os
import fiona
from pyproj import Transformer
import shutil

app = FastAPI()

# Allow frontend to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROCESSED_DIR = "static/processed"
os.makedirs(PROCESSED_DIR, exist_ok=True)

@app.post("/reproject")
async def reproject_file(
    file: UploadFile = File(...),
    target_epsg: str = Form(...)
):
    # Save temp input
    input_path = f"tmp_{uuid.uuid4()}.geojson"
    with open(input_path, "wb") as buffer:
        buffer.write(await file.read())

    # Output path
    output_path = f"{PROCESSED_DIR}/reproj_{uuid.uuid4()}.geojson"

    # Read using Fiona
    with fiona.open(input_path, "r") as src:
        input_crs = src.crs
        features = list(src)

    # Transformer
    transformer = Transformer.from_crs(
        input_crs,  # EPSG from file
        f"EPSG:{target_epsg}",
        always_xy=True
    )

    # Reproject and write output
    schema = features[0]["properties"]
    with fiona.open(
        output_path,
        "w",
        driver="GeoJSON",
        crs=f"EPSG:{target_epsg}",
        schema=src.schema
    ) as dst:
        for feat in features:
            geom = feat["geometry"]

            if geom["type"] == "Point":
                x, y = transformer.transform(*geom["coordinates"])
                geom["coordinates"] = (x, y)

            dst.write({
                "geometry": geom,
                "properties": feat["properties"]
            })

    # Cleanup
    os.remove(input_path)

    return {"download_url": f"/download?file={output_path}"}


@app.get("/download")
async def download(file: str):
    return FileResponse(file)