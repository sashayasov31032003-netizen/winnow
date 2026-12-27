"""CSV: универсальный обмен данными.

Метаданные переменных пишутся комментариями в начале файла. Формально это
расширение CSV, но большинство инструментов (Excel, LibreOffice, pandas,
R read.csv) спокойно пропускают строки, начинающиеся с "#", поэтому файл
остаётся совместимым.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections import OrderedDict
from pathlib import Path
from typing import Any

import pandas as pd

from winnow.core.dataset import Dataset
from winnow.core.variable import Measure, MissingSpec, Variable, VarType

META_PREFIX = "# winnow-variable: "
_NUMERIC_TEXT = re.compile(r"^[+-]?\d+(?:[.,]\d+)?(?:[eE][+-]?\d+)?$")


def _read_text(path: Path) -> str:
    """Читает CSV в UTF-8, а при необходимости — в Windows-кириллице.

    Excel в русской локали нередко сохраняет CSV в cp1251. Это не должно
    превращать загрузку в ошибку кодировки.
    """
    for encoding in ("utf-8-sig", "cp1251", "cp1252"):
        try:
            text = path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
        # Бинарный мусор (например, повреждённый файл) не должен
        # превращаться в «успешно загруженную» таблицу через cp1252.
        if "\x00" in text:
            continue
        return text
    raise ValueError("Не удалось определить кодировку CSV-файла")


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    return isinstance(value, str) and not value.strip()


def _coerce_numeric_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Возвращает числовым столбцам их тип при десятичной запятой.

    pandas по умолчанию читает «100,5» как строку. Мы разбираем такие
    столбцы сами, но только если все значения столбца — числа одного формата.
    Столбец, где смешаны число, текст или разные разделители, остаётся
    строковым: иначе программа молча превратит ошибку ввода в число.
    """
    for name in frame.columns:
        series = frame[name]
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue
        texts = [str(value).strip() for value in series.tolist() if not _is_missing(value)]
        if not texts:
            continue
        styles: set[str] = set()
        if not all(_NUMERIC_TEXT.fullmatch(text) for text in texts):
            continue
        for text in texts:
            if "," in text:
                styles.add("comma")
            elif "." in text:
                styles.add("dot")
        # «1,5» и «1.5» в одном столбце — разные представления. Не угадываем.
        if len(styles) > 1:
            continue
        decimal = "comma" if "comma" in styles else "dot"
        prepared = series.map(
            lambda value: (
                pd.NA
                if _is_missing(value)
                else str(value).strip().replace(",", ".")
                if decimal == "comma"
                else str(value).strip()
            )
        )
        frame[name] = pd.to_numeric(prepared, errors="coerce")
    return frame


def _variable_to_meta(variable: Variable) -> dict[str, Any]:
    return {
        "name": variable.name,
        "label": variable.label,
        "measure": variable.measure.value,
        "var_type": variable.var_type.value,
        "decimals": variable.decimals,
        "parse_note": variable.parse_note,
        "value_labels": {str(k): v for k, v in variable.value_labels.items()},
        "missing": {
            "discrete": sorted(variable.missing.discrete),
            "lo": variable.missing.lo,
            "hi": variable.missing.hi,
        },
    }


def _meta_to_variable(meta: dict[str, Any]) -> Variable:
    labels: dict[Any, str] = {}
    for key, label in (meta.get("value_labels") or {}).items():
        try:
            numeric = float(key)
            labels[int(numeric) if numeric.is_integer() else numeric] = label
        except (TypeError, ValueError):
            labels[key] = label
    missing = meta.get("missing") or {}
    return Variable(
        name=meta["name"],
        label=meta.get("label", ""),
        measure=Measure(meta.get("measure", "scale")),
        var_type=VarType(meta.get("var_type", "numeric")),
        decimals=int(meta.get("decimals", 2)),
        parse_note=str(meta.get("parse_note", "")),
        value_labels=labels,
        missing=MissingSpec(
            discrete={float(v) for v in missing.get("discrete") or []},
            lo=missing.get("lo"),
            hi=missing.get("hi"),
        ),
    )


def write_csv(dataset: Dataset, path: str | Path, delimiter: str = ",") -> Path:
    path = Path(path)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        for name in dataset.names():
            meta = _variable_to_meta(dataset.var(name))
            handle.write(META_PREFIX + json.dumps(meta, ensure_ascii=False) + "\n")
        dataset.frame.to_csv(handle, sep=delimiter, index=False)
    return path


def mixed_column_notes(frame: pd.DataFrame) -> dict[str, str]:
    """Находит столбцы, где смешаны числа и текст или десятичные разделители."""
    notes: dict[str, str] = {}
    for name in frame.columns:
        series = frame[name]
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue
        texts = [str(value).strip() for value in series.tolist() if not _is_missing(value)]
        if not texts:
            continue
        numeric = [bool(_NUMERIC_TEXT.fullmatch(text)) for text in texts]
        if any(numeric) and not all(numeric):
            notes[name] = "В столбце смешаны числа и текст; тип установлен как строковый."
        elif all(numeric):
            styles = {
                "comma" if "," in text else "dot" if "." in text else "integer"
                for text in texts
            }
            styles.discard("integer")
            if len(styles) > 1:
                notes[name] = "В столбце смешаны десятичные разделители (точка и запятая); тип установлен как строковый."
    return notes


def read_csv(path: str | Path, delimiter: str | None = None) -> Dataset:
    path = Path(path)
    text = _read_text(path)
    lines = text.splitlines()
    metadata: list[dict[str, Any]] = []
    skip = 0
    for line in lines:
        if line.startswith(META_PREFIX):
            metadata.append(json.loads(line[len(META_PREFIX):]))
            skip += 1
        elif line.startswith("#"):
            skip += 1
        else:
            break

    if delimiter is None:
        # Разделитель определяется по первой строке данных, а не по расширению:
        # файлы .csv с точкой с запятой - обычное дело в русской локали.
        sample = lines[skip] if skip < len(lines) else ""
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = ","
        if not sample:
            delimiter = ","

    frame = pd.read_csv(io.StringIO(text), sep=delimiter, skiprows=skip)
    frame = _coerce_numeric_columns(frame.reset_index(drop=True))

    variables: OrderedDict[str, Variable] = OrderedDict()
    for meta in metadata:
        if meta.get("name") in frame.columns:
            variables[meta["name"]] = _meta_to_variable(meta)
    dataset = Dataset(frame=frame, variables=variables, name=path.stem)
    for name, note in mixed_column_notes(frame).items():
        dataset.var(name).parse_note = note
    return dataset


__all__ = ["META_PREFIX", "mixed_column_notes", "read_csv", "write_csv"]
