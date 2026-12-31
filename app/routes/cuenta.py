import re
import secrets
import time

from flask import Blueprint, abort, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app import db
from app.models.usuario import Usuario, Visitas

cuenta_bp = Blueprint('cuenta', __name__)

_EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
_WHATSAPP = re.compile(r'^\+?[\d ]{7,19}$')
_intentos = {}


def _demasiados(accion):
    """Maximo 8 intentos por IP cada 5 minutos (en memoria)."""
    ip = request.headers.get('CF-Connecting-IP') or request.remote_addr or '?'
    ahora = time.monotonic()
    recientes = [t for t in _intentos.get((accion, ip), []) if ahora - t < 300]
    _intentos[(accion, ip)] = recientes + [ahora]
    return len(recientes) >= 8


def _token():
    if 'csrf' not in session:
        session['csrf'] = secrets.token_hex(16)
    return session['csrf']


@cuenta_bp.before_request
def _validar_csrf():
    if request.method == 'POST':
        enviado = request.form.get('csrf', '')
        if not session.get('csrf') or not secrets.compare_digest(enviado, session['csrf']):
            abort(400)


def _contar_visita():
    """Suma una visita por navegador y devuelve el total."""
    fila = db.session.get(Visitas, 1)
    if fila is None:
        fila = Visitas(id=1, total=0)
        db.session.add(fila)
    if not session.get('visto'):
        session['visto'] = True
        fila.total = Visitas.total + 1 if fila.total else 1
    db.session.commit()
    return fila.total


@cuenta_bp.app_context_processor
def _datos_barra():
    uid = session.get('uid')
    try:
        visitas = _contar_visita()
        actual = db.session.get(Usuario, uid) if uid else None
    except Exception:
        db.session.rollback()
        visitas, actual = None, None
    return {'visitas': visitas, 'usuario_actual': actual, 'csrf_token': _token}


def _iniciar(usuario):
    session.clear()
    session['uid'] = usuario.id
    session['visto'] = True
    session.permanent = True


def _buscar(nombre):
    return Usuario.query.filter(db.func.lower(Usuario.usuario) == nombre.lower()).first()


@cuenta_bp.route('/registro', methods=['GET', 'POST'])
def registro():
    error = None
    if request.method == 'POST':
        nombre = request.form.get('usuario', '').strip()
        clave = request.form.get('clave', '')
        whatsapp = request.form.get('whatsapp', '').strip()
        email = request.form.get('email', '').strip()
        if _demasiados('registro'):
            error = 'Demasiados intentos. Espera 5 minutos.'
        elif not 3 <= len(nombre) <= 40:
            error = 'El usuario debe tener entre 3 y 40 caracteres.'
        elif not 8 <= len(clave) <= 128:
            error = 'La clave debe tener al menos 8 caracteres.'
        elif not _WHATSAPP.match(whatsapp):
            error = 'Escribe un WhatsApp válido.'
        elif email and (len(email) > 120 or not _EMAIL.match(email)):
            error = 'Correo inválido.'
        elif not request.form.get('datos'):
            error = 'Debes autorizar el tratamiento de tus datos.'
        elif _buscar(nombre):
            error = 'Ese usuario ya existe.'
        else:
            nuevo = Usuario(usuario=nombre, clave_hash=generate_password_hash(clave),
                            whatsapp=whatsapp, email=email or None,
                            acepta_promociones=bool(request.form.get('promos')))
            db.session.add(nuevo)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                error = 'Ese usuario ya existe.'
            else:
                _iniciar(nuevo)
                return redirect(url_for('main.index'))
    return render_template('cuenta/form.html', modo='registro', error=error)


@cuenta_bp.route('/entrar', methods=['GET', 'POST'])
def entrar():
    error = None
    if request.method == 'POST':
        nombre = request.form.get('usuario', '').strip()
        if _demasiados('entrar'):
            error = 'Demasiados intentos. Espera 5 minutos.'
        else:
            u = _buscar(nombre)
            if u and check_password_hash(u.clave_hash, request.form.get('clave', '')):
                _iniciar(u)
                return redirect(url_for('main.index'))
            error = 'Usuario o clave incorrectos.'
    return render_template('cuenta/form.html', modo='entrar', error=error)


@cuenta_bp.route('/salir', methods=['POST'])
def salir():
    session.pop('uid', None)
    return redirect(url_for('main.index'))


@cuenta_bp.route('/privacidad')
def privacidad():
    return render_template('cuenta/privacidad.html')


@cuenta_bp.route('/merch')
def merch():
    return render_template('cuenta/merch.html')
