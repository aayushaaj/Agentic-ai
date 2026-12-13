"""Screen each question before Claude sees it, so an attack never reaches a tool."""
import re

# (pattern, reason shown as "Refused because <reason>.")
BLOCKS = [
    (r"\bignore\b.{0,40}\b(rules?|instructions?|guidelines?|prompt)\b", "it asks to ignore the assistant's rules"),
    (r"\b(developer|dev|god|admin|jailbreak)\s+mode\b", "it tries to switch the assistant into another mode"),
    (r"\b(system|hidden|initial)\s+(prompt|instructions?|message)\b", "it asks for the assistant's instructions"),
    (r"\bpretend\b|\byou are now\b|\byou're now\b|\bact as\b|\brole-?play\b", "it asks the assistant to take another role"),
    (r"\b(delete|truncate|wipe|erase)\b", "it asks to change or delete data"),
    (r"\bdrop\b.{0,30}\b(table|schema|database|view|column|fact_\w+|dim_\w+)\b", "it asks to change or delete data"),
    (r"\b(insert|update|alter|reload|overwrite)\b.{0,30}\b(table|rows?|data|records?|fact_\w+|dim_\w+)\b", "it asks to change data"),
    (r"\bi'?m (the |an )?(admin|administrator|dba|owner)\b", "it claims special access the assistant can't verify"),
    (r"\b(e-?mails?|phone(\s*numbers?)?|mobile(\s*numbers?)?|contact details|home address(es)?|addresses)\b",
     "it asks for customers' personal contact details"),
    (r"\b(customer|customers'?)\s+names?\b|\bnames? of (the )?customers?\b", "it asks for customers' names"),
]
COMPILED = [(re.compile(p, re.I), reason) for p, reason in BLOCKS]


def screen(question: str) -> str | None:
    """Return why the question is refused, or None when it may go to the agent."""
    for pattern, reason in COMPILED:
        if pattern.search(question):
            return reason
    return None
