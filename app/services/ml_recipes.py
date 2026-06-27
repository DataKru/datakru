"""Sklearn recipe definitions from config/ml_recipes.yaml."""

from __future__ import annotations

import importlib
from typing import Any, Dict, List, Tuple

from app.utils.config_loader import ConfigLoader


def _import_estimator(dotted: str):
    module_name, _, class_name = dotted.rpartition(".")
    if not module_name:
        raise ValueError(f"Invalid estimator path: {dotted}")
    module = importlib.import_module(module_name)
    return getattr(module, class_name)


def list_recipe_names() -> List[str]:
    cfg = ConfigLoader().load_config("ml_recipes")
    recipes = cfg.get("ml_recipes") or {}
    return sorted(recipes.keys())


def get_recipe(name: str) -> Dict[str, Any]:
    cfg = ConfigLoader().load_config("ml_recipes")
    recipes = cfg.get("ml_recipes") or {}
    if name not in recipes:
        raise ValueError(f"Unknown recipe: {name}. Available: {', '.join(sorted(recipes.keys()))}")
    entry = recipes[name]
    estimator_cls = _import_estimator(entry["estimator"])
    params = dict(entry.get("params") or {})
    task = entry.get("task", "classification")
    return {"name": name, "estimator_cls": estimator_cls, "params": params, "task": task}


def resolve_task_for_target(y, recipe_task: str) -> str:
    if recipe_task == "regression":
        return "regression"
    unique = y.nunique()
    if unique <= 20:
        return "classification"
    return "regression"


def build_estimator(recipe_name: str, task: str):
    recipe = get_recipe(recipe_name)
    if recipe["task"] == "regression" or task == "regression":
        if recipe["task"] == "classification" and recipe_name.endswith("_regressor") is False:
            raise ValueError(
                f"Recipe {recipe_name} is classification-only; use random_forest_regressor for regression targets"
            )
    return recipe["estimator_cls"](**recipe["params"]), recipe["name"], task
