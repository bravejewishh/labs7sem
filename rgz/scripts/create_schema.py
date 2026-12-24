import os
from sqlalchemy import create_engine
from app.models import Base

def create_schema():
    db_user = os.getenv('POSTGRES_USER', 'postgres')
    db_password = os.getenv('POSTGRES_PASSWORD', '')
    db_host = os.getenv('POSTGRES_HOST', 'db')
    db_name = os.getenv('POSTGRES_DB', 'postgres')
    
    database_url = f"postgresql://{db_user}:{db_password}@{db_host}:5432/{db_name}"
    engine = create_engine(database_url)
    
    Base.metadata.create_all(engine)
    print("Схема базы данных успешно создана.")

if __name__ == '__main__':
    create_schema()