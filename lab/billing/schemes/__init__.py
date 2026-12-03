"""Pricing schemes, looked up by the name a plan charge gives."""

from collections.abc import Callable
from decimal import Decimal
from importlib import import_module

from billing.plans import Tier

Rate = Callable[[int, list[Tier]], Decimal]
_REGISTRY: dict[str, Rate] = {}
_MODULES = ("flat", "graduated", "volume")


class UnknownScheme(LookupError):
    pass


def scheme(name: str) -> Callable[[Rate], Rate]:
    def add(fn: Rate) -> Rate:
        _REGISTRY[name] = fn
        return fn

    return add


def lookup(name: str) -> Rate:
    for mod in _MODULES:
        import_module(f"{__name__}.{mod}")
    try:
        return _REGISTRY[name]
    except KeyError:
        raise UnknownScheme(name) from None
