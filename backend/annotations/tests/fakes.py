from dataclasses import dataclass, field
from types import SimpleNamespace

from pydantic import BaseModel


@dataclass
class FakeModels:
    responses: list
    calls: list = field(default_factory=list)

    def generate_content(self, **kwargs: object) -> object:
        self.calls.append(kwargs)
        outcome = self.responses.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def fake_client(*responses: object) -> tuple[SimpleNamespace, FakeModels]:
    models = FakeModels(list(responses))
    return SimpleNamespace(models=models), models


def answered(result: BaseModel) -> SimpleNamespace:
    return SimpleNamespace(text=result.model_dump_json())
