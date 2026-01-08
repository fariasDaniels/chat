import shutil
from uuid import uuid4
from click import File
from fastapi import FastAPI, WebSocket ,Header, WebSocketDisconnect,Depends, HTTPException, UploadFile, File
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from manager import manager 
from database import engine, SessionLocal
import models
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

if not os.path.exists("uploads"):
    os.makedirs("uploads")

app = FastAPI()

#Configurações CORS usadas apenas em desenvolvimento local

origins = [
    "http://127.0.0.1:5500", 
    "http://localhost:5500",
    "http://127.0.0.1:8080",
    "*",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"], #
    allow_headers=["*"],
)


app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
models.Base.metadata.create_all(bind=engine)
load_dotenv()
TOKEN_FIXO = os.getenv("TOKEN_AUTH")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


#Rota para upload de arquivos
@app.post("/upload/")
async def upload_file(file: UploadFile = File(...), token: str = Header(None)):
    if token != TOKEN_FIXO:
        raise HTTPException(status_code=401, detail="Token inválido")
    ext = file.filename.split(".")[-1]
    filename = f"{uuid4()}.{ext}"
    path = f"uploads/{filename}"

    with open(path, "wb") as buffer :
        shutil.copyfileobj(file.file, buffer)
    return {"url": f"http://127.0.0.1:8000/uploads/{filename}"}
    




#limit = número de mensagens a retornar
#offset = pular n mensagens

#Lista todas as mensagens (broadcast)
@app.get("/messages")
def get_chat_history(limit: int = 20, offset: int = 0,token: str = Header(None), db: Session = Depends(get_db)):
    if token != TOKEN_FIXO:
        raise HTTPException(status_code=401, detail="Token inválido")
    messages = db.query(models.Message).filter(models.Message.receiver == "all")\
        .order_by(models.Message.id.desc())\
        .limit(limit)\
        .offset(offset)\
        .all()
    return messages[::-1]

#Lista mensagens privadas
@app.get("/messages/private")
def get_private_messages( user1: str, user2: str, limit: int = 20, offset: int = 0, token: str = Header(None), db: Session = Depends(get_db)):
    if token != TOKEN_FIXO:
        raise HTTPException(status_code=401, detail="Token inválido")
    messages = db.query(models.Message).filter(
        ((models.Message.sender == user1) & (models.Message.receiver == user2)) |
        ((models.Message.sender == user2) & (models.Message.receiver == user1))
    ).order_by(models.Message.id.desc())\
        .limit(limit)\
        .offset(offset)\
        .all() 
    return messages[::-1]

#Cria conexão WebSocket
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    db = SessionLocal()
    token = websocket.query_params.get("token")
    
    if token != TOKEN_FIXO:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    user_id = None

    try:
        while True:
            data = await websocket.receive_json()
            tipo = data.get("type")
            if tipo == "identify" or (tipo == "private" and user_id is None):
                user_id = str(data.get("user_id"))
                manager.active_connections[user_id] = websocket
                print(f"Usuário {user_id} conectado.")
                continue
            content = data.get("content")
            if not content: continue
            try:
                new_msg = models.Message(sender=user_id, content=content, receiver=data.get("to_user_id"), message_type=data.get("message_type"))
                db.add(new_msg)
                db.commit()
                db.refresh(new_msg)
            except Exception as e:
                db.rollback()
                print(f"Erro banco: {e}")
                continue

            if tipo == "broadcast":
                await manager.broadcast({"sender": user_id, "content": content, "message_type": data.get("message_type")})
            
            elif tipo == "private":
                target_id = data.get("to_user_id")
                await manager.send_personal_message({"sender": user_id, "content": content, "message_type": data.get("message_type")}, target_id)
                await manager.send_personal_message({"sender": user_id, "content": content, "message_type": data.get("message_type")}, user_id)

    except WebSocketDisconnect:
        if user_id:
            manager.disconnect(user_id)
            await manager.broadcast({"sender": "Sistema", "content": f"{user_id} saiu."})
    finally:
        db.close() 