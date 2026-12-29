from fastapi import FastAPI
from model import FIELDS, train
from pydantic import BaseModel, ConfigDict, Field
from xgboost import DMatrix

app = FastAPI(title="FinGuard • scoring synthétique")
model, report = train()
version = "xgb-sim-42"


class Features(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    ratio: float = Field(gt=0)
    velocity: int = Field(ge=0)
    cases: int = Field(ge=0)
    device: int = Field(ge=0, le=1)


@app.get("/health")
def health():
    return {"version": version, "simulation": True, **report}


@app.post("/predict")
def predict(data: Features):
    row = [getattr(data, key) for key in FIELDS]
    shap = model.get_booster().predict(DMatrix([row]), pred_contribs=True)[0]
    return {
        "contributions": dict(zip(FIELDS, map(float, shap[:-1]))),
        "base": float(shap[-1]),
        "risk": float(model.predict_proba([row])[0, 1]),
        "version": version,
    }


@app.post("/candidate/{seed}")
def candidate(seed: int):
    """Only accessible inside Compose. Never replace the active model automatically."""
    import json
    from pathlib import Path

    if not 10000 <= seed <= 99999999:
        from fastapi import HTTPException

        raise HTTPException(422, "Seed out of range")
    new, metrics = train(seed)
    path = Path("/tmp") / "candidates"
    path.mkdir(exist_ok=True)
    new.save_model(path / f"{seed}.json")
    results = {
        "seed": seed,
        "baseline": report,
        "candidate": metrics,
        "eligible": metrics["average_precision"] > report["average_precision"]
        and metrics["recall"] >= report["recall"]
        and metrics["precision"] >= report["precision"],
    }
    (path / f"{seed}.metrics.json").write_text(json.dumps(results))
    return results
