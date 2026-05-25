"""
AgentMail tools for CrewAI email automation.

A simpler alternative to Gmail IMAP — no OAuth, no Google Cloud Console,
just an API key. Each AI agent can get its own inbox.

Setup:
    pip install agentmail
    export AGENTMAIL_API_KEY=your_api_key
    export AGENTMAIL_INBOX_ID=your_inbox_id   # optional, can be created dynamically
"""

import os
from typing import Optional, List, Dict, Any, Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

try:
    from agentmail import AgentMail
except ImportError:
    raise ImportError(
        "The 'agentmail' package is required for AgentMail tools. "
        "Install it with: pip install agentmail"
    )


def _get_client() -> AgentMail:
    """Create an AgentMail client from environment variables."""
    api_key = os.environ.get("AGENTMAIL_API_KEY")
    if not api_key:
        raise ValueError(
            "AGENTMAIL_API_KEY environment variable must be set. "
            "Get your API key at https://agentmail.to"
        )
    return AgentMail(api_key=api_key)


def _get_inbox_id() -> str:
    """Get the inbox ID from environment variables."""
    inbox_id = os.environ.get("AGENTMAIL_INBOX_ID")
    if not inbox_id:
        raise ValueError(
            "AGENTMAIL_INBOX_ID environment variable must be set. "
            "Create an inbox at https://agentmail.to or use CreateInboxTool."
        )
    return inbox_id


# ---------- Schemas ----------

class CreateInboxSchema(BaseModel):
    """Schema for CreateInboxTool input."""
    display_name: str = Field(
        default="CrewAI Agent",
        description="Display name for the new inbox.",
    )


class GetMessagesSchema(BaseModel):
    """Schema for GetMessagesTool input."""
    inbox_id: Optional[str] = Field(
        None,
        description="Inbox ID to read from. Defaults to AGENTMAIL_INBOX_ID env var.",
    )
    limit: Optional[int] = Field(
        default=5,
        description="Maximum number of messages to retrieve.",
        ge=1,
    )


class SendEmailSchema(BaseModel):
    """Schema for SendEmailTool input."""
    to: str = Field(..., description="Recipient email address.")
    subject: str = Field(..., description="Email subject line.")
    body: str = Field(..., description="Plain-text email body.")
    html: Optional[str] = Field(None, description="Optional HTML email body.")
    inbox_id: Optional[str] = Field(
        None,
        description="Inbox ID to send from. Defaults to AGENTMAIL_INBOX_ID env var.",
    )


class ReplyEmailSchema(BaseModel):
    """Schema for ReplyEmailTool input."""
    message_id: str = Field(..., description="ID of the message to reply to.")
    body: str = Field(..., description="Plain-text reply body.")
    inbox_id: Optional[str] = Field(
        None,
        description="Inbox ID. Defaults to AGENTMAIL_INBOX_ID env var.",
    )


class GetMessageSchema(BaseModel):
    """Schema for GetMessageTool input."""
    message_id: str = Field(..., description="ID of the message to retrieve.")
    inbox_id: Optional[str] = Field(
        None,
        description="Inbox ID. Defaults to AGENTMAIL_INBOX_ID env var.",
    )


# ---------- Tools ----------

class AgentMailCreateInboxTool(BaseTool):
    """Create a new AgentMail inbox for an AI agent."""

    name: str = "create_agentmail_inbox"
    description: str = (
        "Creates a new email inbox via AgentMail. Returns the inbox ID and "
        "email address. Useful for giving each agent its own mailbox."
    )
    args_schema: Type[BaseModel] = CreateInboxSchema

    def _run(self, display_name: str = "CrewAI Agent") -> str:
        client = _get_client()
        inbox = client.inboxes.create(display_name=display_name)
        return (
            f"Inbox created successfully!\n"
            f"  Inbox ID: {inbox.inbox_id}\n"
            f"  Display Name: {display_name}\n"
            f"Set AGENTMAIL_INBOX_ID={inbox.inbox_id} to use this inbox."
        )


class AgentMailGetMessagesTool(BaseTool):
    """Read messages from an AgentMail inbox."""

    name: str = "get_agentmail_messages"
    description: str = (
        "Reads emails from an AgentMail inbox. Returns subject, sender, "
        "date, and body for each message."
    )
    args_schema: Type[BaseModel] = GetMessagesSchema

    def _run(self, inbox_id: Optional[str] = None, limit: int = 5) -> str:
        client = _get_client()
        inbox_id = inbox_id or _get_inbox_id()

        messages = client.inboxes.messages.list(inbox_id=inbox_id)

        if not messages:
            return "No messages found in inbox."

        # Limit results
        messages = messages[:limit] if hasattr(messages, '__getitem__') else messages

        results = []
        for i, msg in enumerate(messages):
            if i >= limit:
                break
            msg_id = getattr(msg, "message_id", getattr(msg, "id", "unknown"))
            subject = getattr(msg, "subject", "No subject")
            sender = getattr(msg, "from_", getattr(msg, "sender", "Unknown"))
            date = getattr(msg, "date", "")
            body = getattr(msg, "text", getattr(msg, "snippet", ""))

            results.append(
                f"--- Email {i + 1} ---\n"
                f"  Message ID: {msg_id}\n"
                f"  From: {sender}\n"
                f"  Subject: {subject}\n"
                f"  Date: {date}\n"
                f"  Body: {body}\n"
            )

        return "\n".join(results) if results else "No messages found."


class AgentMailSendTool(BaseTool):
    """Send an email via AgentMail."""

    name: str = "send_agentmail_email"
    description: str = (
        "Sends an email through AgentMail. Requires recipient address, "
        "subject, and body text."
    )
    args_schema: Type[BaseModel] = SendEmailSchema

    def _run(
        self,
        to: str,
        subject: str,
        body: str,
        html: Optional[str] = None,
        inbox_id: Optional[str] = None,
    ) -> str:
        client = _get_client()
        inbox_id = inbox_id or _get_inbox_id()

        kwargs = {
            "inbox_id": inbox_id,
            "to": to,
            "subject": subject,
            "text": body,
        }
        if html:
            kwargs["html"] = html

        result = client.inboxes.messages.send(**kwargs)
        return f"Email sent successfully to {to} with subject '{subject}'."


class AgentMailReplyTool(BaseTool):
    """Reply to an email via AgentMail."""

    name: str = "reply_agentmail_email"
    description: str = (
        "Replies to an existing email in an AgentMail inbox. "
        "Requires the message ID and reply body."
    )
    args_schema: Type[BaseModel] = ReplyEmailSchema

    def _run(
        self,
        message_id: str,
        body: str,
        inbox_id: Optional[str] = None,
    ) -> str:
        client = _get_client()
        inbox_id = inbox_id or _get_inbox_id()

        client.inboxes.messages.reply(
            inbox_id=inbox_id,
            message_id=message_id,
            text=body,
        )
        return f"Reply sent successfully to message {message_id}."


class AgentMailGetMessageTool(BaseTool):
    """Get a single message by ID from AgentMail."""

    name: str = "get_agentmail_message"
    description: str = (
        "Retrieves a single email message by its ID from an AgentMail inbox."
    )
    args_schema: Type[BaseModel] = GetMessageSchema

    def _run(
        self,
        message_id: str,
        inbox_id: Optional[str] = None,
    ) -> str:
        client = _get_client()
        inbox_id = inbox_id or _get_inbox_id()

        msg = client.inboxes.messages.get(
            inbox_id=inbox_id,
            message_id=message_id,
        )

        subject = getattr(msg, "subject", "No subject")
        sender = getattr(msg, "from_", getattr(msg, "sender", "Unknown"))
        date = getattr(msg, "date", "")
        body = getattr(msg, "text", getattr(msg, "snippet", ""))

        return (
            f"Message ID: {message_id}\n"
            f"From: {sender}\n"
            f"Subject: {subject}\n"
            f"Date: {date}\n"
            f"Body: {body}"
        )
