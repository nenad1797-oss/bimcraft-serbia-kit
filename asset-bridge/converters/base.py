"""Abstract interface for swappable free CLI BIM/3D converters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple


@dataclass
class ConversionResult:
    ok: bool
    converter_name: str
    output_path: Path | None = None
    output_format: str = ""
    message: str = ""


class Converter(ABC):
    name: str = "base"
    supported_inputs: Tuple[str, ...] = ()
    output_format: str = ""
    license_note: str = ""

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the converter binary is installed and callable."""

    @abstractmethod
    def convert(self, src_path: Path, out_dir: Path) -> ConversionResult:
        """Convert src_path into out_dir and return ConversionResult."""
