from pydantic import BaseModel, ConfigDict, Field


class Telemetry(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)

    temperature: float = Field(ge=-50, le=100)
    humidity: float = Field(ge=0, le=100)
