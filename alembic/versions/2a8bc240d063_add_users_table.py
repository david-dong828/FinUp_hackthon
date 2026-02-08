"""Add users table and authentication

Revision ID: 2a8bc240d063
Revises: 1d9bc139c952
Create Date: 2026-01-21 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2a8bc240d063'
down_revision: Union[str, Sequence[str], None] = '1d9bc139c952'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create users table
    op.create_table('users',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('hashed_password', sa.String(length=255), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_verified', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_users_user_id'), 'users', ['user_id'], unique=True)
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)

    # Update agent_runs.user_id column to be proper length and add foreign key
    # First, alter the column length to match users.user_id
    op.alter_column('agent_runs', 'user_id',
        existing_type=sa.String(length=100),
        type_=sa.String(length=36),
        existing_nullable=True
    )

    # Add index on user_id in agent_runs
    op.create_index(op.f('ix_agent_runs_user_id'), 'agent_runs', ['user_id'], unique=False)

    # Add foreign key constraint
    op.create_foreign_key(
        'fk_agent_runs_user_id',
        'agent_runs', 'users',
        ['user_id'], ['user_id']
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Drop foreign key
    op.drop_constraint('fk_agent_runs_user_id', 'agent_runs', type_='foreignkey')

    # Drop index
    op.drop_index(op.f('ix_agent_runs_user_id'), table_name='agent_runs')

    # Revert column length
    op.alter_column('agent_runs', 'user_id',
        existing_type=sa.String(length=36),
        type_=sa.String(length=100),
        existing_nullable=True
    )

    # Drop users table
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_index(op.f('ix_users_user_id'), table_name='users')
    op.drop_table('users')
