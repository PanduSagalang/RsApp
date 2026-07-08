from .database import engine
from . import models


def init_db():
    models.Base.metadata.create_all(bind=engine)
    print('Database and tables created (database.db)')


if __name__ == '__main__':
    init_db()
