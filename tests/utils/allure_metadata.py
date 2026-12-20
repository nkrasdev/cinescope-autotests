"""Adapt collected pytest items to Allure before any service or browser fixture runs."""

import allure
import pytest
from allure_commons.types import LabelType
from allure_pytest.utils import allure_description, allure_label, allure_name, allure_title

SUITES = {"api": "API", "ui": "UI", "unit": "Unit"}


def label_suites(item: pytest.Item, layer: str) -> None:
    features = allure_label(item, LabelType.FEATURE)
    item.add_marker(allure.parent_suite("Cinescope"))
    item.add_marker(allure.suite(SUITES[layer]))
    item.add_marker(allure.sub_suite(features[0] if features else item.path.stem.removeprefix("test_")))


def check_scenario_details(items: list[pytest.Item]) -> None:
    """Render the real parameter values before --setup-plan replaces fixture values with None."""
    seen: dict[tuple[str, str, str], str] = {}
    errors = []
    for item in items:
        if item.get_closest_marker("unit"):
            continue
        callspec = getattr(item, "callspec", None)
        params = callspec.params if callspec else {}
        title = allure_name(item, params, callspec.id if callspec else None)
        description = allure_description(item) or ""
        if not allure_title(item) or not title.strip() or "{" in title or "}" in title:
            errors.append(f"{item.nodeid} — укажите заголовок и проверьте параметры в нём")
        if not description.strip() or "\n" in description or "Шаги:" in description:
            errors.append(f"{item.nodeid} — опишите ожидаемый результат одним абзацем без списка шагов")
        for label in (LabelType.FEATURE, LabelType.STORY, LabelType.SEVERITY):
            if not any(allure_label(item, label)):
                errors.append(f"{item.nodeid} — пропущено поле {label}")

        suite = allure_label(item, LabelType.SUITE)[0]
        key = (suite, params.get("browser_name", ""), title)
        if key in seen:
            errors.append(f"Заголовок «{title}» повторяется в {seen[key]} и {item.nodeid}")
        seen[key] = item.nodeid

    if errors:
        raise pytest.UsageError("\n".join(errors))
