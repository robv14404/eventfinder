from sqlalchemy import Column,String,Integer,DateTime,ForeignKey,Boolean,func
from sqlalchemy.orm import DeclarativeBase,relationship

class Base(DeclarativeBase):pass

class User(Base):
    __tablename__='users'
    id=Column(Integer,primary_key=True)
    name=Column(String)
    password=Column(String)

    events=relationship('Event', back_populates='user')
    reserve=relationship('Reservation',back_populates='user')

class Event(Base):
    __tablename__='events'
    id=Column(Integer,primary_key=True)
    title=Column(String)
    type=Column(String)
    info=Column(String)
    main_participants=Column(String)
    ends_at=Column(DateTime)
    max_participants=Column(Integer,default=100)
    contact=Column(String)
    quantity=Column(Integer,default=0)

    user_id=Column(Integer,ForeignKey('users.id'))
    user=relationship('User',back_populates='events')
    reserve=relationship('Reservation',back_populates='events')

class Reservation(Base):
    __tablename__='reserve'
    id=Column(Integer,primary_key=True)

    event_id=Column(Integer,ForeignKey('events.id'))
    user_id=Column(Integer,ForeignKey('users.id'))

    user=relationship('User',back_populates='reserve')
    events=relationship('Event', back_populates='reserve')