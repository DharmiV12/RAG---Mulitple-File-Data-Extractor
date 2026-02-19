from pydantic import BaseModel

class InstanceResponse(BaseModel):
    id: int
    name: str
    status: str
    no_of_docs: int
