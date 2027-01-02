"""Texts by tag, each module found by its name."""
import importlib


def of(tag):
    return importlib.import_module("tongues.by_tag." + tag).HELLO


def near(tag):
    return importlib.import_module(f".{tag}", f"{__name__}").HELLO
