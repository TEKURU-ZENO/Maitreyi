from app.core.config import get_settings
from app.infrastructure.database.models import Base
from app.infrastructure.database.session import SessionLocal, engine
from app.modules.questions.service import seed_questions_from_directory


def main() -> None:
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    questions_dir = settings.datasets_dir / "questions"
    with SessionLocal() as db:
        count = seed_questions_from_directory(db, questions_dir)
    print(f"Seeded {count} verified DSA question(s) from {questions_dir}.")


if __name__ == "__main__":
    main()
