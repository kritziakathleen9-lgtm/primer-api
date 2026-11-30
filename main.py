from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import os
import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from fastapi.middleware.cors import CORSMiddleware
from psycopg import errors

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if DATABASE_URL is None:
    raise RuntimeError("Falta DATABASE_URL en el archivo .env")


def conectar():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class Album(BaseModel):
    titulo: str
    artista: str
    anio: int

class Resena(BaseModel):
    oyente_id: int
    album_id: int
    estrellas: int = Field(ge=1, le=5)
    comentario: str | None = None

@app.get("/")
def inicio():
    return {"mensaje": "Hola, FastAPI"}

@app.get("/albums")
def listar():
    with conectar() as conn:
        return conn.execute("SELECT * FROM albums ORDER BY id").fetchall()

@app.get("/albums/{id}")
def buscar(id: int):
    with conectar() as conn:
        album = conn.execute(
            "SELECT * FROM albums WHERE id = %s", (id,)
        ).fetchone()
    if album is None:
        raise HTTPException(status_code=404, detail="Ese álbum no existe")
    return album

@app.post("/albums")
def agregar(album: Album):
    with conectar() as conn:
        return conn.execute(
            "INSERT INTO albums (titulo, artista, anio) VALUES (%s, %s, %s) RETURNING *",
            (album.titulo, album.artista, album.anio),
        ).fetchone()

@app.put("/albums/{id}")
def editar(id: int, datos: Album):
    with conectar() as conn:
        album = conn.execute(
            "UPDATE albums SET titulo = %s, artista = %s, anio = %s WHERE id = %s RETURNING *",
            (datos.titulo, datos.artista, datos.anio, id),
        ).fetchone()
    if album is None:
        raise HTTPException(status_code=404, detail="Ese álbum no existe")
    return album

@app.delete("/albums/{id}")
def borrar(id: int):
    with conectar() as conn:
        borrado = conn.execute(
            "DELETE FROM albums WHERE id = %s RETURNING id", (id,)
        ).fetchone()
    if borrado is None:
        raise HTTPException(status_code=404, detail="Ese álbum no existe")
    return {"mensaje": "Álbum borrado"}

@app.get("/albums/{id}/resenas")
def resenas_de_album(id: int):
    with conectar() as conn:
        album = conn.execute(
            "SELECT id FROM albums WHERE id = %s", (id,)
        ).fetchone()
        if album is None:
            raise HTTPException(status_code=404, detail="Ese álbum no existe")
        return conn.execute(
            """
            SELECT resenas.id, oyentes.nombre AS oyente, resenas.estrellas, resenas.comentario
            FROM resenas
            JOIN oyentes ON oyentes.id = resenas.oyente_id
            WHERE resenas.album_id = %s
            ORDER BY resenas.id
            """,
            (id,),
        ).fetchall()

@app.get("/oyentes/{id}/resenas")
def resenas_de_oyente(id: int):
    with conectar() as conn:
        oyente = conn.execute(
            "SELECT id FROM oyentes WHERE id = %s", (id,)
        ).fetchone()
        if oyente is None:
            raise HTTPException(status_code=404, detail="Ese oyente no existe")
        return conn.execute(
            """
            SELECT resenas.id, albums.titulo, albums.artista, resenas.estrellas
            FROM resenas
            JOIN albums ON albums.id = resenas.album_id
            WHERE resenas.oyente_id = %s
            ORDER BY resenas.id
            """,
            (id,),
        ).fetchall()

@app.post("/resenas")
def agregar_resena(resena: Resena):
    try:
        with conectar() as conn:
            return conn.execute(
                """
                INSERT INTO resenas (oyente_id, album_id, estrellas, comentario)
                VALUES (%s, %s, %s, %s)
                RETURNING *
                """,
                (resena.oyente_id, resena.album_id, resena.estrellas, resena.comentario),
            ).fetchone()
    except errors.ForeignKeyViolation:
        raise HTTPException(status_code=404, detail="Ese oyente o ese álbum no existe")
    except errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Esta persona ya reseñó ese álbum")