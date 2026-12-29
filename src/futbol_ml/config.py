"""Lee config.yaml y fija las rutas del proyecto."""
import os
import random
from pathlib import Path

import numpy as np
import yaml

RAIZ = Path(os.environ.get("FUTBOL_ML_RAIZ", Path(__file__).resolve().parents[2]))
ARTEFACTOS = RAIZ / "artefactos"
IMAGENES = RAIZ / "docs" / "img"


def cargar_config(ruta: Path | None = None) -> dict:
    with open(ruta or RAIZ / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def fijar_semilla(semilla: int) -> None:
    import torch

    random.seed(semilla)
    np.random.seed(semilla)
    torch.manual_seed(semilla)
