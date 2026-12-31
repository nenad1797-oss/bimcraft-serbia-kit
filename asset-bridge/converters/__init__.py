"""Swappable converter registry for bimcraft-serbia-kit asset-bridge.

To swap or add a converter later, drop a new module implementing Converter
and add an instance to CONVERTERS in priority order.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from .base import ConversionResult, Converter
from .ifcconvert import IfcConvertAdapter
from .rvtio import RvtIOConverter
from .trimesh_conv import TrimeshConverter

CONVERTERS: List[Converter] = [
    RvtIOConverter(),
    TrimeshConverter(),
    IfcConvertAdapter(),
]


def get_available_converter(ext: str) -> Optional[Converter]:
    norm = ext.lower().lstrip(".")
    for conv in CONVERTERS:
        if norm in conv.supported_inputs and conv.is_available():
            return conv
    return None


def list_converters() -> List[Dict[str, object]]:
    return [
        {
            "name": c.name,
            "supported_inputs": list(c.supported_inputs),
            "output_format": c.output_format,
            "available": c.is_available(),
            "license_note": c.license_note,
        }
        for c in CONVERTERS
    ]


__all__ = ["CONVERTERS", "ConversionResult", "Converter", "get_available_converter", "list_converters"]
