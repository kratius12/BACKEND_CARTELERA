from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date

from app.api.dependencies import get_db
from app.schemas.program import ProgramResponse, ProgramListResponse
from app.crud import program as crud_program

from app.models.cleaning import CleaningHistory
from app.models.assignments import MicrophoneAssignment, AttendantAssignment
from sqlalchemy import select, and_, desc

router = APIRouter()

@router.get("/schedule")
def get_full_schedule(db: Session = Depends(get_db)):
    """
    Returns the consolidated schedule for Aseo, Microphones and Attendants.
    All three tables share the same date range (driven by the cleaning schedule).
    """
    from sqlalchemy.orm import joinedload

    # Cada relación es muchos-a-uno: joinedload la trae en la misma consulta (3 consultas en vez de 6).
    # 1. Fetch cleaning records first to establish the reference date range
    cleaning_query = select(CleaningHistory).options(
        joinedload(CleaningHistory.encargado),
        joinedload(CleaningHistory.supervisor)
    ).order_by(CleaningHistory.week_start.desc()).limit(12)

    cleaning_res = db.execute(cleaning_query)
    cleaning = cleaning_res.scalars().all()

    # 2. Determine shared date range from cleaning
    if cleaning:
        range_start = min(c.week_start for c in cleaning)
        range_end   = max(c.week_end   for c in cleaning)
    else:
        # Fallback: no cleaning data, return empty
        return {"cleaning": [], "micros": [], "attendants": []}

    # 3. Fetch micros and attendants filtered to the same date range
    micro_query = select(MicrophoneAssignment).options(
        joinedload(MicrophoneAssignment.student)
    ).where(
        and_(MicrophoneAssignment.date >= range_start, MicrophoneAssignment.date <= range_end)
    ).order_by(MicrophoneAssignment.date.asc())

    attendant_query = select(AttendantAssignment).options(
        joinedload(AttendantAssignment.student)
    ).where(
        and_(AttendantAssignment.date >= range_start, AttendantAssignment.date <= range_end)
    ).order_by(AttendantAssignment.date.asc())

    micro_res    = db.execute(micro_query)
    attendant_res = db.execute(attendant_query)
    micros     = micro_res.scalars().all()
    attendants = attendant_res.scalars().all()

    return {
        "cleaning": [
            {
                "week_start": c.week_start,
                "week_end": c.week_end,
                "grupo1": c.grupo1,
                "grupo2": c.grupo2,
                "encargado": c.encargado.name if c.encargado else "N/A",
                "supervisor": c.supervisor.name if c.supervisor else "N/A"
            } for c in reversed(cleaning)   # oldest → newest for display
        ],
        "micros": [
            {
                "date": m.date,
                "student": m.student.name
            } for m in micros
        ],
        "attendants": [
            {
                "date": a.date,
                "student": a.student.name
            } for a in attendants
        ]
    }

@router.get("/weekend")
def get_weekend_schedule(
    start: Optional[date] = Query(None, description="Primer sábado (YYYY-MM-DD). Por defecto, el de esta semana."),
    weeks: int = Query(14, ge=1, le=60, description="Cantidad de sábados"),
    db: Session = Depends(get_db),
):
    """Fin de semana para la hoja impresa: fecha, presidente y lector de cada sábado."""
    from app.services.weekend import schedule
    return schedule.public_rows(db, start, weeks)


@router.get("/sound")
def get_sound_schedule(
    start: Optional[date] = Query(None, description="Primer sábado (YYYY-MM-DD). Por defecto, el de esta semana."),
    weeks: int = Query(9, ge=1, le=60, description="Cantidad de semanas"),
    db: Session = Depends(get_db),
):
    """Sonido para la hoja impresa: semana, audio y video, micrófonos y Zoom."""
    from app.services.sound import schedule
    return schedule.public_rows(db, start, weeks)


@router.get("/talks")
def get_talks_month(
    month: str = Query(..., description="Mes (AAAA-MM)"),
    db: Session = Depends(get_db),
):
    """Conferencias del mes para la hoja impresa (sin teléfonos)."""
    from app.services import talks as talks_svc
    try:
        return talks_svc.public_month(db, month)
    except talks_svc.TalkError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)


@router.get("/current")
def get_current_program(db: Session = Depends(get_db)):
    today = date.today()
    prog_id = crud_program.get_current_program_id(db, today)
    return {"id": prog_id}

@router.get("/cleaning/today")
def get_cleaning_today(db: Session = Depends(get_db)):
    from sqlalchemy import select, and_
    from sqlalchemy.orm import selectinload
    from app.models.cleaning import CleaningHistory
    today = date.today()
    
    query = select(CleaningHistory).options(
        selectinload(CleaningHistory.supervisor)
    ).where(
        and_(
            CleaningHistory.week_start <= today,
            CleaningHistory.week_end >= today
        )
    )
    result = db.execute(query)
    record = result.scalar_one_or_none()
    
    if not record:
        return {"grupo1": None, "grupo2": None}
        
    return {
        "grupo1": record.grupo1,
        "grupo2": record.grupo2,
        "week_start": record.week_start,
        "week_end": record.week_end,
        "supervisor": record.supervisor.name if record.supervisor else None
    }

@router.get("", response_model=List[ProgramListResponse])
def list_programs(db: Session = Depends(get_db)):
    programs = crud_program.get_programs(db)
    return programs

@router.get("/{prog_id}/exists")
def program_exists(prog_id: int, db: Session = Depends(get_db)):
    """Si existe el programa publicado, sin descargarlo (la cartelera lo usa para el botón «Siguiente»)."""
    from app.models.program import MeetingProgram
    found = db.execute(select(MeetingProgram.id).where(MeetingProgram.id == prog_id)).scalar_one_or_none()
    return {"exists": found is not None}

@router.get("/{prog_id}")
def get_program_by_id(prog_id: int, db: Session = Depends(get_db)):
    program = crud_program.get_program(db, prog_id)
    if not program:
        raise HTTPException(status_code=404, detail="No encontrado")
    return program.payload

@router.get("/staging/{prog_id}")
def get_public_staging_program(prog_id: int, db: Session = Depends(get_db)):
    # Permite leer un borrador específico públicamente si se tiene el ID.
    program = crud_program.get_staging_program(db, prog_id)
    if not program:
        raise HTTPException(status_code=404, detail="Borrador no encontrado")
    return program.payload
