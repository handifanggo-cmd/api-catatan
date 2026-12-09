from __future__ import annotations
from datetime import datetime, timezone
from enum import Enum
import os
import secrets
from fastapi import FastAPI, Depends, HTTPException, Query, status, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

API_KEY = os.environ.get("API_KEY")
ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "*").split(",")

db: dict[int, Catatan] = {}
next_id = 1

app = FastAPI(title="API Catatan Belajar", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class CatatanIn(BaseModel):
    judul: str = Field(..., min_length=3, max_length=100)
    isi: str = Field(..., max_length=1000)
    tag: list[str] = Field(default_factory=list, max_length=10)

class Catatan(BaseModel):
    id: int
    judul: str
    isi: str
    tag: list[str]
    dibuat: datetime

def bersihkan_tag(tag: list[str]) -> list[str]:
    out: list[str] = []
    for t in tag:
        x = t.strip().lower()
        if x and x not in out:
            out.append(x)
    return out

def butuh_kunci(x_api_key: str | None = Header(default=None)):
    if API_KEY is None:
        raise HTTPException(status_code=503, detail="API key belum dikonfigurasi")
    if x_api_key is None or not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="API key tidak valid")
    return True

@app.get("/")
def akar():
    return {"nama": "API Catatan Belajar", "versi": "1.0.0", "dokumen": "/docs"}

@app.get("/health")
def health():
    return {"status": "ok", "jumlah_catatan": len(db), "api_key_terkonfigurasi": API_KEY is not None}

class Urut(str, Enum):
    terbaru = "terbaru"
    terlama = "terlama"

@app.get("/catatan", response_model=list[Catatan])
def daftar_catatan(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    tag: str | None = None,
    q: str | None = None,
    urut: Urut = Urut.terbaru,
):
    hasil = list(db.values())
    if tag:
        t = tag.strip().lower()
        hasil = [c for c in hasil if t in c.tag]
    if q:
        qq = q.lower()
        hasil = [c for c in hasil if qq in c.judul.lower() or qq in c.isi.lower()]
    hasil.sort(key=lambda c: c.dibuat, reverse=(urut == Urut.terbaru))
    return hasil[skip:skip + limit]

@app.get("/catatan/{catatan_id}", response_model=Catatan)
def baca_catatan(catatan_id: int):
    if catatan_id not in db:
        raise HTTPException(status_code=404, detail="Catatan tidak ditemukan")
    return db[catatan_id]

@app.post("/catatan", response_model=Catatan, status_code=status.HTTP_201_CREATED)
def buat_catatan(data: CatatanIn, _: bool = Depends(butuh_kunci)):
    global next_id
    baru = Catatan(
        id=next_id,
        judul=data.judul,
        isi=data.isi,
        tag=bersihkan_tag(data.tag),
        dibuat=datetime.now(timezone.utc),
    )
    db[next_id] = baru
    next_id += 1
    return baru

@app.put("/catatan/{catatan_id}", response_model=Catatan)
def ubah_catatan(catatan_id: int, data: CatatanIn, _: bool = Depends(butuh_kunci)):
    if catatan_id not in db:
        raise HTTPException(status_code=404, detail="Catatan tidak ditemukan")
    lama = db[catatan_id]
    baru = Catatan(
        id=catatan_id,
        judul=data.judul,
        isi=data.isi,
        tag=bersihkan_tag(data.tag),
        dibuat=lama.dibuat,
    )
    db[catatan_id] = baru
    return baru

@app.delete("/catatan/{catatan_id}", status_code=status.HTTP_204_NO_CONTENT)
def hapus_catatan(catatan_id: int, _: bool = Depends(butuh_kunci)):
    if catatan_id not in db:
        raise HTTPException(status_code=404, detail="Catatan tidak ditemukan")
    del db[catatan_id]
    return None