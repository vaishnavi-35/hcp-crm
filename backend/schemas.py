from pydantic import BaseModel, Field
from typing import List, Optional

# Material schemas
class MaterialBase(BaseModel):
    name: str
    type: str

class MaterialCreate(MaterialBase):
    pass

class MaterialScheme(MaterialBase):
    id: int

    class Config:
        from_attributes = True

# HCP schemas
class HCPBase(BaseModel):
    name: str
    specialty: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    clinic_address: Optional[str] = None

class HCPCreate(HCPBase):
    pass

class HCPScheme(HCPBase):
    id: int

    class Config:
        from_attributes = True

# AI Suggestion schemas
class AISuggestionBase(BaseModel):
    suggestion_text: str
    status: str = "Suggested"

class AISuggestionScheme(AISuggestionBase):
    id: int
    interaction_id: int

    class Config:
        from_attributes = True

# Interaction schemas
class InteractionBase(BaseModel):
    hcp_id: int
    interaction_type: str
    date: str
    time: str
    attendees: Optional[str] = None
    topics_discussed: Optional[str] = None
    sentiment: Optional[str] = None
    outcomes: Optional[str] = None
    follow_up_actions: Optional[str] = None

class InteractionCreate(InteractionBase):
    material_ids: Optional[List[int]] = []
    ai_suggestions: Optional[List[str]] = []

class InteractionScheme(InteractionBase):
    id: int
    materials_shared: List[MaterialScheme] = []
    ai_suggestions: List[AISuggestionScheme] = []

    class Config:
        from_attributes = True

# Structured Form State for syncing with the UI
class FormState(BaseModel):
    hcp_id: Optional[int] = None
    hcp_name: Optional[str] = ""
    interaction_type: Optional[str] = "Meeting"
    date: Optional[str] = ""
    time: Optional[str] = ""
    attendees: Optional[str] = ""
    topics_discussed: Optional[str] = ""
    sentiment: Optional[str] = "Neutral"
    outcomes: Optional[str] = ""
    follow_up_actions: Optional[str] = ""
    materials_shared: Optional[List[str]] = []
    ai_suggestions: Optional[List[str]] = []

# Agent Request/Response schemas
class AgentRequest(BaseModel):
    message: str
    form_state: Optional[FormState] = None

class AgentResponse(BaseModel):
    response: str
    form_state: FormState
    tool_calls: Optional[List[str]] = []
