"""Check that TreeSHAP reconstructs the model's logistic output."""

from math import exp

from main import Features, health, predict

scores = []
for cases in (0, 4):
    pred = predict(Features(ratio=100, velocity=2, cases=cases, device=0))
    raw = pred["base"] + sum(pred["contributions"].values())
    assert abs(pred["risk"] - 1 / (1 + exp(-raw))) < 1e-5
    scores.append(pred["risk"])
assert scores[0] < scores[1]
print("PASS SHAP", health())
