"""Задача №10: модель для каждой ниши, оценка 0–100, топ-5 и метрики.

Модель — среднее пуассоновской регрессии и леса деревьев: предсказывает, сколько заведений
ниши «обычно» бывает в квадрате с таким населением, транспортом и окружением.
gap = ожидаемое − реальное по окрестности: свой квадрат + NEAR_WEIGHT × 8 соседних.
Чем больше gap, тем свободнее ниша.

Читает data/processed/cells_features.gpkg,
пишет data/processed/scores.csv и data/processed/model_report.json.
Запуск: python pipeline/03_model.py
"""
import json

import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import d2_tweedie_score, mean_absolute_error
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from config import (ALPHA, BASE, CROWDED_GAP, MIN_POPULATION, MIN_EXPECTED_TOP, N_SPLITS, NEAR_GAP_CAP,
                    NEAR_WEIGHT, NICHES, PROCESSED)


def make_models() -> list:
    """Регрессия ловит общую зависимость, деревья — сочетания признаков. Ошибаются они по-разному,
    поэтому среднее двух прогнозов точнее каждого из них."""
    return [
        make_pipeline(FunctionTransformer(np.log1p), StandardScaler(), PoissonRegressor(alpha=ALPHA, max_iter=3000)),
        ExtraTreesRegressor(200, min_samples_leaf=4, max_features=0.5, n_jobs=4, random_state=0),
    ]


def city_splits(cells: pd.DataFrame, seed: int) -> list:
    """5 частей из блоков 2 × 2 км: соседние квадраты блока не попадают и в обучение, и в проверку.
    У каждого seed сетка блоков сдвинута."""
    dx, dy = seed % 4, seed // 4 % 4
    groups = ((cells["col"] + dx) // 4).astype(str) + "_" + ((cells["row"] + dy) // 4).astype(str)
    return list(GroupKFold(n_splits=5, shuffle=True, random_state=seed).split(cells, groups=groups))


def fit_niche(cells: pd.DataFrame, niche: str, seeds=range(N_SPLITS),
              rest: pd.DataFrame | None = None) -> tuple[pd.DataFrame, dict]:
    """cells: только квадраты, где 300 жителей и больше.
    Каждый квадрат оценивают только модели, которые его при обучении не видели.
    rest: квадраты, на которых не учимся (мало жителей). Для них ожидаемое — среднее всех моделей:
    оно нужно, чтобы учесть их как соседей. Метрики считаем только по cells."""
    # Важно: число заведений самой ниши в признаки НЕ берём, иначе модель увидит ответ.
    features = BASE + [n for n in NICHES if n != niche]
    X = cells[features]
    y = cells[niche]
    expected = np.zeros(len(cells))
    baseline = np.zeros(len(cells))
    rest_expected = np.zeros(0 if rest is None else len(rest))
    for seed in seeds:
        splits = city_splits(cells, seed)
        for train, test in splits:
            models = [m.fit(X.iloc[train], y.iloc[train]) for m in make_models()]
            expected[test] += np.mean([m.predict(X.iloc[test]) for m in models], axis=0) / len(seeds)
            baseline[test] += y.iloc[train].mean() / len(seeds)
            if rest is not None:
                rest_expected += (np.mean([m.predict(rest[features]) for m in models], axis=0)
                                  / (len(seeds) * len(splits)))
    expected = np.maximum(expected, 0.001)

    out = cells[["id", "col", "row"]].copy()
    out["expected"] = expected
    out["actual"] = y
    out["gap"] = out["expected"] - out["actual"]
    if rest is not None:
        out["rated"] = True
        extra = rest[["id", "col", "row"]].assign(expected=np.maximum(rest_expected, 0.0),
                                                  actual=rest[niche], rated=False)
        extra["gap"] = extra["expected"] - extra["actual"]
        out = pd.concat([out, extra], ignore_index=True)
    metrics = {"mae_model": round(mean_absolute_error(y, expected), 3),
               "mae_baseline": round(mean_absolute_error(y, baseline), 3),
               # Доля объяснённых различий (0 = не лучше среднего, 1 = идеально). Модели сравниваем по ней:
               # по MAE при таком числе нулей выигрывает бесполезный прогноз «везде 0».
               "d2": round(d2_tweedie_score(y, expected, power=1), 3)}
    return out, metrics


def add_neighborhood(scored: pd.DataFrame, weight: float = NEAR_WEIGHT, cap: float = NEAR_GAP_CAP) -> pd.DataFrame:
    """Свободная ниша по окрестности, а не по одному квадрату: аптека через дорогу —
    тоже конкурент, даже если она в соседнем квадрате.
    actual_near, expected_near — сколько есть и сколько обычно в 8 соседних квадратах
    (кого нет в сетке, считаем нулём). Ожидаемое соседа выше реального не больше чем на cap
    (см. NEAR_GAP_CAP), поэтому на сайте показываем ровно те числа, что вошли в оценку.
    gap_cell — по одному квадрату, gap — свой квадрат + weight × соседи."""
    cr = list(zip(scored["col"], scored["row"]))
    act = dict(zip(cr, scored["actual"]))
    exp = dict(zip(cr, np.minimum(scored["expected"], scored["actual"] + cap)))
    around = [(dc, dr) for dc in (-1, 0, 1) for dr in (-1, 0, 1) if dc or dr]

    def near(values: dict) -> np.ndarray:
        return np.array([sum(values.get((c + dc, r + dr), 0) for dc, dr in around) for c, r in cr])

    scored = scored.copy()
    scored["expected_near"] = near(exp)
    scored["actual_near"] = near(act)
    scored["gap_cell"] = scored["expected"] - scored["actual"]
    scored["gap"] = scored["gap_cell"] + weight * (scored["expected_near"] - scored["actual_near"])
    return scored


def score_jumps(scored: pd.DataFrame, jump: int = 50) -> float:
    """Доля пар соседних квадратов, у которых оценки различаются на jump и больше."""
    score = dict(zip(zip(scored["col"], scored["row"]), scored["score"]))
    diffs = [abs(s - score[(c + dc, r + dr)]) for (c, r), s in score.items()
             for dc, dr in ((1, 0), (0, 1), (1, 1), (1, -1)) if (c + dc, r + dr) in score]
    return round(float(np.mean(np.array(diffs) >= jump)), 3) if diffs else 0.0


def top5(scored: pd.DataFrame) -> list[str]:
    """Лучшие места со свободной нишей, без соседних квадратов. Сам квадрат тоже должен быть свободен и со своим спросом:
    иначе в топ попадает пустырь, которому высокую оценку дали только соседи."""
    ok = (scored["gap"] > 0) & (scored["gap_cell"] > 0) & (scored["expected"] >= MIN_EXPECTED_TOP)
    return spread_out(scored[ok].sort_values("gap", ascending=False))


def crowded5(scored: pd.DataFrame) -> list[str]:
    """Обратный список: где заведений заметно больше, чем обычно бывает в похожих местах."""
    return spread_out(scored[scored["gap"] <= -CROWDED_GAP].sort_values("gap"))


def spread_out(ordered: pd.DataFrame) -> list[str]:
    chosen = []
    for c in ordered.itertuples():
        if all(max(abs(c.col - p.col), abs(c.row - p.row)) > 1 for p in chosen):
            chosen.append(c)
        if len(chosen) == 5:
            break
    return [c.id for c in chosen]


if __name__ == "__main__":
    grid = gpd.read_file(PROCESSED / "cells_features.gpkg")
    cells = grid[grid["population"] >= MIN_POPULATION].reset_index(drop=True)
    rest = grid[grid["population"] < MIN_POPULATION].reset_index(drop=True)
    print(f"→ обучаем на {len(cells)} квадратах (≥{MIN_POPULATION} жителей)")

    result = grid[["id"]].copy()
    report = {}
    in_area = set(grid.loc[grid["area_part"].notna(), "id"])
    print(f"→ оценку и топ-5 считаем по району: {len(in_area & set(cells['id']))} квадратов, "
          f"gap — по окрестности (соседи с весом {NEAR_WEIGHT})")
    for niche in NICHES:
        scored, metrics = fit_niche(cells, niche, rest=rest)  # учим и проверяем на всём городе
        scored = add_neighborhood(scored)  # соседи — из всей сетки, в том числе серые квадраты
        # Дальше только район: оценка 0–100 = место квадрата по gap среди квадратов района
        scored = scored[scored["rated"] & scored["id"].isin(in_area)].copy()
        scored["score"] = (scored["gap"].rank(pct=True) * 100).round().astype(int)
        area = {"mae_area": round(mean_absolute_error(scored["actual"], scored["expected"]), 3),
                "d2_area": round(d2_tweedie_score(scored["actual"], scored["expected"], power=1), 3)}
        ranks = {cid: i + 1 for i, cid in enumerate(top5(scored))}
        scored["rank"] = scored["id"].map(ranks)
        crowded = {cid: i + 1 for i, cid in enumerate(crowded5(scored))}
        scored["crowded_rank"] = scored["id"].map(crowded)
        scored["crowded"] = (scored["gap"] <= -CROWDED_GAP).astype(int)
        area["score_jumps_50"] = score_jumps(scored)
        area["crowded_share"] = round(float(scored["crowded"].mean()), 3)
        scored = scored.set_index("id")
        for col in ("expected", "gap", "gap_cell", "expected_near", "actual_near",
                    "score", "rank", "crowded", "crowded_rank"):
            result[f"{niche}_{col}"] = result["id"].map(scored[col])
        better = "лучше" if metrics["d2"] > 0 else "НЕ лучше"
        print(f"   {niche}: MAE модели {metrics['mae_model']} vs среднего {metrics['mae_baseline']} "
              f"({better}), D² {metrics['d2']}, в микрорайонах {area['d2_area']}, топ-5: {list(ranks)}, "
              f"соседи с разницей оценок ≥50: {area['score_jumps_50']:.0%}, занято: {area['crowded_share']:.0%}")
        report[niche] = {**metrics, **area, "top5": list(ranks), "crowded5": list(crowded)}

    result.to_csv(PROCESSED / "scores.csv", index=False)
    (PROCESSED / "model_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Готово -> {PROCESSED / 'scores.csv'}")
