"""Datos de prueba: 40 estudiantes, 6 grupos, programas, aseo, fin de semana,
sonido, conferencias, informes y dos usuarios (admin@test.com activo y
pend@test.com pendiente, ambos con la contraseña Clave1234)."""
import random
import datetime as dt

from app.core.database import SessionLocal
from app.models import *  # noqa: F401,F403
from app.models.program import AssignmentHistory
from app.core.security import get_password_hash


def seed():
    random.seed(7)
    db = SessionLocal()
    names = [f"Persona {i:02d}" for i in range(1, 41)]
    students = []
    for i, n in enumerate(names):
        s = Student(name=n, status="Activo" if i % 7 else "Inactivo", gender=i % 2, aseo=i % 3 == 0, acomodador=i % 2 == 1,
                    microfonos=i % 4 == 1, es_anciano=i % 9 == 0, es_siervo=i % 5 == 0, fds_presidente=i % 2 == 1 and i % 3 == 0,
                    fds_lector=i % 2 == 1, sonido_audio_video=i % 2 == 1 and i % 5 == 1, sonido_microfonos=i % 2 == 1, sonido_zoom=i % 3 == 1)
        db.add(s); students.append(s)
    db.flush()
    # update some rows so heap order != id order
    for s in students[::5]: s.infoadd = "upd"
    db.flush()
    groups = []
    for g in range(1, 7):
        grp = Group(name=f"Grupo {g}"); db.add(grp); groups.append(grp)
    db.flush()
    roles = ["Encargado", "Auxiliar", None]
    for i, s in enumerate(students):
        db.add(StudentGroup(group_id=groups[i % 6].id, student_id=s.id, info_add={"role": roles[i % 3]} if roles[i % 3] else None))
    start = dt.date(2026, 11, 2)
    for w in range(12):
        ws = start + dt.timedelta(days=7 * w)
        db.add(CleaningHistory(grupo1=(w % 6) + 1, grupo2=((w + 2) % 6) + 1, week_start=ws, week_end=ws + dt.timedelta(days=6),
                               encargado_id=students[w].id, supervisor_id=students[w + 10].id))
        for k in range(2):
            db.add(MicrophoneAssignment(student_id=students[(w * 2 + k) % 40].id, date=ws))
            db.add(AttendantAssignment(student_id=students[(w * 3 + k) % 40].id, date=ws))
    for w in range(8):
        sat = dt.date(2026, 11, 7) + dt.timedelta(days=7 * w)
        db.add(WeekendAssignment(date=sat, president_id=students[3].id, president_name=students[3].name, reader_id=students[w * 2 + 1].id, reader_name=students[w * 2 + 1].name))
        db.add(SoundAssignment(date=sat, midweek_date=sat + dt.timedelta(days=3), audio_id=students[11].id, audio_name=students[11].name, micro_id=students[(w * 2 + 5) % 40].id, micro_name=students[(w * 2 + 5) % 40].name))
    for p in range(1, 9):
        ws = dt.date(2026, 10, 5) + dt.timedelta(days=7 * p)
        payload = {"title": f"Semana {p}", "parts": [{"type": "section", "items": [
            {"text": "Empiece conversaciones", "assigned": [names[p], names[p + 2]]},
            {"text": "Discurso", "assigned": [names[p + 4], ""]}]}]}
        db.add(MeetingProgram(id=p, week_start=ws, week_end=ws + dt.timedelta(days=6), payload=payload)); db.flush()
        db.add(AssignmentHistory(program_id=p, week_start=ws, student_name=names[p], assistant_name=names[p + 2], part_type="demostracion"))
    db.add(MeetingProgramStaging(id=1, week_start=dt.date(2027, 1, 4), week_end=dt.date(2027, 1, 10), payload={"title": "Borrador", "parts": []}))
    db.add(TalkOutline(number=12, title="Bosquejo 12"))
    db.flush()
    db.add(LocalSpeaker(student_id=students[3].id, phone="3001234567"))
    db.flush()
    db.add(SpeakerOutline(student_id=students[3].id, number=12, title="Bosquejo 12", song=5))
    db.add(PublicTalk(direction="incoming", date=dt.date(2026, 12, 12), congregation="Norte", speaker_name="Visitante", outline_number=12, title="Bosquejo 12", song=5))
    db.add(PublicTalk(direction="outgoing", date=dt.date(2026, 12, 19), congregation="Sur", student_id=students[3].id, speaker_name=students[3].name, phone="3001234567", outline_number=12, title="Bosquejo 12"))
    for i, s in enumerate(students[:20]):
        db.add(PreachingReport(student_id=s.id, month=dt.date(2026, 11, 1), participated=bool(i % 2), hours=i if i % 3 == 0 else None))
    db.add(User(email="admin@test.com", full_name="Admin", hashed_password=get_password_hash("Clave1234"), role="admin", status="active", is_superadmin=True, permissions=[]))
    db.add(User(email="pend@test.com", hashed_password=get_password_hash("Clave1234"), status="pending", permissions=[]))
    db.commit()
    db.close()
