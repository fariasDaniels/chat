from fastapi import WebSocket

class ConnectionManager:
    # Dicionário para mapear user_id 
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    # Aceita a conexão e guarda no dicionário
    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket

    # Remove o usuário do dicionário ao desconectar
    def disconnect(self, user_id: str):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
    # Envia mensagem para um usuário específico 
    async def send_personal_message(self, message: dict, user_id: str):
        if user_id in self.active_connections:
            await self.active_connections[user_id].send_json(message)

    # Envia mensagem para todos os conectados
    async def broadcast(self, message: dict):      
        for connection in self.active_connections.values():
            await connection.send_json(message)

manager = ConnectionManager()