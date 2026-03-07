from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey, Date
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime, date

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, nullable=False)
    current_streak = Column(Integer, default=0)
    last_active = Column(Date, nullable=True)
    questions_today = Column(Integer, default=0)
    role = Column(String, default="student") # "student" or "teacher"

class Conversation(Base):
    __tablename__ = 'conversations'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'))
    topic = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

class TeacherAnalytics(Base):
    __tablename__ = 'analytics'
    id = Column(Integer, primary_key=True)
    topic = Column(String, nullable=False)
    ask_count = Column(Integer, default=1)
    last_asked = Column(Date, default=date.today)

engine = create_engine('sqlite:///chatbot.db', connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
