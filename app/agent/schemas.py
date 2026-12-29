"""Kiểu tham số tool (schema cho Agents SDK)."""
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

ProjectKey = Literal["ALPHA", "BETA", "GAMMA"]
SprintId = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]
ISSUE_KEY_PATTERN = r"^(ALPHA|BETA|GAMMA)-[1-9][0-9]{0,15}$"
IssueKey = Annotated[str, StringConstraints(pattern=ISSUE_KEY_PATTERN)]
