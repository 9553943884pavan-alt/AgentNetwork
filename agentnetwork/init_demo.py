from .config import get_settings
from .db import new_session_factory
from .seed import seed_demo


def main():
    settings = get_settings()
    settings.validate_deployment()
    if not settings.demo_seed:
        raise RuntimeError("DEMO_SEED=false: refusing to seed")
    with new_session_factory()() as db:
        seed_demo(db, settings)
    print("Seeded demo fixtures: all competence and histories are FICTIONAL_SEED")


if __name__ == "__main__":
    main()
