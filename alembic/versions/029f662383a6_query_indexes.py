"""query_indexes — add indexes for chat_messages, chat_sessions, token_usage.

Revision ID: 029f662383a6
Revises: 0005
Create Date: 2026-06-04 19:18:16.811931
"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "029f662383a6"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # chat_messages indexes
    op.create_index(
        "idx_chat_messages_session", "chat_messages", ["session_id"],
        if_not_exists=True,
    )
    op.create_index(
        "idx_chat_messages_created", "chat_messages", ["created_at"],
        if_not_exists=True,
    )

    # chat_sessions indexes
    op.create_index(
        "idx_chat_sessions_created", "chat_sessions", ["created_at"],
        if_not_exists=True,
    )
    op.create_index(
        "idx_chat_sessions_updated", "chat_sessions", ["updated_at"],
        if_not_exists=True,
    )

    # token_usage indexes
    op.create_index(
        "idx_token_usage_recorded", "token_usage", ["recorded_at"],
        if_not_exists=True,
    )
    op.create_index(
        "idx_token_usage_model", "token_usage", ["model"],
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("idx_token_usage_model", table_name="token_usage", if_exists=True)
    op.drop_index("idx_token_usage_recorded", table_name="token_usage", if_exists=True)
    op.drop_index("idx_chat_sessions_updated", table_name="chat_sessions", if_exists=True)
    op.drop_index("idx_chat_sessions_created", table_name="chat_sessions", if_exists=True)
    op.drop_index("idx_chat_messages_created", table_name="chat_messages", if_exists=True)
    op.drop_index("idx_chat_messages_session", table_name="chat_messages", if_exists=True)
