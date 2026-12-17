"""Kiểu tham số tool (schema cho Agents SDK)."""
from typing import Annotated, Literal

from pydantic import Field

ProjectKey = Literal["ALPHA", "BETA", "GAMMA"]
SprintId = Annotated[int, Field(gt=0)]
