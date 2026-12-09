from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.schemas.common import NO_NUL

QuestionIn = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500, pattern=NO_NUL)
]


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: QuestionIn


class AskOut(BaseModel):
    answer: str
