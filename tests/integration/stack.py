from dataclasses import dataclass
from pathlib import Path


@dataclass
class Stack:
    d_url: str
    m1_url: str
    m2_url: str
    m3_url: str
    log_dir: Path
