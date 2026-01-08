from sqlalchemy import Column, Integer, String, DateTime
from database import Base 
import datetime

class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    sender = Column(String)
    content = Column(String)
    receiver = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    message_type = Column(String, default="text")  # "text" or "image"