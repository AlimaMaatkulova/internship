"""Задача №10: модель для каждой ниши, оценка 0–100, топ-5 и метрики.

Модель — пуассоновская регрессия: предсказывает, сколько заведений ниши
«обычно» бывает в квадрате с таким населением, транспортом и окружением.
gap = ожидаемое − реальное: чем больше, тем свободнее ниша.

Читает data/processed/cells_features.gpkg,
пишет data/processed/scores.csv и data/processed/model_report.json.
Запуск: python pipeline/03_model.py
"""
import json

import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from config import BASE, MIN_POPULATION, NICHES, PROCESSED, REDUCED


def fit_niche(cells: pd.DataFrame, niche: str, base=BASE, alpha=1.0) -> tuple[pd.DataFrame, dict]:
    """cells: только квадраты, где 300 жителей и больше."""
    # Важно: число заведений самой ниши в признаки НЕ берём, иначе модель увидит ответ.
    X = cells[base + [n for n in NICHES if n != niche]]
    y = cells[niche]
    # Блоки 2 × 2 км: соседние квадраты не попадают и в обучение, и в проверку
    groups = (cells["col"] // 4).astype(str) + "_" + (cells["row"] // 4).astype(str)

    expected = np.zeros(len(cells))
    baseline = np.zeros(len(cells))
    for train, test in GroupKFold(n_splits=5).split(X, y, groups):
        model = make_pipeline(FunctionTransformer(np.log1p), StandardScaler(),
                              PoissonRegressor(alpha=alpha, max_iter=1000))
        model.fit(X.iloc[train], y.iloc[train])
        expected[test] = model.predict(X.iloc[test])
        baseline[test] = y.iloc[train].mean()

    out = cells[["id", "col", "row"]].copy()
    out["expected"] = expected
    out["actual"] = y
    out["gap"] = out["expected"] - out["actual"]
    out["score"] = (out["gap"].rank(pct=True) * 100).round().astype(int)
    metrics = {"mae_model": round(mean_absolute_error(y, expected), 3),
               "mae_baseline": round(mean_absolute_error(y, baseline), 3)}
    return out, metrics


def top5(scored: pd.DataFrame) -> list[str]:
    """Лучшие места со свободной нишей, без соседних квадратов."""
    chosen = []
    for c in scored[scored["gap"] > 0].sort_values("gap", ascending=False).itertuples():
        if all(max(abs(c.col - p.col), abs(c.row - p.row)) > 1 for p in chosen):
            chosen.append(c)
        if len(chosen) == 5:
            break
    return [c.id for c in chosen]


def best_fit(cells: pd.DataFrame, niche: str) -> tuple[pd.DataFrame, dict, dict]:
    """Основной вариант из описания; если он хуже среднего — пробуем запасные (раздел 7)."""
    scored, metrics = fit_niche(cells, niche)
    setup = {"features": "BASE", "alpha": 1.0}
    if metrics["mae_model"] < metrics["mae_baseline"]:
        return scored, metrics, setup
    print(f"   {niche}: модель не лучше среднего, пробую другие alpha и меньше признаков")
    for base_name, base in (("BASE", BASE), ("REDUCED", REDUCED)):
        for alpha in (0.1, 1.0, 10.0):
            s, m = fit_niche(cells, niche, base, alpha)
            if m["mae_model"] < metrics["mae_model"]:
                scored, metrics, setup = s, m, {"features": base_name, "alpha": alpha}
    return scored, metrics, setup


if __name__ == "__main__":
    grid = gpd.read_file(PROCESSED / "cells_features.gpkg")
    cells = grid[grid["population"] >= MIN_POPULATION].reset_index(drop=True)
    print(f"→ обучаем на {len(cells)} квадратах (≥{MIN_POPULATION} жителей)")

    result = grid[["id"]].copy()
    report = {}
    in_area = set(grid.loc[grid["area_part"].notna(), "id"])
    print(f"→ оценку и топ-5 считаем по району: {len(in_area & set(cells['id']))} квадратов")
    for niche in NICHES:
        scored, metrics, setup = best_fit(cells, niche)  # учим и проверяем на всём городе
        # Дальше только район: оценка 0–100 = место квадрата по gap среди квадратов района
        scored = scored[scored["id"].isin(in_area)].copy()
        scored["score"] = (scored["gap"].rank(pct=True) * 100).round().astype(int)
        setup["mae_area"] = round(float((scored["expected"] - scored["actual"]).abs().mean()), 3)
        ranks = {cid: i + 1 for i, cid in enumerate(top5(scored))}
        scored["rank"] = scored["id"].map(ranks)
        scored = scored.set_index("id")
        for col in ("expected", "gap", "score", "rank"):
            result[f"{niche}_{col}"] = result["id"].map(scored[col])
        better = "лучше" if metrics["mae_model"] < metrics["mae_baseline"] else "НЕ лучше"
        print(f"   {niche}: MAE модели {metrics['mae_model']} vs среднего {metrics['mae_baseline']} "
              f"({better}), топ-5: {list(ranks)}")
        report[niche] = {**metrics, **setup, "top5": list(ranks)}

    result.to_csv(PROCESSED / "scores.csv", index=False)
    (PROCESSED / "model_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Готово -> {PROCESSED / 'scores.csv'}")
