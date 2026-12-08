"""HTML-отчёт по волнам исследования.

Отчёт собирается из уже посчитанного TrendReport: здесь нет статистики, только
безопасное форматирование. Так отчёт и интерфейс не расходятся в числах.
"""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from typing import Any


def _num(value: Any, digits: int = 2) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return f"{number:.{digits}f}".replace(".", ",")


def _p(value: Any) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if number < 0.001:
        return "< 0,001"
    return f"{number:.3f}".replace(".", ",")


def _value(row: dict[str, Any], comparison: dict[str, Any], key: str) -> str:
    value = comparison.get(key)
    if row["kind"] == "numeric":
        return _num(value)
    category = comparison.get("max_category") or "—"
    return f"«{escape(str(category))}»: {_num(float(value or 0) * 100, 1)} %"


def _change(row: dict[str, Any], comparison: dict[str, Any]) -> str:
    change = comparison.get("change")
    if change is None:
        return "—"
    if row["kind"] == "numeric":
        percent = comparison.get("percent")
        text = f"{float(change):+.2f}".replace(".", ",")
        if percent is not None:
            text += f" ({float(percent):+.1f} %)".replace(".", ",")
        return text
    number = f"{float(change):+.1f}".replace(".", ",")
    return f"{number} п.п."


def _status(row: dict[str, Any], comparison: dict[str, Any]) -> tuple[str, str]:
    if comparison.get("significant"):
        if (comparison.get("change") or 0) > 0:
            return "up", "рост"
        return "down", "снижение"
    return "stable", "стабильно"


def _q(value: Any) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if number < 0.001:
        return "q < 0,001"
    return f"q = {number:.3f}".replace(".", ",")


def _table_rows(report: dict[str, Any]) -> str:
    parts: list[str] = []
    for row in report["variables"]:
        baseline = row["comparisons"]["baseline"]
        previous = row["comparisons"]["previous"]
        warning = f'<div class="warn">{escape(row["warning"])}</div>' if row.get("warning") else ""
        status_key, status_label = _status(row, baseline)
        parts.append(
            "<tr>"
            f"<td><strong>{escape(row['display'])}</strong>"
            f"<small>{'количественная' if row['kind'] == 'numeric' else 'категориальная'}</small>{warning}</td>"
            f"<td>{_value(row, baseline, 'base_value')}</td>"
            f"<td>{_value(row, previous, 'base_value')}</td>"
            f"<td>{_value(row, baseline, 'current_value')}</td>"
            f"<td>{_change(row, baseline)}<small>{_q(baseline.get('q'))}</small></td>"
            f"<td>{_change(row, previous)}<small>{_q(previous.get('q'))}</small></td>"
            f"<td><span class=\"status {status_key}\">{status_label}</span>"
            f"<small>{escape(row['conclusion']['text'])}</small></td>"
            "</tr>"
        )
    return "".join(parts)


def render_study_report(study_name: str, report: dict[str, Any], generated_at: datetime | None = None) -> str:
    """Возвращает самостоятельный HTML-файл отчёта."""
    now = generated_at or datetime.now(timezone.utc)
    summary = report["summary"]
    waves = report["waves"]
    wave_text = " → ".join(
        f"{escape(str(wave['label']))} ({wave['n_cases']} чел.)" for wave in waves
    )
    changed_rows = [row for row in report["variables"] if row["comparisons"]["baseline"]["significant"]]
    highlights = "".join(
        f"<li><strong>{escape(row['display'])}</strong>: {escape(row['conclusion']['text'])}</li>"
        for row in sorted(changed_rows, key=lambda item: item["comparisons"]["baseline"].get("q") or 1.0)[:6]
    )
    if not highlights:
        highlights = "<li>Статистически значимых изменений к базовой волне нет.</li>"

    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(study_name)} — отчёт по волнам</title>
<style>
  :root {{ color-scheme: light; --ink:#17202b; --muted:#667085; --line:#e4e7ec; --accent:#3b5bdb; --soft:#f5f7fb; --good:#087443; --bad:#b42318; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:#eef1f6; color:var(--ink); font:14px/1.5 Inter,"Segoe UI",system-ui,sans-serif; }}
  main {{ max-width:1100px; margin:28px auto; background:#fff; border:1px solid var(--line); border-radius:16px; padding:34px; }}
  h1 {{ margin:0 0 6px; font-size:30px; letter-spacing:-.03em; }}
  h2 {{ margin:28px 0 10px; font-size:18px; }}
  .muted {{ color:var(--muted); }}
  .waves {{ color:var(--muted); margin:12px 0 20px; }}
  .cards {{ display:grid; grid-template-columns:repeat(5,1fr); gap:10px; margin:20px 0; }}
  .card {{ border:1px solid var(--line); border-radius:10px; padding:12px 14px; background:var(--soft); }}
  .card span {{ display:block; color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.06em; }}
  .card strong {{ display:block; font-size:24px; margin-top:2px; }}
  ul {{ margin:8px 0; padding-left:20px; }}
  li {{ margin:5px 0; }}
  table {{ width:100%; border-collapse:collapse; margin-top:10px; font-size:12px; }}
  th,td {{ border-bottom:1px solid var(--line); padding:9px 8px; text-align:left; vertical-align:top; }}
  th {{ background:var(--soft); color:var(--muted); font-size:10px; text-transform:uppercase; letter-spacing:.05em; }}
  td small, td .warn {{ display:block; color:var(--muted); font-size:10px; margin-top:2px; }}
  td .warn {{ color:var(--bad); }}
  .status {{ display:inline-block; padding:2px 7px; border-radius:99px; font-size:11px; font-weight:650; }}
  .status.up {{ color:var(--good); background:#e8f6ee; }}
  .status.down {{ color:var(--bad); background:#fef0ef; }}
  .status.stable {{ color:var(--muted); background:var(--soft); }}
  footer {{ margin-top:28px; padding-top:14px; border-top:1px solid var(--line); color:var(--muted); font-size:11px; }}
  @media (max-width:800px) {{ main {{ margin:0; border-radius:0; padding:18px; }} .cards {{ grid-template-columns:1fr 1fr; }} table {{ font-size:11px; }} }}
  @media print {{ body {{ background:#fff; }} main {{ border:0; margin:0; padding:0; }} }}
</style>
</head>
<body>
<main>
  <div class="muted">WINNOW · МОНИТОРИНГ ИССЛЕДОВАНИЯ</div>
  <h1>{escape(study_name)}</h1>
  <div class="waves">{wave_text}</div>

  <div class="cards">
    <div class="card"><span>Волн</span><strong>{summary['n_waves']}</strong></div>
    <div class="card"><span>Переменных</span><strong>{summary['compared_variables']}</strong></div>
    <div class="card"><span>Выросло</span><strong>{summary.get('increased', 0)}</strong></div>
    <div class="card"><span>Снизилось</span><strong>{summary.get('decreased', 0)}</strong></div>
    <div class="card"><span>Без изменений</span><strong>{summary.get('unchanged', summary['stable'])}</strong></div>
  </div>

  <h2>Главное</h2>
  <ul>{highlights}</ul>

  <h2>Сравнение волн</h2>
  <table>
    <thead><tr><th>Переменная</th><th>Базовая</th><th>Прошлая</th><th>Текущая</th><th>К базовой</th><th>К прошлой</th><th>Вывод</th></tr></thead>
    <tbody>{_table_rows(report)}</tbody>
  </table>

  <h2>Методология</h2>
  <ul>
    <li>{escape(str(report['methodology'].get('numeric', '')))}</li>
    <li>{escape(str(report['methodology'].get('categorical', '')))}</li>
    <li>Множественные сравнения: {escape(str(report['methodology'].get('multiple_testing', '')))}.</li>
    <li>Волны — независимые выборки; отчёт описывает динамику, а не причинный эффект.</li>
  </ul>
  {f"<p class=\"muted\">Пропущено: {escape('; '.join(summary.get('skipped', [])))}</p>" if summary.get('skipped') else ""}
  <footer>Сформировано {now.strftime('%d.%m.%Y %H:%M')} UTC · Winnow</footer>
</main>
</body>
</html>
"""


__all__ = ["render_study_report"]
