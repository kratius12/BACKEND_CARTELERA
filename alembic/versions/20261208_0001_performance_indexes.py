"""índices para las consultas por fecha y por grupo (rendimiento)

Solo agrega índices: no cambia tablas ni datos. Usa IF NOT EXISTS, así que es segura
de aplicar aunque alguno ya exista, y se puede aplicar antes de desplegar el código.

- microphone_assignments.date y attendant_assignments.date: disponibilidad por semana,
  generador de micrófonos/acomodadores y hoja pública.
- historial_emparejamientos(week_start, week_end): aseo de la semana actual y conflictos.
- student_groups(group_id) y student_groups(student_id): grupos, informes y aseo.
- assignment_history(program_id): validador y sincronización del historial.
- meeting_programs(week_start): programa actual y listado de programas.
"""
from alembic import op

# revision identifiers, used by Alembic.
revision = '20261208_0001'
down_revision = '20261110_0002'
branch_labels = None
depends_on = None

INDEXES = (
    ('ix_microphone_assignments_date', 'microphone_assignments', 'date'),
    ('ix_attendant_assignments_date', 'attendant_assignments', 'date'),
    ('ix_historial_emparejamientos_week', 'historial_emparejamientos', 'week_start, week_end'),
    ('ix_student_groups_group_id', 'student_groups', 'group_id'),
    ('ix_student_groups_student_id', 'student_groups', 'student_id'),
    ('ix_assignment_history_program_id', 'assignment_history', 'program_id'),
    ('ix_meeting_programs_week_start', 'meeting_programs', 'week_start'),
)


def upgrade() -> None:
    for name, table, columns in INDEXES:
        op.execute(f'CREATE INDEX IF NOT EXISTS {name} ON {table} ({columns})')


def downgrade() -> None:
    for name, _table, _columns in INDEXES:
        op.execute(f'DROP INDEX IF EXISTS {name}')
