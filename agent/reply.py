from pydantic import BaseModel, Field
""" Structured output model for Claude's warehouse answers."""

class SqlReply(BaseModel):
    sql: str | None = Field(
        default = None,                    
        description= "One read-only Postgres SELECT query, or empty when no query is needed.",)
    explanation: str | None = Field(
        default= None,
        description="One sentence saying what the SQL computes and for which period.",
    )
    reply: str | None = Field (
        default = None,
        description="Plain text reply when no query is needed (refusal or unanswerable).",
    )
