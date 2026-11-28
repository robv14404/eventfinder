from fastapi.routing import APIRouter
from fastapi.responses import  FileResponse,RedirectResponse
from fastapi import Depends,Cookie,Form,HTTPException,Query
from database import get_db
import bcrypt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select,text
from auth import create_token,get_by_token
from sqlalchemy.orm import selectinload
from datetime import timedelta,datetime
from models import User,Event, Reservation


router=APIRouter()

@router.get('/')
async def login():
    return FileResponse('frontend/login.html')

@router.get('/register')
async def register():
    return FileResponse('frontend/register.html')

@router.get('/mainpage')
async def mainpage():
    return FileResponse('frontend/mainpage.html')

@router.get('/create')
async def create():
    return FileResponse('frontend/create.html')

@router.get('/event/{id}')
async def load_event_one(id:int):
    return FileResponse('frontend/info.html')

@router.get('/profile')
async def profile():
    return FileResponse('frontend/profile.html')

@router.post('/reg')
async def reg(db:AsyncSession=Depends(get_db), name=Form(), password=Form()):
    result=(await db.execute(select(User).filter(User.name==name))).first()
    if result: raise HTTPException(409,'Такой пользователь уже есть!')
    target=User(name=name, password=bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode())
    db.add(target)
    await db.commit()
    return RedirectResponse('/',status_code=303)

@router.post('/login')
async def log(db:AsyncSession=Depends(get_db), name=Form(), password=Form()):
    result=(await db.execute(select(User).filter(User.name==name))).first()
    if not(result): raise HTTPException(401,'Неправильный логин или пароль!')
    user=result[0]
    if not(bcrypt.checkpw(password.encode(), user.password.encode())): 
        raise HTTPException(401,'Неправильный логин или пароль!')
    response=RedirectResponse('/mainpage',status_code=303)
    response.set_cookie('access_token', create_token(name, timedelta(minutes=60)),path='/')
    return response

@router.get('/logout')
async def logout():
    response=RedirectResponse('/',status_code=303)
    response.delete_cookie('access_token')
    return response

@router.get('/events')
async def load_events(access_token=Cookie(), db:AsyncSession=Depends(get_db), audience=Query(None),title=Query(None),ending=Query(None)):
    user=await get_by_token(access_token)
    query=dict()
    if audience: query.update({'audience':f'%{audience.upper()}%'})
    if title: query.update({'tl':f'%{title.upper()}%'})
    if ending: query.update({'ending':datetime.strptime(ending, "%Y-%m-%d")})
    result=(await db.execute(text(f'''
    select id, title, info, user_id
    from events
    where quantity<max_participants and ends_at>CURRENT_TIMESTAMP {'and main_participants LIKE :audience ' if audience else ''}{'and title LIKE :tl ' if title else ''}{'and ends_at<:ending ' if ending else ''}
    ORDER BY ends_at desc
    '''), query)).all()
    events=[]
    for i in result:
        events.append({'id':i[0], 'title':i[1], 'description':i[2], 'owner':True if i[3]==user.id else False})
    return {'events':events}

@router.post('/events')
async def create_event(access_token=Cookie(), db:AsyncSession=Depends(get_db), title=Form(), type=Form(), info=Form(), main_participants=Form(), ends_at=Form(), max_participants=Form(), contact=Form()):
    user=await get_by_token(access_token)
    date = datetime.fromisoformat(ends_at)
    if date<datetime.now(): raise HTTPException(400,'Дата должна быть позже прошлой!')
    target=Event(user_id=user.id, ends_at=date, title=title.upper(), info=info, main_participants=main_participants.upper(), type=type.upper(), max_participants=int(max_participants), contact=contact)
    db.add(target)
    await db.commit()
    return RedirectResponse('/mainpage',status_code=303)

@router.post('/show/{id}')
async def load_event(id:int, access_token=Cookie(), db:AsyncSession=Depends(get_db)):
    user=await get_by_token(access_token)
    result=(await db.execute(select(Event).filter(Event.id==id))).first()
    if not(result): raise HTTPException(404,'Такого мероприятия нет!')
    event=result[0]
    return {'title':event.title, 'description':event.info, 'id':event.id,'contact':event.contact,'type':event.type, 'main':event.main_participants,'quantity':event.quantity,'max':event.max_participants,'ends_at':event.ends_at.strftime("%Y-%m-%d %H:%M")}

@router.post('/reserve/{id}')
async def reserve(id:int, access_token=Cookie(), db:AsyncSession=Depends(get_db)):
    user=await get_by_token(access_token)
    result=(await db.execute(select(Reservation).filter(Reservation.user_id==user.id, Reservation.event_id==id))).first()
    if result: raise HTTPException(400,'Вы уже записаны!')
    result1=(await db.execute(select(Event).filter(Event.id==id))).first()
    if not(result1): raise HTTPException(404,'Такого мероприятия нет!')
    event=result1[0]
    if event.quantity==event.max_participants: raise HTTPException(400,'Набрано максимальное кол-во человек')
    target=Reservation(user_id=user.id, event_id=event.id)
    db.add(target)
    event.quantity+=1
    await db.commit()

@router.get('/userevents')
async def load_events_user(access_token=Cookie(), db:AsyncSession=Depends(get_db)):
    user=await get_by_token(access_token)
    result=(await db.execute(text('''
    SELECT reserve.id, events.id, events.title, events.info, users.id
    FROM events
    JOIN reserve ON reserve.event_id = events.id
    JOIN users ON reserve.user_id = users.id
    WHERE users.id = :uid
    '''), {'uid':user.id})).all()
    events=[]
    for i in result:
        events.append({'id':i[1], 'title':i[2], 'description':i[3], 'resid':i[0]})
    return {'events':events}

@router.post('/unfollow/{id}')
async def unfollow(id:int, access_token=Cookie(), db:AsyncSession=Depends(get_db)):
    user=await get_by_token(access_token)
    result=(await db.execute(select(Reservation).filter(Reservation.id==id).options(selectinload(Reservation.events)))).first()
    if not(result): raise HTTPException(400,'Вы еще не записаны')
    target=result[0]
    target.events.quantity-=1
    await db.delete(target)
    await db.commit()

@router.delete('/delete/{id}')
async def deleteEvent(id:int, access_token=Cookie(), db:AsyncSession=Depends(get_db)):
    user=await get_by_token(access_token)
    result=(await db.execute(select(Event).filter(Event.id==id))).first()
    if not result: raise HTTPException(404,'Такого мероприятия нет!')
    event=result[0]
    if user.id!=event.user_id: raise HTTPException(403,'Недостаточно прав!')
    await db.delete(event)
    await db.commit()

