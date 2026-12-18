from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, computed_field

from app.utils.signed_urls import sign_optional


class ProductImageCreateRequest(BaseModel):
    # Intentional user regeneration: bypass the completed-result cache.
    force: bool = False


class ProductImageGenerationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    item_id: UUID
    user_id: UUID
    status: str
    photography_style: str
    source_hash: str
    bg_provider: str | None = None
    bg_model: str | None = None
    generation_provider: str
    generation_model: str
    prompt_version: str
    generated_image_path: str | None = None
    input_width: int | None = None
    input_height: int | None = None
    output_width: int | None = None
    output_height: int | None = None
    estimated_cost_inr: float | None = None
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None
    # Set only on the create response when an existing generation was reused
    # instead of placing a new paid call.
    reused: bool = False

    @computed_field
    @property
    def generated_image_url(self) -> str | None:
        return sign_optional(self.generated_image_path)
