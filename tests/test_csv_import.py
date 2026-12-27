"""Регрессия импорта: десятичная запятая, смешанные типы и cp1251."""

from __future__ import annotations

import pathlib

import pytest

from winnow.core.variable import Measure, VarType
from winnow.data.io.registry import read_dataset
from winnow.stats.command import LinearRegressionCommand


def test_decimal_comma_is_numeric_and_scale(tmp_path: pathlib.Path):
    path = tmp_path / "comma.csv"
    path.write_text(
        "Возраст;Доход;Группа\n25;100,5;муж\n30;200,5;жен\n35;300,5;муж\n40;400,5;жен\n",
        encoding="utf-8",
    )
    dataset = read_dataset(path)
    assert dataset.var("Возраст").var_type is VarType.NUMERIC
    assert dataset.var("Доход").var_type is VarType.NUMERIC
    assert dataset.var("Доход").measure is Measure.SCALE
    assert dataset.frame["Доход"].tolist() == [100.5, 200.5, 300.5, 400.5]
    assert dataset.var("Группа").var_type is VarType.STRING


def test_mixed_numeric_and_text_column_is_string_with_note(tmp_path: pathlib.Path):
    path = tmp_path / "mixed.csv"
    path.write_text(
        "Возраст;Смешанный\n25;1\n30;abc\n35;3.5\n40;4\n",
        encoding="utf-8",
    )
    dataset = read_dataset(path)
    variable = dataset.var("Смешанный")
    assert variable.var_type is VarType.STRING
    assert variable.measure is Measure.NOMINAL
    assert "смешаны числа и текст" in variable.parse_note
    assert isinstance(variable.parse_note, str)


def test_scientific_notation_with_comma_is_numeric(tmp_path: pathlib.Path):
    path = tmp_path / "science.csv"
    path.write_text("x;group\n1,25;1\n3,84752E-05;2\n-2,5E-3;3\n", encoding="utf-8")
    dataset = read_dataset(path)
    variable = dataset.var("x")
    assert variable.var_type is VarType.NUMERIC
    assert variable.measure is Measure.SCALE
    assert variable.parse_note == ""
    assert dataset.frame["x"].notna().all()


def test_mixed_decimal_separators_are_not_silently_numeric(tmp_path: pathlib.Path):
    path = tmp_path / "separators.csv"
    path.write_text("x;group\n1,5;a\n2.5;b\n3,5;c\n", encoding="utf-8")
    dataset = read_dataset(path)
    assert dataset.var("x").var_type is VarType.STRING
    assert "десятичные разделители" in dataset.var("x").parse_note


def test_cp1251_csv_is_read(tmp_path: pathlib.Path):
    path = tmp_path / "cp1251.csv"
    path.write_bytes("Возраст;Комментарий\n25;норма\n30;выше нормы\n".encode("cp1251"))
    dataset = read_dataset(path)
    assert dataset.frame.columns.tolist() == ["Возраст", "Комментарий"]
    assert dataset.var("Возраст").var_type is VarType.NUMERIC
    assert dataset.frame["Комментарий"].tolist() == ["норма", "выше нормы"]


def test_decimal_comma_numeric_enters_regression(tmp_path: pathlib.Path):
    rows = ["y;x1;x2"]
    for i in range(20):
        rows.append(f"{1.5 + i * 0.7:.2f};{i + 1},5;{(i % 4) + 1},25")
    path = tmp_path / "regression.csv"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    dataset = read_dataset(path)
    assert dataset.var("x1").is_numeric
    result = LinearRegressionCommand(
        dataset=dataset, dependent="y", predictors=["x1", "x2"]
    ).execute()
    assert any("Сводка по модели" in table.title for table in result.tables)
