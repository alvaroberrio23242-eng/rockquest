from datetime import datetime, timezone

from app import db


def _ahora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Usuario(db.Model):
    # Base aparte: asi los registros pueden vivir en PostgreSQL sin tocar el contenido sembrado.
    __bind_key__ = 'cuentas'
    __tablename__ = 'usuarios'

    id = db.Column(db.Integer, primary_key=True)
    usuario = db.Column(db.String(40), unique=True, nullable=False)
    clave_hash = db.Column(db.String(256), nullable=False)
    whatsapp = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(120))
    acepta_promociones = db.Column(db.Boolean, nullable=False, default=False)
    autorizo_datos_en = db.Column(db.DateTime, nullable=False, default=_ahora)


class Visitas(db.Model):
    __bind_key__ = 'cuentas'
    __tablename__ = 'visitas'

    id = db.Column(db.Integer, primary_key=True)
    total = db.Column(db.Integer, nullable=False, default=0)
