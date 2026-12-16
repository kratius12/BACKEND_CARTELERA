"""sonido: cada fila va del jueves al sábado de la misma semana

Antes cada fila iba del sábado a la reunión de entre semana siguiente (martes).
Ahora va de la reunión de entre semana (jueves) al sábado de esa misma semana, como
micrófonos, acomodadores y aseo.

- Cambia la regla ck_sound_assignments_entre_semana: la reunión de entre semana cae
  de lunes a viernes de la semana del sábado (date - 5 … date - 1).
- Mueve midweek_date de todas las filas al jueves de su semana (date - 2). El sábado
  y las personas asignadas no cambian.

downgrade la devuelve al martes siguiente (date + 3).
"""
from alembic import op

# revision identifiers, used by Alembic.
revision = '20261216_0001'
down_revision = '20261110_0002'
branch_labels = None
depends_on = None

CHECK = 'ck_sound_assignments_entre_semana'


def upgrade() -> None:
    op.drop_constraint(CHECK, 'sound_assignments', type_='check')
    op.execute("UPDATE sound_assignments SET midweek_date = date - 2")
    op.create_check_constraint(CHECK, 'sound_assignments', 'midweek_date < date AND midweek_date >= date - 5')


def downgrade() -> None:
    op.drop_constraint(CHECK, 'sound_assignments', type_='check')
    op.execute("UPDATE sound_assignments SET midweek_date = date + 3")
    op.create_check_constraint(CHECK, 'sound_assignments', 'midweek_date > date AND midweek_date <= date + 6')
