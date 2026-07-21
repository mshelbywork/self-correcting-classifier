from pydantic import BaseModel, Field, model_validator
from typing import Literal, TypedDict, Annotated, Optional
from langgraph.graph import StateGraph,START, END,add_messages
from logs.logging_config import logger_config

logger = logger_config("app")

class ClassificationSchema (BaseModel):
    category:str
    subcategory: str
    material: Optional[str] = None

class JudgementOutput (BaseModel):
    semantic_accuracy: bool
    reason: str = Field (min_length=5, max_length=200)
    confidence: float = Field (ge=0.0, le=1.0)
    error_type: Literal [
        "wrong_category",
        "wrong_subcategory",
        "ambiguous",
        "missing_information"
    ] | None = None

    @model_validator(mode='after')
    def check_error_type(self):
        if not self.semantic_accuracy and self.error_type is None:
            raise ValueError("error_type must be provided when semantic_accuracy is False")
    
        if self.semantic_accuracy and self.error_type is not None:
            raise ValueError("error_type must be None when semantic_accuracy is True")
        
        return self

class Retry_Payload (TypedDict):
    raw_input: list
    previous_output: str
    failure_reason: str
    error_type: str

#Stategraph
class AppState (TypedDict):
    raw_input: str #{raw_input: gold_earrings}
    classification_output: dict
    judgement_output: dict
    validation_error: str #validation node output
    validation_retry: int 
    
    
    hitl_review: Annotated[list, add_messages]
    valid_outputs: Annotated[list, add_messages]
    attempts: Annotated [list, add_messages]
    retry_count: int
    retry_payload: Annotated[dict, add_messages]

logger.info ('imported successfull')


